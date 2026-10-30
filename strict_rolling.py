"""Chain the GA across time slots.

Each slot is solved with the previous slot's configuration as z0 and a
reconfiguration budget rho.  This module owns the chaining, the rho policy,
the bootstrap slot and the infeasibility fallback -- and nothing else: no CSV,
no plots, no traffic simulation.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
import math
from pathlib import Path
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import (
    RHO_UNLIMITED,
    ConstraintReport,
    DecodedSolution,
    LightpathGene,
    ObjectiveWeights,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
    lightpath_lower_bound,
)
from strict_ga import StrictGAConfig, StrictGAEngine
from strict_warm_start import (
    build_warm_start,
    project_previous_routes,
    warm_start_digest,
)

ROLLING_ENGINE_VERSION = 1
ROLLING_IMPLEMENTATION_FILES = (
    "strict_ga.py",
    "strict_decoder.py",
    "strict_eon.py",
    "strict_warm_start.py",
    "strict_rolling.py",
)

STATUS_SOLVED = "solved"
STATUS_RELAXED = "relaxed"
STATUS_HELD = "held"
STATUS_ABORTED = "aborted"


class RollingInfeasible(RuntimeError):
    """Raised when a slot cannot be solved and the policy is to abort."""


@dataclass(frozen=True)
class RhoPolicy:
    """``rho = ceil(ratio * |L_{n-1}|)``, with slot 0 unconstrained.

    Slot 0 must be unconstrained because y0 was provisioned for a far lighter
    traffic level than the observation window carries; a finite rho would make
    it infeasible on arrival and poison every later slot.
    """

    ratio: float
    bootstrap_unlimited: bool = True
    minimum: int = 1

    def rho_for(self, slot_index: int, previous_lightpaths: int) -> int:
        if slot_index == 0 and self.bootstrap_unlimited:
            return RHO_UNLIMITED
        return max(self.minimum, math.ceil(self.ratio * previous_lightpaths))


@dataclass
class RollingConfig:
    ga: StrictGAConfig
    rho_policy: RhoPolicy
    # "ga" or "sa".  The SA shares the chaining, the rho policy and the
    # fallback; only the per-slot solve differs.
    solver: str = "ga"
    sa_repo: Optional[Path] = None
    sa_t_max: float = 1000.0
    sa_t_min: float = 1.0
    sa_cooling_rate: float = 0.95
    sa_iterations_per_temperature: int = 80
    reroute_delta: float = 0.0
    reconfiguration_gamma: float = 0.0
    capacity_safety_margin: float = 0.0
    warm_start: bool = True
    warm_start_top_k: int = 4
    warm_start_default_route: str = "shortest"
    churn_adaptation: bool = True
    churn_immigrant_floor: float = 0.10
    seed_stride: int = 1000
    infeasible_policy: str = "hold"  # "hold" | "relax" | "abort"
    relax_rho_factor: float = 2.0
    max_relax_attempts: int = 1

    def weights(self) -> ObjectiveWeights:
        return ObjectiveWeights(
            alpha=1.0, gamma=self.reconfiguration_gamma, delta=self.reroute_delta
        )


@dataclass(frozen=True)
class SlotChurn:
    surviving: int
    arrived: int
    departed: int

    @property
    def l1_ratio(self) -> float:
        total = self.surviving + self.arrived + self.departed
        return (self.arrived + self.departed) / total if total else 0.0


@dataclass
class SlotOutcome:
    slot_index: int
    bootstrap: bool
    status: str
    rho: int
    instance: StrictInstance
    chromosome: StrictChromosome
    decoded: DecodedSolution
    report: ConstraintReport
    churn: Optional[SlotChurn] = None
    evaluations: int = 0
    generations: int = 0
    runtime_s: float = 0.0
    stop_reason: str = ""
    lightpath_lower_bound: int = 0
    lower_bound_source: str = ""
    gap_to_lower_bound: Optional[int] = None
    optimality_certified: bool = False
    final_population: List[StrictChromosome] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @property
    def total_lightpaths(self) -> int:
        return self.report.total_lightpaths

    @property
    def lightpath_counts(self) -> Dict[int, int]:
        counts: Dict[int, int] = {}
        for alloc in self.decoded.allocations:
            counts[alloc.ip_arc] = counts.get(alloc.ip_arc, 0) + 1
        return counts


@dataclass
class RollingResult:
    outcomes: List[SlotOutcome]
    chain_fingerprint: str
    wall_clock_s: float = 0.0
    aborted_at: Optional[int] = None

    @property
    def reported(self) -> List[SlotOutcome]:
        """Everything except the bootstrap, which is setup rather than result."""
        return [outcome for outcome in self.outcomes if not outcome.bootstrap]

    @property
    def held_slots(self) -> List[int]:
        return [o.slot_index for o in self.outcomes if o.status == STATUS_HELD]


def demand_churn(previous: StrictInstance, target: StrictInstance) -> SlotChurn:
    before = {demand.id for demand in previous.demands}
    after = {demand.id for demand in target.demands}
    return SlotChurn(
        surviving=len(before & after),
        arrived=len(after - before),
        departed=len(before - after),
    )


def genes_from_allocations(decoded: DecodedSolution) -> List[LightpathGene]:
    """z0 for the next slot, taken from the decoded allocations.

    Not from ``chromosome.lightpaths``: ``baseline_signatures`` keeps only
    genes with a slot, and repair freely creates genes with ``slot_hint=None``
    for the decoder to place.  Chaining the raw gene list would drop every one
    of those from z0, so q- would be under-counted, rho under-spent, and the
    next slot's budget computed from a wrong |L|.
    """
    genes = [
        LightpathGene(alloc.ip_arc, alloc.optical_path, alloc.slot)
        for alloc in decoded.allocations
    ]
    genes.sort(key=lambda gene: (gene.ip_arc, gene.optical_path, gene.slot_hint))
    return genes


def chain_instance(
    target: StrictInstance,
    previous: StrictInstance,
    previous_chromosome: StrictChromosome,
    previous_decoded: DecodedSolution,
    *,
    rho: int,
    slot_index: int,
    weights: ObjectiveWeights,
    default_route: str = "shortest",
) -> StrictInstance:
    """``target`` with the previous slot's configuration installed as z0."""
    from strict_warm_start import project_chromosome

    genes = genes_from_allocations(previous_decoded)
    routes = project_previous_routes(previous, previous_chromosome)
    projected = project_chromosome(
        previous,
        previous_chromosome,
        target,
        default_route=default_route,
        lightpaths=genes,
        previous_routes=routes,
    )
    chained = replace(
        target,
        parameters={**target.parameters, "rhoLimit": int(rho), "slotIndex": slot_index},
        baseline=StrictChromosome(projected.routing_genes, genes),
        previous_routes=routes,
        objective_weights=weights,
        slot_index=slot_index,
        instance_hash="",
        initial_state_hash="",
    )
    assign_hashes(chained)
    return chained


def _implementation_hashes() -> Dict[str, str]:
    root = Path(__file__).resolve().parent
    hashes = {}
    for name in ROLLING_IMPLEMENTATION_FILES:
        digest = sha256()
        digest.update((root / name).read_bytes())
        hashes[name] = digest.hexdigest()
    return hashes


def _config_digest(config: RollingConfig) -> Dict[str, Any]:
    ga = config.ga
    return {
        "population_size": ga.population_size,
        "evaluation_budget": ga.evaluation_budget,
        "max_generations": ga.max_generations,
        "crossover_rate": ga.crossover_rate,
        "mutation_rate": ga.mutation_rate,
        "elite_ratio": ga.elite_ratio,
        "tournament_size": ga.tournament_size,
        "decoder_policy": ga.decoder_policy,
        "profile": ga.profile,
        "seed": ga.seed,
        "lower_bound_mode": ga.lower_bound_mode,
        "rho_ratio": config.rho_policy.ratio,
        "rho_bootstrap_unlimited": config.rho_policy.bootstrap_unlimited,
        "rho_minimum": config.rho_policy.minimum,
        "reroute_delta": config.reroute_delta,
        "reconfiguration_gamma": config.reconfiguration_gamma,
        "capacity_safety_margin": config.capacity_safety_margin,
        "warm_start": config.warm_start,
        "warm_start_top_k": config.warm_start_top_k,
        "warm_start_default_route": config.warm_start_default_route,
        "churn_adaptation": config.churn_adaptation,
        "churn_immigrant_floor": config.churn_immigrant_floor,
        "seed_stride": config.seed_stride,
        "infeasible_policy": config.infeasible_policy,
        "relax_rho_factor": config.relax_rho_factor,
        "max_relax_attempts": config.max_relax_attempts,
    }


def rolling_fingerprint(
    instances: Sequence[StrictInstance], config: RollingConfig
) -> str:
    payload = {
        "rolling_engine_version": ROLLING_ENGINE_VERSION,
        "instances": [
            [instance.instance_hash, instance.initial_state_hash]
            for instance in instances
        ],
        "config": _config_digest(config),
        "implementation": _implementation_hashes(),
    }
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def slot_fingerprint(
    chain: str, slot_index: int, instance: StrictInstance, seed: int, digest: str
) -> str:
    payload = {
        "chain": chain,
        "slot": slot_index,
        "instance": instance.instance_hash,
        "initial_state": instance.initial_state_hash,
        "rho": instance.rho,
        "seed": seed,
        "warm_start": digest,
    }
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _evaluate(instance: StrictInstance, chromosome: StrictChromosome, seed: int):
    decoded = SpectrumDecoder(instance, seed=seed).decode(chromosome)
    return decoded, StrictValidator(instance).evaluate(decoded)


@dataclass
class SolveOutput:
    """What the controller needs from a solver, whichever one ran."""

    chromosome: StrictChromosome
    decoded: DecodedSolution
    report: ConstraintReport
    evaluations: int = 0
    generations: int = 0
    runtime_s: float = 0.0
    stop_reason: str = ""
    lightpath_lower_bound: int = 0
    lower_bound_source: str = ""
    optimality_certified: bool = False
    final_population: List[StrictChromosome] = field(default_factory=list)


def _solve_once(
    instance: StrictInstance, config: RollingConfig, ga_config: StrictGAConfig
) -> SolveOutput:
    if config.solver == "ga":
        result = StrictGAEngine(instance, ga_config).run()
        return SolveOutput(
            chromosome=result.best_chromosome,
            decoded=result.best_decoded,
            report=result.best_report,
            evaluations=result.evaluations,
            generations=result.generations,
            runtime_s=result.runtime_s,
            stop_reason=result.stop_reason,
            lightpath_lower_bound=result.lightpath_lower_bound,
            lower_bound_source=result.lower_bound_source,
            optimality_certified=result.optimality_certified,
            final_population=list(result.final_population),
        )
    if config.solver != "sa":
        raise ValueError(f"Unknown solver: {config.solver}")
    if config.sa_repo is None:
        raise ValueError("solver='sa' needs sa_repo")

    from sa_adapter import run_sa

    bound, source = lightpath_lower_bound(instance, ga_config.lower_bound_mode)
    try:
        result = run_sa(
            instance,
            config.sa_repo,
            seed=ga_config.seed,
            t_max=config.sa_t_max,
            t_min=config.sa_t_min,
            cooling_rate=config.sa_cooling_rate,
            iterations_per_temperature=config.sa_iterations_per_temperature,
            evaluation_budget=ga_config.evaluation_budget,
        )
    except ValueError as exc:
        # The SA refuses to start from an infeasible state, where the GA will
        # search from one.  Report it as an infeasible solve so the usual
        # fallback holds the previous configuration, rather than crashing the
        # chain -- and so the difference is visible in the results.
        decoded, report = _evaluate(instance, instance.baseline, ga_config.seed)
        return SolveOutput(
            chromosome=instance.baseline,
            decoded=decoded,
            report=replace(report, feasible=False),
            stop_reason=f"sa_refused: {exc}",
            lightpath_lower_bound=bound,
            lower_bound_source=source,
        )
    return SolveOutput(
        chromosome=result.decoded.chromosome,
        decoded=result.decoded,
        report=result.report,
        evaluations=result.evaluations,
        runtime_s=result.runtime_s,
        stop_reason=str(result.stats.get("stop_reason", "")),
        lightpath_lower_bound=bound,
        lower_bound_source=source,
        optimality_certified=bool(result.stats.get("optimality_certified", False)),
    )


def _slot_config(
    config: RollingConfig,
    slot_index: int,
    churn: Optional[SlotChurn],
    seeds: Sequence[StrictChromosome],
) -> StrictGAConfig:
    return replace(
        config.ga,
        # A shared seed would correlate twelve searches run over nearly
        # identical warm-started populations.
        seed=config.ga.seed + slot_index * config.seed_stride,
        warm_start_seeds=tuple(seeds),
        capacity_safety_margin=config.capacity_safety_margin,
        churn_ratio=(
            churn.l1_ratio if (config.churn_adaptation and churn is not None) else None
        ),
        churn_immigrant_floor=config.churn_immigrant_floor,
        retain_final_population=config.warm_start and config.warm_start_top_k > 0,
    )


def run_rolling(
    instances: Sequence[StrictInstance],
    config: RollingConfig,
    *,
    progress: Optional[Callable[[Dict[str, Any]], None]] = None,
    bootstrap: Optional[SlotOutcome] = None,
) -> RollingResult:
    """Chain one solver across the slots.

    ``bootstrap`` reuses an already-computed slot 0 instead of solving it.
    That is how the GA and the SA are compared: slot 0 brings the network up
    from y0 and is excluded from every aggregate anyway, and the SA cannot
    start from an infeasible state at all, so sharing it compares the two
    re-optimizers rather than their ability to bootstrap.
    """
    if config.infeasible_policy not in {"hold", "relax", "abort"}:
        raise ValueError(f"Unknown infeasible policy: {config.infeasible_policy}")
    started = perf_counter()
    chain = rolling_fingerprint(instances, config)
    weights = config.weights()

    outcomes: List[SlotOutcome] = []
    previous: Optional[SlotOutcome] = None
    aborted_at: Optional[int] = None

    for slot_index, raw in enumerate(instances):
        if slot_index == 0 and bootstrap is not None:
            outcomes.append(bootstrap)
            previous = bootstrap
            if progress is not None:
                progress({
                    "slot": 0, "status": bootstrap.status, "rho": bootstrap.rho,
                    "lightpaths": bootstrap.total_lightpaths,
                    "feasible": bootstrap.report.feasible,
                    "reconfiguration_distance": bootstrap.report.reconfiguration_distance,
                    "evaluations": bootstrap.evaluations,
                    "runtime_s": 0.0, "shared_bootstrap": True,
                })
            continue
        if previous is None:
            rho = config.rho_policy.rho_for(slot_index, 0)
            instance = replace(
                raw,
                parameters={**raw.parameters, "rhoLimit": int(rho)},
                objective_weights=weights,
                slot_index=slot_index,
                instance_hash="",
                initial_state_hash="",
            )
            assign_hashes(instance)
            churn = None
            seeds: Tuple[StrictChromosome, ...] = ()
        else:
            rho = config.rho_policy.rho_for(slot_index, previous.total_lightpaths)
            instance = chain_instance(
                raw,
                previous.instance,
                previous.chromosome,
                previous.decoded,
                rho=rho,
                slot_index=slot_index,
                weights=weights,
                default_route=config.warm_start_default_route,
            )
            churn = demand_churn(previous.instance, instance)
            seeds = (
                build_warm_start(
                    previous.instance,
                    previous.chromosome,
                    instance,
                    population=previous.final_population,
                    top_k=config.warm_start_top_k,
                    default_route=config.warm_start_default_route,
                    lightpaths=instance.baseline.lightpaths,
                )
                if config.warm_start
                else ()
            )

        outcome = _solve_slot(instance, config, slot_index, churn, seeds, chain)
        outcomes.append(outcome)
        if progress is not None:
            progress(
                {
                    "slot": slot_index,
                    "status": outcome.status,
                    "rho": outcome.rho,
                    "lightpaths": outcome.total_lightpaths,
                    "feasible": outcome.report.feasible,
                    "reconfiguration_distance": outcome.report.reconfiguration_distance,
                    "evaluations": outcome.evaluations,
                    "runtime_s": outcome.runtime_s,
                }
            )
        if outcome.status == STATUS_ABORTED:
            aborted_at = slot_index
            break
        previous = outcome

    return RollingResult(
        outcomes=outcomes,
        chain_fingerprint=chain,
        wall_clock_s=perf_counter() - started,
        aborted_at=aborted_at,
    )


def _solve_slot(
    instance: StrictInstance,
    config: RollingConfig,
    slot_index: int,
    churn: Optional[SlotChurn],
    seeds: Sequence[StrictChromosome],
    chain: str,
) -> SlotOutcome:
    ga_config = _slot_config(config, slot_index, churn, seeds)
    result = _solve_once(instance, config, ga_config)
    notes: List[str] = []
    status = STATUS_SOLVED

    if not result.report.feasible and config.infeasible_policy == "relax":
        for attempt in range(1, config.max_relax_attempts + 1):
            relaxed_rho = min(
                RHO_UNLIMITED,
                math.ceil(instance.rho * (config.relax_rho_factor ** attempt)),
            )
            relaxed = replace(
                instance,
                parameters={**instance.parameters, "rhoLimit": int(relaxed_rho)},
                instance_hash="",
                initial_state_hash="",
            )
            assign_hashes(relaxed)
            retry = _solve_once(
                relaxed, config, replace(ga_config, seed=ga_config.seed + attempt)
            )
            if retry.report.feasible:
                notes.append(
                    f"relaxed rho {instance.rho} -> {relaxed_rho} on attempt {attempt}"
                )
                instance, result, status = relaxed, retry, STATUS_RELAXED
                break

    if not result.report.feasible and config.infeasible_policy == "abort":
        return SlotOutcome(
            slot_index=slot_index,
            bootstrap=slot_index == 0 and config.rho_policy.bootstrap_unlimited,
            status=STATUS_ABORTED,
            rho=instance.rho,
            instance=instance,
            chromosome=result.chromosome,
            decoded=result.decoded,
            report=result.report,
            churn=churn,
            notes=["no feasible solution and infeasible_policy=abort"],
        )

    if not result.report.feasible:
        # Reached by "hold", and by "relax" once every retry has failed.  It
        # must not be conditional on the policy name: falling through here
        # with an infeasible result would chain the next slot from a
        # configuration that was never realisable, which is the one thing the
        # controller exists to prevent.
        #
        # Keep running the configuration we already had.  Every baseline gene
        # carries an exact slot, so the decoder reuses all of them: q+ = q- = 0
        # and no rho or MBB violation.  What can remain is a capacity shortfall,
        # which is the honest statement "we could not reconfigure in time", and
        # the simulator turns it into blocking.  The chain therefore continues
        # from a configuration that was actually realised.
        decoded, report = _evaluate(instance, instance.baseline, ga_config.seed)
        notes.append(
            "held the previous configuration; no feasible reconfiguration "
            f"within rho={instance.rho}"
        )
        return SlotOutcome(
            slot_index=slot_index,
            bootstrap=slot_index == 0 and config.rho_policy.bootstrap_unlimited,
            status=STATUS_HELD,
            rho=instance.rho,
            instance=instance,
            chromosome=instance.baseline,
            decoded=decoded,
            report=report,
            churn=churn,
            evaluations=result.evaluations,
            generations=result.generations,
            runtime_s=result.runtime_s,
            stop_reason=result.stop_reason,
            lightpath_lower_bound=result.lightpath_lower_bound,
            lower_bound_source=result.lower_bound_source,
            final_population=list(result.final_population),
            notes=notes,
        )

    bound, source = lightpath_lower_bound(instance, ga_config.lower_bound_mode)
    gap = (
        result.report.total_lightpaths - bound if result.report.feasible else None
    )
    return SlotOutcome(
        slot_index=slot_index,
        bootstrap=slot_index == 0 and config.rho_policy.bootstrap_unlimited,
        status=status,
        rho=instance.rho,
        instance=instance,
        chromosome=result.chromosome,
        decoded=result.decoded,
        report=result.report,
        churn=churn,
        evaluations=result.evaluations,
        generations=result.generations,
        runtime_s=result.runtime_s,
        stop_reason=result.stop_reason,
        lightpath_lower_bound=bound,
        lower_bound_source=source,
        gap_to_lower_bound=gap,
        optimality_certified=result.optimality_certified,
        final_population=list(result.final_population),
        notes=notes,
    )
