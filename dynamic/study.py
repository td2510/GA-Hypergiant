"""Run one method over the whole observation and collect its rows.

All three methods go through the same pipeline: decide a configuration at each
re-optimization instant, then replay the window against it frozen.  Only the
deciding differs, which is what makes the three curves comparable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from strict_ga import StrictGAConfig
from strict_rolling import (
    STATUS_SOLVED,
    RhoPolicy,
    RollingConfig,
    SlotOutcome,
    run_rolling,
)

from dynamic.baselines import (
    SlotPlan,
    greedy_incremental_plan,
    routing_genes_for_fixed_capacity,
)
from dynamic.instance import (
    SlotDemands,
    build_slot_demands,
    build_slot_instance,
    materialize_y0,
)
from dynamic.metrics import (
    SlotMetrics,
    block_rows,
    resource_usage,
    run_row,
    slot_row,
)
from dynamic.peering import USABLE_PER_LIGHTPATH_GBPS, OpticalDistanceCache
from dynamic.requests import RequestStream
from dynamic.simulator import AdmissionSimulator, config_from_counts
from dynamic.timeline import Timeline
from dynamic.topology import StaticTopology

METHODS = ("ga", "sa", "greedy", "y0")
SOLVERS = ("ga", "sa")
# "sa" is opt-in: it needs the sibling SA repository, which may not exist.
DEFAULT_METHODS = ("ga", "greedy", "y0")


@dataclass
class StudyInputs:
    topology: StaticTopology
    cache: OpticalDistanceCache
    stream: RequestStream
    timeline: Timeline
    dataset_hash: str = ""
    usable_per_lp: float = USABLE_PER_LIGHTPATH_GBPS

    def slots(self, count: Optional[int] = None) -> List[SlotDemands]:
        total = count if count is not None else self.timeline.num_slots
        return [
            build_slot_demands(
                self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(n))
            )
            for n in range(total)
        ]


@dataclass
class MethodRun:
    run_id: str
    method: str
    slot_rows: List[Dict[str, Any]] = field(default_factory=list)
    block_rows: List[Dict[str, Any]] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    chain_fingerprint: str = ""
    # Slot 0, so another solver can share it instead of bootstrapping itself.
    bootstrap_outcome: Optional[SlotOutcome] = None


def run_id_for(method: str, rho_ratio: float, safety_margin: float, seed: int) -> str:
    return (
        f"{method}_r{int(round(rho_ratio * 100)):03d}"
        f"_s{int(round(safety_margin * 100)):03d}_seed{seed}"
    )


def _solver_plans(
    inputs: StudyInputs,
    slots: Sequence[SlotDemands],
    *,
    solver: str,
    sa_repo: Optional[str],
    bootstrap: Optional[SlotOutcome],
    rho_ratio: float,
    safety_margin: float,
    seed: int,
    population: int,
    eval_budget: int,
    max_generations: int,
    profile: str,
    reroute_delta: float,
    reconfiguration_gamma: float,
    warm_start: bool,
    infeasible_policy: str,
    mbb_transceiver_check: bool,
    progress: Optional[Callable[[Dict[str, Any]], None]],
):
    y0 = materialize_y0(inputs.topology)
    instances = [
        build_slot_instance(
            inputs.topology,
            demands,
            y0,
            rho=0,
            slot_index=index,
            timeline=inputs.timeline,
            dataset_hash=inputs.dataset_hash,
            idmap_digest=inputs.topology.idmap.digest(),
            mbb_transceiver_check=mbb_transceiver_check,
        )
        for index, demands in enumerate(slots)
    ]
    config = RollingConfig(
        solver=solver,
        sa_repo=sa_repo,
        ga=StrictGAConfig(
            population_size=population,
            evaluation_budget=eval_budget,
            max_generations=max_generations,
            profile=profile,
            seed=seed,
        ),
        rho_policy=RhoPolicy(ratio=rho_ratio),
        reroute_delta=reroute_delta,
        reconfiguration_gamma=reconfiguration_gamma,
        capacity_safety_margin=safety_margin,
        warm_start=warm_start,
        infeasible_policy=infeasible_policy,
    )
    result = run_rolling(instances, config, progress=progress, bootstrap=bootstrap)
    plans = [
        SlotPlan(
            lp_count=outcome.lightpath_counts,
            routing_genes=list(outcome.chromosome.routing_genes),
        )
        for outcome in result.outcomes
    ]
    return plans, result


def _baseline_plans(
    inputs: StudyInputs, slots: Sequence[SlotDemands], method: str
) -> List[SlotPlan]:
    y0_counts: Dict[int, int] = dict(inputs.topology.y0_lightpaths)
    plans: List[SlotPlan] = []
    previous: Optional[SlotPlan] = None
    for demands in slots:
        if method == "y0":
            plan = routing_genes_for_fixed_capacity(
                inputs.topology, demands, y0_counts, inputs.usable_per_lp
            )
        elif method == "greedy":
            plan = greedy_incremental_plan(
                inputs.topology, demands, previous, inputs.usable_per_lp
            )
        else:
            raise ValueError(f"Unknown baseline method: {method}")
        plans.append(plan)
        previous = plan
    return plans


def run_method(
    inputs: StudyInputs,
    method: str,
    *,
    rho_ratio: float = 0.15,
    safety_margin: float = 0.0,
    seed: int = 42,
    population: int = 20,
    eval_budget: int = 3000,
    max_generations: int = 600,
    profile: str = "complete",
    reroute_delta: float = 0.0,
    reconfiguration_gamma: float = 0.0,
    warm_start: bool = True,
    infeasible_policy: str = "hold",
    mbb_transceiver_check: bool = True,
    sa_repo: Optional[str] = None,
    bootstrap: Optional[SlotOutcome] = None,
    slot_count: Optional[int] = None,
    progress: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> MethodRun:
    if method not in METHODS:
        raise ValueError(f"Unknown method {method!r}; expected one of {METHODS}")
    if method == "sa" and not sa_repo:
        raise ValueError("method='sa' needs sa_repo")
    from time import perf_counter

    started = perf_counter()
    slots = inputs.slots(slot_count)
    outcomes: List[Optional[SlotOutcome]] = [None] * len(slots)
    chain = ""

    if method in SOLVERS:
        plans, result = _solver_plans(
            inputs,
            slots,
            solver=method,
            sa_repo=sa_repo,
            bootstrap=bootstrap,
            rho_ratio=rho_ratio,
            safety_margin=safety_margin,
            seed=seed,
            population=population,
            eval_budget=eval_budget,
            max_generations=max_generations,
            profile=profile,
            reroute_delta=reroute_delta,
            reconfiguration_gamma=reconfiguration_gamma,
            warm_start=warm_start,
            infeasible_policy=infeasible_policy,
            mbb_transceiver_check=mbb_transceiver_check,
            progress=progress,
        )
        outcomes = list(result.outcomes) + [None] * (len(slots) - len(result.outcomes))
        chain = result.chain_fingerprint
        shared_bootstrap = result.outcomes[0] if result.outcomes else None
        run_bootstrap = shared_bootstrap
    else:
        plans = _baseline_plans(inputs, slots, method)
        run_bootstrap = None

    simulator = AdmissionSimulator(inputs.topology, usable_per_lp=inputs.usable_per_lp)
    identifier = run_id_for(method, rho_ratio, safety_margin, seed)
    run = MethodRun(
        run_id=identifier,
        method=method,
        chain_fingerprint=chain,
        bootstrap_outcome=run_bootstrap,
    )

    for index, (demands, plan) in enumerate(zip(slots, plans)):
        config = config_from_counts(
            index,
            inputs.timeline.window_bounds(index),
            plan.lp_count,
            inputs.usable_per_lp,
        )
        state, dropped = simulator.seed_window(config, demands, plan.routing_genes)
        tally = simulator.run_window(config, state, inputs.stream)
        transceivers, wavelengths = resource_usage(inputs.topology, plan.lp_count)
        outcome = outcomes[index] if index < len(outcomes) else None
        metrics = SlotMetrics(
            outcome=outcome,
            tally=tally,
            config=config,
            dropped=dropped,
            num_h=sum(1 for r in demands.offered_records if r.is_hypergiant),
            num_bg=sum(1 for r in demands.offered_records if not r.is_hypergiant),
            status=outcome.status if outcome is not None else STATUS_SOLVED,
            transceiver_usage=transceivers,
            wavelength_usage=wavelengths,
        )
        row = slot_row(
            metrics,
            run_id=identifier,
            method=method,
            rho_ratio=rho_ratio,
            safety_margin=safety_margin,
            seed=seed,
            timeline=inputs.timeline,
            topology=inputs.topology,
        )
        # Slot 0 is excluded from every method's aggregate, not just the GA's.
        # It is the window in which the network is brought from y0 to the
        # observed traffic level, and counting it for the baselines but not
        # for the GA would compare different amounts of offered traffic.
        run.slot_rows.append(row)
        run.block_rows.extend(
            block_rows(
                list(tally.blocks) + dropped,
                run_id=identifier,
                method=method,
                rho_ratio=rho_ratio,
                safety_margin=safety_margin,
                seed=seed,
                slot_index=index,
                timeline=inputs.timeline,
                topology=inputs.topology,
            )
        )

    run.summary = run_row(
        run.slot_rows,
        run_id=identifier,
        method=method,
        rho_ratio=rho_ratio,
        safety_margin=safety_margin,
        seed=seed,
        wall_clock_s=perf_counter() - started,
        dataset_hash=inputs.dataset_hash,
        id_map_digest=inputs.topology.idmap.digest(),
        chain_fingerprint=chain,
    )
    return run
