"""Feasibility-first, diversity-aware GA for the strict shared model."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
import math
import random
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import (
    ConstraintReport, DecodedSolution, LightpathGene, StrictChromosome, StrictInstance,
    lightpath_lower_bound,
)


# One transceiver over a router's limit outweighs any plausible lightpath
# saving, so the surrogate always prefers a feasible shape to a cheaper
# infeasible one.  Integer, so the leading score term stays exact.
TRANSCEIVER_EXCESS_PENALTY = 1000


@dataclass
class StrictGAConfig:
    population_size: int = 80
    # Stop when either enabled limit is reached.  evaluation_budget counts
    # actual decoder/validator calls, not cache hits.
    evaluation_budget: Optional[int] = 10000
    max_generations: Optional[int] = None
    crossover_rate: float = 0.85
    mutation_rate: float = 0.22
    elite_ratio: float = 0.10
    tournament_size: int = 3
    decoder_policy: str = "least_fragmentation"
    local_search_trials: int = 3
    immigrant_fraction: float = 0.05
    max_immigrant_fraction: float = 0.35
    stagnation_window: int = 20
    restart_interval: int = 100
    duplicate_retries: int = 8
    seed: int = 42
    profile: str = "reference"
    stop_on_bound: bool = False
    checkpoint_evaluations: Tuple[int, ...] = ()
    guided_seed_budget: int = 40
    max_surrogate_proposals: int = 12
    # --- rolling extensions; every default reproduces the single-period run.
    # Headroom reserved by repair, as a fraction of lightpath capacity.  The
    # point of a dynamic run is that provisioning exactly ceil(load/C) leaves a
    # configuration with no room for the requests that arrive before the next
    # re-optimization.
    capacity_safety_margin: float = 0.0
    lower_bound_mode: str = "auto"
    # Chromosomes projected from the previous slot.  Empty consumes no random
    # draws at all, so a default run's stream is unchanged.
    warm_start_seeds: Tuple[StrictChromosome, ...] = field(default=(), repr=False)
    warm_start_policy: str = "elite"
    retain_final_population: bool = False
    # Measured demand churn versus the previous slot, in [0, 1].  None leaves
    # the stagnation ladder exactly as it was.
    churn_ratio: Optional[float] = None
    churn_mutation_gain: float = 0.6
    churn_immigrant_gain: float = 0.5
    churn_immigrant_floor: float = 0.0
    # Periodic checkpoints are time based: serialising a large decoded-cache
    # every few generations dominated the previous long runs.
    checkpoint_interval: int = 50
    checkpoint_interval_s: Optional[float] = None
    checkpoint_callback: Optional[Callable[[Dict[str, Any]], None]] = field(default=None, repr=False, compare=False)
    progress_interval_s: Optional[float] = None
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = field(default=None, repr=False, compare=False)


@dataclass
class StrictGeneration:
    generation: int
    evaluations: int
    evaluation_requests: int
    cache_hits: int
    unique_ratio: float
    routing_diversity: float
    lightpath_diversity: float
    best_lightpaths: Optional[int]
    lightpath_lower_bound: int
    gap_to_lower_bound: Optional[int]
    best_rank: Tuple[float, ...]
    feasible_rate: float
    diversity: float
    mutation_rate: float
    stagnant_generations: int
    immigrants: int


@dataclass
class StrictGAResult:
    best_chromosome: StrictChromosome
    best_decoded: DecodedSolution
    best_report: ConstraintReport
    history: List[StrictGeneration]
    evaluations: int
    evaluation_requests: int
    cache_hits: int
    generations: int
    runtime_s: float
    lightpath_lower_bound: int
    gap_to_lower_bound: Optional[int]
    optimality_certified: bool
    evaluations_to_bound: Optional[int]
    runtime_to_bound_s: Optional[float]
    stop_reason: str
    budget_completed: bool
    surrogate_proposals: int
    operator_stats: Dict[str, Dict[str, int]]
    snapshots: Dict[int, Dict[str, Any]]
    checkpoint_io_s: float
    wall_clock_s: float
    validator_calls: int
    lower_bound_source: str = ""
    # True only when the incumbent is rank-optimal, which requires the
    # objective to be lightpath-only; ``optimality_certified`` keeps its
    # narrower meaning of "attains the proven lightpath lower bound".
    objective_certified: bool = False
    final_population: List[StrictChromosome] = field(default_factory=list)


class StrictGAEngine:
    def __init__(self, instance: StrictInstance, config: Optional[StrictGAConfig] = None):
        self.instance = instance
        self.cfg = config or StrictGAConfig()
        if self.cfg.evaluation_budget is None and self.cfg.max_generations is None:
            raise ValueError("At least one stopping limit must be enabled")
        profiles = {
            "reference", "budget_repair", "guided", "grouped", "resource_crossover", "complete",
            # These profiles intentionally do not alter ``complete``.  The
            # latter is frozen as the comparator in the lightpath study.
            "lightpath_move", "lightpath_beam",
        }
        if self.cfg.profile not in profiles:
            raise ValueError(f"Unknown GA profile: {self.cfg.profile}")
        self.rng = random.Random(self.cfg.seed)
        self.decoder = SpectrumDecoder(instance, self.cfg.decoder_policy, self.cfg.seed)
        self.validator = StrictValidator(instance)
        self.validator_calls = 0
        self.full_evaluations = 0
        self.evaluation_requests = 0
        self.cache_hits = 0
        # A population score uses only the report after evaluation.  Retaining
        # every decoded allocation made 10k--33k-evaluation runs consume GBs
        # of RAM and made checkpoints unnecessarily large.  The incumbent is
        # retained separately with its full decoded allocation.
        self.cache: Dict[Tuple[object, ...], ConstraintReport] = {}
        if not 0.0 <= self.cfg.capacity_safety_margin < 1.0:
            raise ValueError(
                f"capacity_safety_margin must be in [0, 1): {self.cfg.capacity_safety_margin}"
            )
        self.lightpath_lower_bound, self.lower_bound_source = lightpath_lower_bound(
            instance, self.cfg.lower_bound_mode
        )
        # Hitting the lightpath bound is only rank-optimality when nothing else
        # is priced into the objective.
        self._lightpath_only = instance.objective_weights.is_lightpath_only
        self._transceiver_limits = instance.transceivers
        self._baseline_arc_counts = Counter(
            gene.ip_arc for gene in instance.baseline.lightpaths
        )
        self._mbb_transceiver_check = bool(
            instance.parameters.get("mbbTransceiverCheck", True)
        )
        self.best_chromosome: Optional[StrictChromosome] = None
        self.best_decoded: Optional[DecodedSolution] = None
        self.best_report: Optional[ConstraintReport] = None
        self.evaluations_to_bound: Optional[int] = None
        self.runtime_to_bound_s: Optional[float] = None
        self.snapshots: Dict[int, Dict[str, Any]] = {}
        self.surrogate_proposals = 0
        self.operator_stats: Dict[str, Dict[str, Any]] = {
            name: {
                "calls": 0, "proposals": 0, "surrogate_improving": 0,
                "feasible": 0, "best_improving": 0, "time_s": 0.0,
            }
            for name in (
                "guided", "grouped", "lightpath_move", "beam_search", "reroute",
                "optical", "baseline_pull", "resource_crossover",
            )
        }
        self._candidate_sources: Dict[Tuple[object, ...], str] = {}
        self._last_operator: Optional[str] = None
        self._start_time: Optional[float] = None
        self._prior_runtime_s = 0.0
        self._prior_wall_clock_s = 0.0
        self._next_checkpoint_at: Optional[float] = None
        self._next_progress_at: Optional[float] = None
        self.checkpoint_io_s = 0.0
        # Shared with the validator: under the undirected link model a hop in
        # either orientation must charge the same arc, and the two must never
        # disagree about which.  Identical to the old comprehension for a
        # directed instance.
        self._arc_index = self.instance.arc_lookup()
        self._route_arcs: List[List[set[int]]] = [
            [
                {self._arc_index[arc] for arc in zip(path, path[1:]) if arc in self._arc_index}
                for path in paths
            ]
            for paths in self.instance.demand_paths
        ]
        self._routing_load_cache: Dict[Tuple[int, ...], Dict[int, float]] = {}

    @property
    def evaluations(self) -> int:
        """Backward-compatible name for expensive, non-cached evaluations."""
        return self.full_evaluations

    def evaluate(self, chrom: StrictChromosome) -> Tuple[DecodedSolution, ConstraintReport]:
        self.evaluation_requests += 1
        key = self.instance.chromosome_key(chrom)
        cached = self.cache.get(key)
        if cached is not None:
            self.cache_hits += 1
            # Accept legacy in-memory checkpoint payloads made before cache
            # compaction, while all new entries retain only the report.
            if isinstance(cached, tuple):
                return cached
            return DecodedSolution(chrom.copy(), []), cached
        if self.cfg.evaluation_budget is not None and self.full_evaluations >= self.cfg.evaluation_budget:
            raise RuntimeError("StrictGA evaluation budget exhausted")
        decoded = self.decoder.decode(chrom)
        self.validator_calls += 1
        report = self.validator.evaluate(decoded)
        self.full_evaluations += 1
        self.cache[key] = report
        self._consider(chrom, decoded, report, key)
        if self.full_evaluations in self.cfg.checkpoint_evaluations:
            self._capture_snapshot(self.full_evaluations)
        return decoded, report

    def _elapsed(self) -> float:
        current = 0.0 if self._start_time is None else perf_counter() - self._start_time - self.checkpoint_io_s
        return self._prior_runtime_s + max(0.0, current)

    def _wall_elapsed(self) -> float:
        current = 0.0 if self._start_time is None else perf_counter() - self._start_time
        return self._prior_wall_clock_s + max(0.0, current)

    def _emit_progress(self, generation: int) -> None:
        if not self.cfg.progress_callback or self.cfg.progress_interval_s is None:
            return
        now = perf_counter()
        if self._next_progress_at is not None and now < self._next_progress_at:
            return
        self._next_progress_at = now + max(0.1, self.cfg.progress_interval_s)
        best = self.best_report
        self.cfg.progress_callback({
            "generation": generation,
            "full_evaluations": self.full_evaluations,
            "evaluation_requests": self.evaluation_requests,
            "best_lightpaths": best.total_lightpaths if best and best.feasible else None,
            "gap_to_lower_bound": (best.total_lightpaths - self.lightpath_lower_bound) if best and best.feasible else None,
            "optimization_runtime_s": self._elapsed(),
            "wall_clock_s": self._wall_elapsed(),
        })

    def _consider(self, chrom: StrictChromosome, decoded: DecodedSolution,
                  report: ConstraintReport, key: Tuple[object, ...]) -> None:
        if self.best_report is None or report.rank() < self.best_report.rank():
            self.best_chromosome = chrom.copy()
            self.best_decoded = decoded
            self.best_report = report
            source = self._candidate_sources.get(key)
            # A source outside operator_stats (a warm-start seed) must not
            # crash the incumbent update.
            stats = self.operator_stats.get(source) if source else None
            if stats is not None:
                stats["best_improving"] += 1
        source = self._candidate_sources.get(key)
        stats = self.operator_stats.get(source) if source else None
        if stats is not None and report.feasible:
            stats["feasible"] += 1
        if (self._lightpath_only and report.feasible
                and report.total_lightpaths == self.lightpath_lower_bound
                and self.evaluations_to_bound is None):
            self.evaluations_to_bound = self.full_evaluations
            self.runtime_to_bound_s = self._elapsed()

    def _capture_snapshot(self, evaluation: int) -> None:
        if self.best_report is None or self.best_chromosome is None or self.best_decoded is None:
            return
        report = self.best_report
        self.snapshots[evaluation] = {
            "evaluation": evaluation,
            "runtime_s": self._elapsed(),
            "chromosome": self.best_chromosome.copy(),
            "decoded": self.best_decoded,
            "report": report,
            "evaluation_requests": self.evaluation_requests,
            "cache_hits": self.cache_hits,
            "surrogate_proposals": self.surrogate_proposals,
            "lightpath_lower_bound": self.lightpath_lower_bound,
            "gap_to_lower_bound": report.total_lightpaths - self.lightpath_lower_bound if report.feasible else None,
            "optimality_certified": report.feasible and report.total_lightpaths == self.lightpath_lower_bound,
            "objective_certified": (
                self._lightpath_only and report.feasible
                and report.total_lightpaths == self.lightpath_lower_bound
            ),
            "lower_bound_source": self.lower_bound_source,
            "evaluations_to_bound": self.evaluations_to_bound,
            "runtime_to_bound_s": self.runtime_to_bound_s,
        }

    def _can_evaluate(self, chrom: StrictChromosome) -> bool:
        if self.cfg.evaluation_budget is None or self.full_evaluations < self.cfg.evaluation_budget:
            return True
        return self.instance.chromosome_key(chrom) in self.cache

    def _continue(self, generation: int) -> bool:
        if self.cfg.max_generations is not None and generation >= self.cfg.max_generations:
            return False
        # A finite search space can be exhausted before a unique-evaluation
        # budget is consumed.  Bound legacy budget-only runs so cache hits can
        # never create an infinite loop after convergence.
        if self.cfg.max_generations is None and self.cfg.evaluation_budget is not None:
            implicit_limit = max(10, 5 * math.ceil(self.cfg.evaluation_budget / self.cfg.population_size))
            if generation >= implicit_limit:
                return False
        if self.cfg.evaluation_budget is not None and self.full_evaluations >= self.cfg.evaluation_budget:
            return False
        if (self.cfg.stop_on_bound and self._lightpath_only and self.best_report is not None
                and self.best_report.feasible
                and self.best_report.total_lightpaths == self.lightpath_lower_bound):
            return False
        return True

    def run(self, resume_state: Optional[Dict[str, Any]] = None) -> StrictGAResult:
        self._start_time = perf_counter()
        if self.cfg.checkpoint_interval_s is not None:
            self._next_checkpoint_at = self._start_time + max(0.1, self.cfg.checkpoint_interval_s)
        if self.cfg.progress_interval_s is not None:
            self._next_progress_at = self._start_time
        if resume_state is None:
            self.evaluate(self.instance.baseline.copy())
            population = self._initial_population()
            history: List[StrictGeneration] = []
            generation = 0
            stagnant = 0
        else:
            population, history, generation, stagnant = self._restore_state(resume_state)

        while self._continue(generation):
            rank_before = self.best_report.rank() if self.best_report is not None else None
            scored = []
            for chrom in population:
                if not self._can_evaluate(chrom):
                    break
                decoded, report = self.evaluate(chrom)
                scored.append((chrom, decoded, report))
            if not scored:
                break
            scored.sort(key=lambda item: item[2].rank())
            if rank_before is None or (self.best_report is not None and self.best_report.rank() < rank_before):
                stagnant = 0
            else:
                stagnant += 1

            diversity, unique_ratio, routing_diversity, lightpath_diversity = self._diversity_metrics([item[0] for item in scored])
            mutation, immigrant_fraction = self._adaptive_parameters(stagnant, diversity)
            feasible = [item[2].total_lightpaths for item in scored if item[2].feasible]
            planned_immigrants = self._immigrant_count(stagnant, immigrant_fraction)
            best_report = self.best_report
            assert best_report is not None
            history.append(StrictGeneration(
                generation=generation,
                evaluations=self.full_evaluations,
                evaluation_requests=self.evaluation_requests,
                cache_hits=self.cache_hits,
                unique_ratio=unique_ratio,
                routing_diversity=routing_diversity,
                lightpath_diversity=lightpath_diversity,
                best_lightpaths=best_report.total_lightpaths if best_report.feasible else (min(feasible) if feasible else None),
                lightpath_lower_bound=self.lightpath_lower_bound,
                gap_to_lower_bound=(best_report.total_lightpaths - self.lightpath_lower_bound) if best_report.feasible else None,
                best_rank=best_report.rank(),
                feasible_rate=len(feasible) / len(scored),
                diversity=diversity,
                mutation_rate=mutation,
                stagnant_generations=stagnant,
                immigrants=planned_immigrants,
            ))
            generation += 1
            self._emit_progress(generation)
            if not self._continue(generation):
                break
            assert self.best_chromosome is not None
            population = self._next_generation(scored, self.best_chromosome, stagnant, diversity)
            time_checkpoint_due = (
                self.cfg.checkpoint_interval_s is not None
                and self._next_checkpoint_at is not None
                and perf_counter() >= self._next_checkpoint_at
            )
            generation_checkpoint_due = (
                self.cfg.checkpoint_interval_s is None
                and self.cfg.checkpoint_interval > 0
                and generation % self.cfg.checkpoint_interval == 0
            )
            if self.cfg.checkpoint_callback and (time_checkpoint_due or generation_checkpoint_due):
                io_start = perf_counter()
                self.cfg.checkpoint_callback(self._export_state(population, history, generation, stagnant))
                self.checkpoint_io_s += perf_counter() - io_start
                if time_checkpoint_due:
                    self._next_checkpoint_at = perf_counter() + max(0.1, self.cfg.checkpoint_interval_s or 0.1)

        if self.cfg.evaluation_budget is not None and self.full_evaluations >= self.cfg.evaluation_budget:
            stop_reason = "evaluation_budget"
        elif (self.cfg.stop_on_bound and self.best_report is not None and self.best_report.feasible
              and self.best_report.total_lightpaths == self.lightpath_lower_bound):
            stop_reason = "optimal_bound"
        elif self.cfg.max_generations is not None and generation >= self.cfg.max_generations:
            stop_reason = "generation_limit"
        else:
            stop_reason = "search_exhausted"
        if self.cfg.evaluation_budget is not None and self.full_evaluations in self.cfg.checkpoint_evaluations:
            self._capture_snapshot(self.full_evaluations)
        assert self.best_chromosome is not None and self.best_decoded is not None and self.best_report is not None
        gap = self.best_report.total_lightpaths - self.lightpath_lower_bound if self.best_report.feasible else None

        return StrictGAResult(
            best_chromosome=self.best_chromosome,
            best_decoded=self.best_decoded,
            best_report=self.best_report,
            history=history,
            evaluations=self.full_evaluations,
            evaluation_requests=self.evaluation_requests,
            cache_hits=self.cache_hits,
            generations=len(history),
            runtime_s=self._elapsed(),
            lightpath_lower_bound=self.lightpath_lower_bound,
            gap_to_lower_bound=gap,
            optimality_certified=self.best_report.feasible and gap == 0,
            evaluations_to_bound=self.evaluations_to_bound,
            runtime_to_bound_s=self.runtime_to_bound_s,
            stop_reason=stop_reason,
            budget_completed=self.cfg.evaluation_budget is None or self.full_evaluations >= self.cfg.evaluation_budget,
            surrogate_proposals=self.surrogate_proposals,
            operator_stats=self.operator_stats,
            snapshots=self.snapshots,
            checkpoint_io_s=self.checkpoint_io_s,
            wall_clock_s=self._wall_elapsed(),
            validator_calls=self.validator_calls,
            lower_bound_source=self.lower_bound_source,
            objective_certified=(
                self._lightpath_only and self.best_report.feasible and gap == 0
            ),
            # Only retained on request: a few hundred chromosomes per slot
            # would otherwise ride along in every pickled result.
            final_population=(
                [chrom.copy() for chrom in population]
                if self.cfg.retain_final_population
                else []
            ),
        )

    def _initial_population(self) -> List[StrictChromosome]:
        baseline = self._repair(self.instance.baseline.copy())
        population = [baseline]
        seen = {self.instance.chromosome_key(population[0])}
        self._seed_warm_start(population, seen)
        demand_count = len(self.instance.demands)
        if self.cfg.profile in {"complete", "lightpath_beam"}:
            seed_operators = ("guided", "grouped") if self.cfg.profile == "complete" else ("lightpath_move", "beam_search")
            pools: Dict[str, List[Tuple[Tuple[float, ...], StrictChromosome]]] = {name: [] for name in seed_operators}
            seed_start = self.full_evaluations
            turn = 0
            while (self.full_evaluations - seed_start < self.cfg.guided_seed_budget
                   and self.full_evaluations < (self.cfg.evaluation_budget or math.inf)):
                name = seed_operators[turn % len(seed_operators)]
                if name == "guided":
                    candidate = self._mutate_guided(baseline)
                elif name == "grouped":
                    candidate = self._mutate_grouped(baseline)
                elif name == "lightpath_move":
                    candidate = self._mutate_lightpath_move(baseline)
                else:
                    candidate = self._mutate_beam_search(baseline)
                candidate = self._repair(candidate)
                key = self.instance.chromosome_key(candidate)
                turn += 1
                if key in self.cache:
                    if turn > 4 * max(1, self.cfg.guided_seed_budget):
                        break
                    continue
                self._mark_candidate(candidate, name)
                _, report = self.evaluate(candidate)
                pools[name].append((report.rank(), candidate))
            for name, count in zip(seed_operators, (5, 4)):
                for _, candidate in sorted(pools[name], key=lambda item: item[0]):
                    key = self.instance.chromosome_key(candidate)
                    if key not in seen:
                        population.append(candidate)
                        seen.add(key)
                    if sum(1 for item in population[1:] if self._candidate_sources.get(self.instance.chromosome_key(item)) == name) >= count:
                        break
        while len(population) < self.cfg.population_size:
            child = self.instance.baseline.copy()
            # Broad but still MBB-friendly initialization: most individuals
            # remain near z0, while a minority receives a larger route block.
            if self.rng.random() < 0.75:
                changes = self.rng.randint(1, max(1, min(4, demand_count)))
            else:
                changes = self.rng.randint(2, max(2, min(12, demand_count)))
            child = self._perturb_routes(child, changes)
            if self.rng.random() < 0.35:
                child = self._mutate_optical(child)
            child = self._repair(child)
            child = self._novelize(child, seen, max_changes=max(2, changes))
            population.append(child)
            seen.add(self.instance.chromosome_key(child))
        return population

    def _seed_warm_start(self, population: List[StrictChromosome], seen: set) -> None:
        """Insert chromosomes projected from the previous slot.

        Returns before touching ``self.rng`` when there are no seeds, so a
        default run draws exactly the random sequence it always did.  Each seed
        is repaired against *this* slot's demands, which prunes lightpaths left
        over from demands that have since departed.
        """
        if not self.cfg.warm_start_seeds:
            return
        limit = max(1, self.cfg.population_size - 1)
        if self.cfg.warm_start_policy == "replace":
            limit = max(1, int(0.75 * self.cfg.population_size))
        for seed in self.cfg.warm_start_seeds[:limit]:
            child = self._repair(seed.copy())
            key = self.instance.chromosome_key(child)
            if key in seen:
                continue
            self._mark_candidate(child, "warm_start")
            population.append(child)
            seen.add(key)

    def _route_loads(self, chrom: StrictChromosome) -> Dict[int, float]:
        key = tuple(chrom.routing_genes)
        cached = self._routing_load_cache.get(key)
        if cached is not None:
            return dict(cached)
        loads: Dict[int, float] = {}
        for d_idx, demand in enumerate(self.instance.demands):
            if d_idx >= len(chrom.routing_genes):
                continue
            route_idx = chrom.routing_genes[d_idx]
            candidates = self.instance.demand_paths[d_idx]
            if not 0 <= route_idx < len(candidates):
                continue
            for index in self._route_arcs[d_idx][route_idx]:
                loads[index] = loads.get(index, 0.0) + demand.bandwidth
        self._routing_load_cache[key] = dict(loads)
        return loads

    def _required_from_loads(self, loads: Dict[int, float]) -> Dict[int, int]:
        """Lightpaths each arc needs.  Shared by repair and the surrogate.

        The two used to carry identical inline copies of this expression; a
        drift between them would change every search trajectory silently.
        """
        if self.cfg.capacity_safety_margin <= 0.0:
            # Match the validator's 1e-9 capacity tolerance.  Without it, a
            # load represented as 80.00000000000001 could spuriously require
            # two lightpaths even though it is feasible on one 80-Gbps
            # lightpath.
            return {
                arc: max(0, math.ceil((load - 1e-9) / self.instance.capacity))
                for arc, load in loads.items()
                if load > 1e-9
            }
        effective = self.instance.capacity * (1.0 - self.cfg.capacity_safety_margin)
        return {
            arc: max(0, math.ceil((load - 1e-9) / effective))
            for arc, load in loads.items()
            if load > 1e-9
        }

    def _required_counts(self, chrom: StrictChromosome) -> Dict[int, int]:
        return self._required_from_loads(self._route_loads(chrom))

    @staticmethod
    def _gene_key(gene: LightpathGene) -> Tuple[int, int, Optional[int]]:
        return gene.ip_arc, gene.optical_path, gene.slot_hint

    def _repair(self, chrom: StrictChromosome) -> StrictChromosome:
        """Meet capacity while preserving enough z0 genes to respect rho.

        The reference profile retains the historical minimum-count repair.
        Later profiles may keep surplus baseline lightpaths because capacity
        is an inequality and strict reconfiguration is bounded by q+ + q-.
        """
        repaired = chrom.copy()
        required = self._required_counts(repaired)
        current: Dict[int, List[LightpathGene]] = {}
        baseline: Dict[int, List[LightpathGene]] = {}
        for gene in repaired.lightpaths:
            current.setdefault(gene.ip_arc, []).append(gene)
        for gene in self.instance.baseline.lightpaths:
            baseline.setdefault(gene.ip_arc, []).append(gene)

        normalized: List[LightpathGene] = []
        for arc in sorted(required):
            need = required[arc]
            available = list(current.get(arc, []))
            selected: List[LightpathGene] = []
            # Exact z0 genes have first priority.
            for old in baseline.get(arc, []):
                if len(selected) >= need:
                    break
                try:
                    idx = next(i for i, gene in enumerate(available) if self._gene_key(gene) == self._gene_key(old))
                except StopIteration:
                    continue
                selected.append(available.pop(idx))
            while available and len(selected) < need:
                selected.append(available.pop(0))
            # Reintroduce unused z0 genes before creating a new lightpath.
            used = [self._gene_key(gene) for gene in selected]
            for old in baseline.get(arc, []):
                if len(selected) >= need:
                    break
                key = self._gene_key(old)
                if key in used:
                    used.remove(key)
                else:
                    selected.append(old)
            while len(selected) < need:
                choices = list(range(len(self.instance.optical_paths[arc])))
                if not choices:
                    break
                old_paths = [gene.optical_path for gene in baseline.get(arc, [])]
                path = self.rng.choice(old_paths) if old_paths and self.rng.random() < 0.75 else self.rng.choice(choices)
                selected.append(LightpathGene(arc, path, None))
            normalized.extend(selected[:need])
        if self.cfg.profile != "reference":
            baseline_counts = Counter(self._gene_key(gene) for gene in self.instance.baseline.lightpaths)
            final_counts = Counter(self._gene_key(gene) for gene in normalized)
            additions = final_counts - baseline_counts
            removals = baseline_counts - final_counts
            distance = sum(additions.values()) + sum(removals.values())
            if distance > self.instance.rho:
                baseline_lookup = {self._gene_key(gene): gene for gene in self.instance.baseline.lightpaths}
                for key in removals.elements():
                    normalized.append(baseline_lookup[key])
                    distance -= 1
                    if distance <= self.instance.rho:
                        break
        repaired.lightpaths = normalized
        return repaired

    def _select(self, scored):
        pool = self.rng.sample(scored, min(self.cfg.tournament_size, len(scored)))
        return min(pool, key=lambda item: item[2].rank())[0]

    def _crossover(self, a: StrictChromosome, b: StrictChromosome) -> Tuple[StrictChromosome, StrictChromosome]:
        if self.cfg.profile in {"resource_crossover", "complete", "lightpath_move", "lightpath_beam"}:
            return self._resource_crossover(a, b)
        return self._reference_crossover(a, b)

    def _reference_crossover(self, a: StrictChromosome, b: StrictChromosome) -> Tuple[StrictChromosome, StrictChromosome]:
        r1, r2 = list(a.routing_genes), list(b.routing_genes)
        if len(r1) >= 2:
            x, y = sorted(self.rng.sample(range(len(r1)), 2))
            r1[x:y + 1], r2[x:y + 1] = r2[x:y + 1], r1[x:y + 1]
        by_arc_a: Dict[int, List[LightpathGene]] = {}
        by_arc_b: Dict[int, List[LightpathGene]] = {}
        for gene in a.lightpaths:
            by_arc_a.setdefault(gene.ip_arc, []).append(gene)
        for gene in b.lightpaths:
            by_arc_b.setdefault(gene.ip_arc, []).append(gene)
        g1: List[LightpathGene] = []
        g2: List[LightpathGene] = []
        for arc in range(len(self.instance.ip_arcs)):
            if self.rng.random() < 0.5:
                g1.extend(by_arc_a.get(arc, [])); g2.extend(by_arc_b.get(arc, []))
            else:
                g1.extend(by_arc_b.get(arc, [])); g2.extend(by_arc_a.get(arc, []))
        return StrictChromosome(r1, g1), StrictChromosome(r2, g2)

    def _route_arc_indices(self, demand_index: int, route_index: int) -> set[int]:
        return set(self._route_arcs[demand_index][route_index])

    def _resource_crossover(self, a: StrictChromosome, b: StrictChromosome) -> Tuple[StrictChromosome, StrictChromosome]:
        arcs_to_demands: Dict[int, List[int]] = {}
        for d_idx in range(min(len(a.routing_genes), len(b.routing_genes))):
            arcs = self._route_arc_indices(d_idx, a.routing_genes[d_idx]) | self._route_arc_indices(d_idx, b.routing_genes[d_idx])
            for arc in arcs:
                arcs_to_demands.setdefault(arc, []).append(d_idx)
        if not arcs_to_demands:
            return a.copy(), b.copy()
        target = self.rng.choice(sorted(arcs_to_demands))
        group = list(arcs_to_demands[target])
        if len(group) > 8:
            group = self.rng.sample(group, 8)
        r1, r2 = list(a.routing_genes), list(b.routing_genes)
        for d_idx in group:
            r1[d_idx], r2[d_idx] = r2[d_idx], r1[d_idx]
        # Keep baseline-compatible optical genes from both parents; repair
        # chooses the subset required by each inherited routing block.
        genes1 = list(a.lightpaths) + [g for g in b.lightpaths if g.ip_arc == target]
        genes2 = list(b.lightpaths) + [g for g in a.lightpaths if g.ip_arc == target]
        child1, child2 = StrictChromosome(r1, genes1), StrictChromosome(r2, genes2)
        self.operator_stats["resource_crossover"]["calls"] += 1
        self._mark_candidate(child1, "resource_crossover")
        self._mark_candidate(child2, "resource_crossover")
        return child1, child2

    def _perturb_routes(self, chrom: StrictChromosome, count: int) -> StrictChromosome:
        child = chrom.copy()
        eligible = [i for i, paths in enumerate(self.instance.demand_paths) if len(paths) > 1]
        if not eligible:
            return child
        for d in self.rng.sample(eligible, min(count, len(eligible))):
            old = child.routing_genes[d]
            child.routing_genes[d] = self.rng.choice([x for x in range(len(self.instance.demand_paths[d])) if x != old])
        return child

    def _mutate_optical(self, chrom: StrictChromosome) -> StrictChromosome:
        child = chrom.copy()
        if not child.lightpaths:
            return child
        idx = self.rng.randrange(len(child.lightpaths))
        gene = child.lightpaths[idx]
        if len(self.instance.optical_paths[gene.ip_arc]) > 1 and self.rng.random() < 0.65:
            paths = [p for p in range(len(self.instance.optical_paths[gene.ip_arc])) if p != gene.optical_path]
            child.lightpaths[idx] = LightpathGene(gene.ip_arc, self.rng.choice(paths), None)
        else:
            child.lightpaths[idx] = LightpathGene(gene.ip_arc, gene.optical_path, self.rng.randrange(self.instance.slots))
        return child

    def _mark_candidate(self, chrom: StrictChromosome, source: str) -> None:
        key = self.instance.chromosome_key(chrom)
        if key not in self._candidate_sources:
            self._candidate_sources[key] = source
            if source in self.operator_stats:
                self.operator_stats[source]["generated"] = self.operator_stats[source].get("generated", 0) + 1

    def _transceiver_pressure(self, required: Dict[int, int]) -> Dict[int, int]:
        """Transceivers each node would terminate under ``required``."""
        usage: Dict[int, int] = {}
        arcs = self.instance.ip_arcs
        for arc, count in required.items():
            u, v = arcs[arc]
            usage[u] = usage.get(u, 0) + count
            usage[v] = usage.get(v, 0) + count
        return usage

    def _over_limit(self, usage: Dict[int, int]) -> int:
        total = 0
        for node, used in usage.items():
            limit = self._transceiver_limits.get(node)
            if limit is not None and used > limit:
                total += used - limit
        return total

    def _transceiver_excess(self, required: Dict[int, int]) -> int:
        """Steady state plus the make-before-break transient.

        The transient matters on its own: a slot can be comfortable both
        before and after and still be infeasible in between, because z0's
        lightpaths are only released once the new ones are up.  Approximating
        the transient count on an arc as ``max(z0, required)`` is enough to
        give the operators a gradient; the validator checks it exactly.
        """
        if not self._transceiver_limits:
            return 0
        steady = self._over_limit(self._transceiver_pressure(required))
        if not self._mbb_transceiver_check:
            return steady
        transient_counts = {
            arc: max(self._baseline_arc_counts.get(arc, 0), required.get(arc, 0))
            for arc in set(required) | set(self._baseline_arc_counts)
        }
        transient = self._over_limit(self._transceiver_pressure(transient_counts))
        return steady + transient

    def _surrogate_score(self, chrom: StrictChromosome) -> Tuple[int, int, float]:
        return self._surrogate_score_from_loads(chrom, self._route_loads(chrom))

    def _surrogate_score_from_loads(self, chrom: StrictChromosome,
                                    loads: Dict[int, float]) -> Tuple[int, int, float]:
        required = self._required_from_loads(loads)
        # Transceiver excess is folded into the leading term rather than put
        # ahead of it, because several operators gate on `score[0] <
        # current[0]` meaning "this costs strictly less"; a separate leading
        # field would make that comparison 0 < 0 and silently reject every
        # proposal.  Without the term the operators are blind to the one
        # constraint a minimum-lightpath solution actually breaks here: repair
        # lands on 260 lightpaths with no capacity violation at all and nine
        # transceivers too many at a single hub, and nothing in the search
        # would ever steer traffic around it.  The term is identically zero
        # when no limits are configured, so every single-period instance
        # scores exactly as before.
        excess = self._transceiver_excess(required)
        baseline = Counter(g.ip_arc for g in self.instance.baseline.lightpaths)
        additions = sum(max(0, count - baseline.get(arc, 0)) for arc, count in required.items())
        delay = 0.0
        for d_idx, route_idx in enumerate(chrom.routing_genes):
            if 0 <= route_idx < len(self.instance.demand_paths[d_idx]):
                delay += self.instance.demands[d_idx].bandwidth * (len(self.instance.demand_paths[d_idx][route_idx]) - 1)
        return sum(required.values()) + TRANSCEIVER_EXCESS_PENALTY * excess, additions, delay

    def _incremental_loads(self, loads: Dict[int, float], demand_index: int,
                           old_route: int, new_route: int) -> Dict[int, float]:
        """Update only the arcs touched by one demand; useful to beam search.

        This is deliberately checked by unit tests against ``_route_loads``;
        it is a surrogate calculation and never substitutes strict decode or
        validation.
        """
        changed = dict(loads)
        bandwidth = self.instance.demands[demand_index].bandwidth
        for arc in self._route_arcs[demand_index][old_route]:
            changed[arc] = changed.get(arc, 0.0) - bandwidth
            if changed[arc] <= 1e-9:
                changed.pop(arc, None)
        for arc in self._route_arcs[demand_index][new_route]:
            changed[arc] = changed.get(arc, 0.0) + bandwidth
        return changed

    def _target_arcs(self, chrom: StrictChromosome) -> List[int]:
        loads = self._route_loads(chrom)
        capacity = self.instance.capacity
        if not self._transceiver_limits:
            return sorted(
                loads,
                key=lambda arc: (loads[arc] - max(0, math.ceil(loads[arc] / capacity) - 1) * capacity, -loads[arc], arc),
            )
        # Arcs touching an over-subscribed router come first: that is where a
        # reroute can remove a violation rather than merely shave cost.
        required = self._required_from_loads(loads)
        transient_counts = {
            arc: max(self._baseline_arc_counts.get(arc, 0), required.get(arc, 0))
            for arc in set(required) | set(self._baseline_arc_counts)
        }
        usage = self._transceiver_pressure(transient_counts)
        over = {
            node: used - limit
            for node, limit in self._transceiver_limits.items()
            if (used := usage.get(node, 0)) > limit
        }

        def pressure(arc: int) -> int:
            u, v = self.instance.ip_arcs[arc]
            return max(over.get(u, 0), over.get(v, 0))

        return sorted(
            loads,
            key=lambda arc: (
                -pressure(arc),
                loads[arc] - max(0, math.ceil(loads[arc] / capacity) - 1) * capacity,
                -loads[arc],
                arc,
            ),
        )

    def _mutate_guided(self, chrom: StrictChromosome) -> StrictChromosome:
        self.operator_stats["guided"]["calls"] += 1
        current_score = self._surrogate_score(chrom)
        proposals: List[Tuple[Tuple[int, int, float], StrictChromosome]] = []
        demand_order = list(range(len(self.instance.demands)))
        self.rng.shuffle(demand_order)
        for target in self._target_arcs(chrom):
            for d_idx in demand_order:
                old_route = chrom.routing_genes[d_idx]
                if target not in self._route_arc_indices(d_idx, old_route):
                    continue
                alternatives = list(range(len(self.instance.demand_paths[d_idx])))
                self.rng.shuffle(alternatives)
                for route in alternatives:
                    if route == old_route or target in self._route_arc_indices(d_idx, route):
                        continue
                    child = chrom.copy()
                    child.routing_genes[d_idx] = route
                    score = self._surrogate_score(child)
                    proposals.append((score, child))
                    self.surrogate_proposals += 1
                    self.operator_stats["guided"]["proposals"] += 1
                    if len(proposals) >= self.cfg.max_surrogate_proposals:
                        break
                if len(proposals) >= self.cfg.max_surrogate_proposals:
                    break
            if len(proposals) >= self.cfg.max_surrogate_proposals:
                break
        improving = [item for item in proposals if item[0] < current_score and item[0][0] < current_score[0]]
        if improving:
            self.operator_stats["guided"]["surrogate_improving"] += 1
            child = min(improving, key=lambda item: item[0])[1]
        else:
            child = self._perturb_routes(chrom, 1)
        self._last_operator = "guided"
        self._mark_candidate(child, "guided")
        return child

    def _mutate_lightpath_move(self, chrom: StrictChromosome) -> StrictChromosome:
        """Move one demand across a capacity threshold to shed a lightpath.

        A proposal is only ranked by its load surrogate here.  The offspring
        subsequently goes through repair, spectrum decoding and the strict
        MBB validator in the normal evaluation pipeline before it can affect
        the incumbent.
        """
        start = perf_counter()
        stats = self.operator_stats["lightpath_move"]
        stats["calls"] += 1
        loads = self._route_loads(chrom)
        current_score = self._surrogate_score_from_loads(chrom, loads)
        proposals: List[Tuple[Tuple[int, int, float], StrictChromosome]] = []
        demand_order = list(range(len(self.instance.demands)))
        self.rng.shuffle(demand_order)
        for target in self._target_arcs(chrom):
            for d_idx in demand_order:
                old_route = chrom.routing_genes[d_idx]
                if target not in self._route_arcs[d_idx][old_route]:
                    continue
                alternatives = [
                    route for route in range(len(self.instance.demand_paths[d_idx]))
                    if route != old_route and target not in self._route_arcs[d_idx][route]
                ]
                self.rng.shuffle(alternatives)
                for route in alternatives:
                    child = chrom.copy()
                    child.routing_genes[d_idx] = route
                    score = self._surrogate_score_from_loads(
                        child, self._incremental_loads(loads, d_idx, old_route, route)
                    )
                    proposals.append((score, child))
                    self.surrogate_proposals += 1
                    stats["proposals"] += 1
                    if len(proposals) >= self.cfg.max_surrogate_proposals:
                        break
                if len(proposals) >= self.cfg.max_surrogate_proposals:
                    break
            if len(proposals) >= self.cfg.max_surrogate_proposals:
                break
        improving = [proposal for proposal in proposals if proposal[0][0] < current_score[0]]
        if improving:
            stats["surrogate_improving"] += 1
            child = min(improving, key=lambda item: item[0])[1]
        else:
            child = self._perturb_routes(chrom, 1)
        stats["time_s"] += perf_counter() - start
        self._last_operator = "lightpath_move"
        self._mark_candidate(child, "lightpath_move")
        return self._repair(child)

    def _mutate_beam_search(self, chrom: StrictChromosome) -> StrictChromosome:
        """Bounded multi-demand search that permits non-improving intermediates.

        There are at most 8 selected demands, a width of 4 and depth of 4.
        Each depth produces no more than 12 expansions.  The beam scores only
        help choose a final chromosome; strict feasibility is established only
        once that final chromosome is evaluated by the normal pipeline.
        """
        start = perf_counter()
        stats = self.operator_stats["beam_search"]
        stats["calls"] += 1
        initial_loads = self._route_loads(chrom)
        current_score = self._surrogate_score_from_loads(chrom, initial_loads)
        final_candidates: List[Tuple[Tuple[int, int, float], StrictChromosome]] = []
        for target in self._target_arcs(chrom):
            demand_indices = [
                d_idx for d_idx, route in enumerate(chrom.routing_genes)
                if target in self._route_arcs[d_idx][route]
            ]
            self.rng.shuffle(demand_indices)
            demand_indices = demand_indices[:8]
            if not demand_indices:
                continue
            beam: List[Tuple[Tuple[int, int, float], StrictChromosome, Dict[int, float], frozenset[int]]] = [
                (current_score, chrom.copy(), initial_loads, frozenset())
            ]
            for _depth in range(4):
                expanded: List[Tuple[Tuple[int, int, float], StrictChromosome, Dict[int, float], frozenset[int]]] = []
                for _score, parent, parent_loads, changed_demands in beam:
                    for d_idx in demand_indices:
                        if d_idx in changed_demands:
                            continue
                        old_route = parent.routing_genes[d_idx]
                        alternatives = [
                            route for route in range(len(self.instance.demand_paths[d_idx]))
                            if route != old_route and target not in self._route_arcs[d_idx][route]
                        ]
                        self.rng.shuffle(alternatives)
                        for route in alternatives:
                            child = parent.copy()
                            child.routing_genes[d_idx] = route
                            loads = self._incremental_loads(parent_loads, d_idx, old_route, route)
                            score = self._surrogate_score_from_loads(child, loads)
                            expanded.append((score, child, loads, changed_demands | {d_idx}))
                            self.surrogate_proposals += 1
                            stats["proposals"] += 1
                            if len(expanded) >= self.cfg.max_surrogate_proposals:
                                break
                        if len(expanded) >= self.cfg.max_surrogate_proposals:
                            break
                    if len(expanded) >= self.cfg.max_surrogate_proposals:
                        break
                if not expanded:
                    break
                expanded.sort(key=lambda item: item[0])
                beam = expanded[:4]
                final_candidates.extend((score, candidate) for score, candidate, _, _ in beam)
            if final_candidates:
                break
        improving = [candidate for candidate in final_candidates if candidate[0][0] < current_score[0]]
        if improving:
            stats["surrogate_improving"] += 1
            child = min(improving, key=lambda item: item[0])[1]
        elif final_candidates:
            # A non-improving endpoint is still a valid exploratory proposal;
            # it cannot be credited as an improvement before strict evaluation.
            child = min(final_candidates, key=lambda item: item[0])[1]
        else:
            child = self._perturb_routes(chrom, max(2, min(4, len(chrom.routing_genes))))
        stats["time_s"] += perf_counter() - start
        self._last_operator = "beam_search"
        self._mark_candidate(child, "beam_search")
        return self._repair(child)

    def _mutate_grouped(self, chrom: StrictChromosome) -> StrictChromosome:
        self.operator_stats["grouped"]["calls"] += 1
        current_score = self._surrogate_score(chrom)
        proposals: List[Tuple[Tuple[int, int, float], StrictChromosome]] = []
        for target in self._target_arcs(chrom):
            candidates = [d for d in range(len(self.instance.demands))
                          if target in self._route_arc_indices(d, chrom.routing_genes[d])]
            self.rng.shuffle(candidates)
            candidates = candidates[:8]
            alternatives: Dict[int, List[int]] = {}
            for d_idx in candidates:
                routes = [r for r in range(len(self.instance.demand_paths[d_idx]))
                          if r != chrom.routing_genes[d_idx] and target not in self._route_arc_indices(d_idx, r)]
                if routes:
                    alternatives[d_idx] = routes
            eligible = list(alternatives)
            for size in range(2, min(4, len(eligible)) + 1):
                for group in combinations(eligible, size):
                    child = chrom.copy()
                    for d_idx in group:
                        best_route = min(alternatives[d_idx], key=lambda route: self._route_change_score(child, d_idx, route))
                        child.routing_genes[d_idx] = best_route
                    score = self._surrogate_score(child)
                    proposals.append((score, child))
                    self.surrogate_proposals += 1
                    self.operator_stats["grouped"]["proposals"] += 1
                    if len(proposals) >= self.cfg.max_surrogate_proposals:
                        break
                if len(proposals) >= self.cfg.max_surrogate_proposals:
                    break
            if len(proposals) >= self.cfg.max_surrogate_proposals:
                break
        improving = [item for item in proposals if item[0] < current_score and item[0][0] < current_score[0]]
        if improving:
            self.operator_stats["grouped"]["surrogate_improving"] += 1
            child = min(improving, key=lambda item: item[0])[1]
        else:
            child = self._perturb_routes(chrom, max(2, min(4, len(self.instance.demands))))
        self._last_operator = "grouped"
        self._mark_candidate(child, "grouped")
        return child

    def _route_change_score(self, chrom: StrictChromosome, demand_index: int, route_index: int) -> Tuple[int, int, float]:
        candidate = chrom.copy()
        candidate.routing_genes[demand_index] = route_index
        return self._surrogate_score(candidate)

    def _mutate(self, chrom: StrictChromosome, scale: int = 1) -> StrictChromosome:
        if self.cfg.profile == "lightpath_beam":
            action = self.rng.choices(
                ["lightpath_move", "beam_search", "reroute", "optical", "baseline_pull"],
                weights=[50, 25, 15, 5, 5],
            )[0]
        elif self.cfg.profile == "lightpath_move":
            action = self.rng.choices(
                ["lightpath_move", "reroute", "optical", "baseline_pull"],
                weights=[50, 35, 10, 5],
            )[0]
        elif self.cfg.profile in {"grouped", "resource_crossover", "complete"}:
            action = self.rng.choices(
                ["guided", "grouped", "reroute", "optical", "baseline_pull"],
                weights=[50, 25, 15, 5, 5],
            )[0]
        elif self.cfg.profile == "guided":
            action = self.rng.choices(
                ["guided", "reroute", "optical", "baseline_pull"],
                weights=[70, 15, 10, 5],
            )[0]
        else:
            action = self.rng.choices(
                ["reroute", "multi_reroute", "optical", "baseline_pull"],
                weights=[45, 30, 15, 10],
            )[0]
        if action == "guided":
            return self._mutate_guided(chrom)
        if action == "grouped":
            return self._mutate_grouped(chrom)
        if action == "lightpath_move":
            return self._mutate_lightpath_move(chrom)
        if action == "beam_search":
            return self._mutate_beam_search(chrom)
        if action == "reroute":
            child = self._perturb_routes(chrom, 1)
            source = "reroute"
            self.operator_stats[source]["calls"] += 1
            self._last_operator = source
            self._mark_candidate(child, source)
            return child
        if action == "multi_reroute":
            child = self._perturb_routes(chrom, self.rng.randint(2, max(2, scale)))
            source = "reroute"
            self.operator_stats[source]["calls"] += 1
            self._last_operator = source
            self._mark_candidate(child, source)
            return child
        if action == "optical":
            child = self._mutate_optical(chrom)
            source = "optical"
            self.operator_stats[source]["calls"] += 1
            self._last_operator = source
            self._mark_candidate(child, source)
            return child
        child = chrom.copy()
        if child.lightpaths:
            idx = self.rng.randrange(len(child.lightpaths))
            arc = child.lightpaths[idx].ip_arc
            old = [gene for gene in self.instance.baseline.lightpaths if gene.ip_arc == arc]
            if old:
                child.lightpaths[idx] = self.rng.choice(old)
        source = "baseline_pull"
        self.operator_stats[source]["calls"] += 1
        self._last_operator = source
        self._mark_candidate(child, source)
        return child

    def _diversity_metrics(self, population: Sequence[StrictChromosome]) -> Tuple[float, float, float, float]:
        if len(population) <= 1:
            return 0.0, 0.0, 0.0, 0.0
        unique_ratio = len({self.instance.chromosome_key(chrom) for chrom in population}) / len(population)
        route_distances: List[float] = []
        lightpath_distances: List[float] = []
        for first, second in combinations(population, 2):
            length = max(len(first.routing_genes), len(second.routing_genes), 1)
            differences = sum(a != b for a, b in zip(first.routing_genes, second.routing_genes))
            differences += abs(len(first.routing_genes) - len(second.routing_genes))
            route_distances.append(differences / length)
            left = Counter(self._gene_key(gene) for gene in first.lightpaths)
            right = Counter(self._gene_key(gene) for gene in second.lightpaths)
            symmetric = sum((left - right).values()) + sum((right - left).values())
            lightpath_distances.append(symmetric / max(1, sum(left.values()) + sum(right.values())))
        routing = sum(route_distances) / len(route_distances)
        lightpaths = sum(lightpath_distances) / len(lightpath_distances)
        if self.cfg.profile in {"complete", "lightpath_move", "lightpath_beam"}:
            combined = 0.7 * routing + 0.3 * lightpaths
        else:
            combined = 0.65 * unique_ratio + 0.35 * routing
        return combined, unique_ratio, routing, lightpaths

    def _population_diversity(self, population: Sequence[StrictChromosome]) -> float:
        return self._diversity_metrics(population)[0]

    def _adaptive_parameters(self, stagnant: int, diversity: float) -> Tuple[float, float]:
        mutation = self.cfg.mutation_rate
        immigrants = self.cfg.immigrant_fraction
        if diversity < 0.45:
            mutation = max(mutation, 0.35)
            immigrants = max(immigrants, 0.10)
        if stagnant >= self.cfg.stagnation_window:
            mutation = max(mutation, 0.45)
            immigrants = max(immigrants, 0.15)
        if stagnant >= 3 * self.cfg.stagnation_window:
            mutation = max(mutation, 0.70)
            immigrants = max(immigrants, 0.25)
        if stagnant >= 6 * self.cfg.stagnation_window:
            mutation = max(mutation, 0.90)
            immigrants = self.cfg.max_immigrant_fraction
        mutation = min(0.95, mutation)
        immigrants = min(self.cfg.max_immigrant_fraction, immigrants)
        if self.cfg.churn_ratio is None:
            return mutation, immigrants
        # Churn only ever raises the floor, so it can strengthen exploration
        # but never weaken the stagnation response.
        churn = min(1.0, max(0.0, self.cfg.churn_ratio))
        mutation = min(
            0.95,
            max(mutation, self.cfg.mutation_rate * (1.0 + self.cfg.churn_mutation_gain * churn)),
        )
        immigrants = min(
            self.cfg.max_immigrant_fraction,
            max(immigrants, self.cfg.immigrant_fraction * (1.0 + self.cfg.churn_immigrant_gain * churn)),
        )
        return mutation, immigrants

    def _immigrant_count(self, stagnant: int, fraction: float) -> int:
        if stagnant < self.cfg.stagnation_window:
            if self.cfg.churn_ratio is None or self.cfg.churn_immigrant_floor <= 0.0:
                return 0
            churn = min(1.0, max(0.0, self.cfg.churn_ratio))
            return int(self.cfg.population_size * self.cfg.churn_immigrant_floor * churn)
        count = max(1, int(self.cfg.population_size * fraction))
        if self.cfg.restart_interval > 0 and stagnant % self.cfg.restart_interval == 0:
            count = max(count, self.cfg.population_size // 2)
        return count

    def _novelize(self, chrom: StrictChromosome, seen: set, max_changes: int) -> StrictChromosome:
        candidate = chrom
        for attempt in range(self.cfg.duplicate_retries):
            if self.instance.chromosome_key(candidate) not in seen:
                break
            scale = min(max_changes, 2 + attempt)
            candidate = self._repair(self._mutate(candidate, scale=scale))
        return candidate

    def _export_state(self, population: List[StrictChromosome], history: List[StrictGeneration],
                      generation: int, stagnant: int) -> Dict[str, Any]:
        return {
            "population": population,
            "history": history,
            "generation": generation,
            "stagnant": stagnant,
            "full_evaluations": self.full_evaluations,
            "evaluation_requests": self.evaluation_requests,
            "cache_hits": self.cache_hits,
            "cache": self.cache,
            "best_chromosome": self.best_chromosome,
            "best_decoded": self.best_decoded,
            "best_report": self.best_report,
            "evaluations_to_bound": self.evaluations_to_bound,
            "runtime_to_bound_s": self.runtime_to_bound_s,
            "snapshots": self.snapshots,
            "surrogate_proposals": self.surrogate_proposals,
            "operator_stats": self.operator_stats,
            "candidate_sources": self._candidate_sources,
            "last_operator": self._last_operator,
            "rng_state": self.rng.getstate(),
            "runtime_s": self._elapsed(),
            "checkpoint_io_s": self.checkpoint_io_s,
            "wall_clock_s": self._wall_elapsed(),
            "validator_calls": self.validator_calls,
        }

    def _restore_state(self, state: Dict[str, Any]):
        self.full_evaluations = state["full_evaluations"]
        self.evaluation_requests = state["evaluation_requests"]
        self.cache_hits = state["cache_hits"]
        self.cache = state["cache"]
        self.best_chromosome = state["best_chromosome"]
        self.best_decoded = state["best_decoded"]
        self.best_report = state["best_report"]
        self.evaluations_to_bound = state.get("evaluations_to_bound")
        self.runtime_to_bound_s = state.get("runtime_to_bound_s")
        self.snapshots = state.get("snapshots", {})
        self.surrogate_proposals = state.get("surrogate_proposals", 0)
        self.operator_stats = state.get("operator_stats", self.operator_stats)
        for values in self.operator_stats.values():
            values.setdefault("time_s", 0.0)
        self._candidate_sources = state.get("candidate_sources", {})
        self._last_operator = state.get("last_operator")
        self.rng.setstate(state["rng_state"])
        self._prior_runtime_s = state.get("runtime_s", 0.0)
        self._prior_wall_clock_s = state.get("wall_clock_s", self._prior_runtime_s + state.get("checkpoint_io_s", 0.0))
        self.checkpoint_io_s = state.get("checkpoint_io_s", 0.0)
        self.validator_calls = state.get("validator_calls", self.full_evaluations)
        return state["population"], state["history"], state["generation"], state["stagnant"]

    def _local_search(self, chrom: StrictChromosome) -> StrictChromosome:
        if self.cfg.local_search_trials <= 0 or not self._can_evaluate(chrom):
            return chrom
        best = chrom
        _, best_report = self.evaluate(best)
        for trial in range(self.cfg.local_search_trials):
            candidate = self._perturb_routes(best, 1 + trial // 2)
            if trial % 2:
                candidate = self._mutate_optical(candidate)
            candidate = self._repair(candidate)
            if not self._can_evaluate(candidate):
                break
            _, report = self.evaluate(candidate)
            if report.rank() < best_report.rank():
                best, best_report = candidate, report
        return best

    def _next_generation(self, scored, best: StrictChromosome, stagnant: int, diversity: float) -> List[StrictChromosome]:
        elite = max(1, int(self.cfg.population_size * self.cfg.elite_ratio))
        population = [item[0].copy() for item in scored[:elite]]
        seen = {self.instance.chromosome_key(chrom) for chrom in population}
        mutation, immigrant_fraction = self._adaptive_parameters(stagnant, diversity)
        immigrants = min(self.cfg.population_size - elite, self._immigrant_count(stagnant, immigrant_fraction))
        scale = max(2, min(12, 2 + stagnant // max(1, self.cfg.stagnation_window)))

        # Local restarts are centered on the incumbent, so they explore new
        # routing combinations without discarding MBB feasibility inherited
        # from z0.  Every 100 stagnant generations half the population resets.
        for _ in range(immigrants):
            child = self._perturb_routes(best, self.rng.randint(1, scale))
            if self.rng.random() < 0.5:
                child = self._mutate_optical(child)
            child = self._novelize(self._repair(child), seen, scale)
            self._mark_candidate(child, "reroute")
            population.append(child)
            seen.add(self.instance.chromosome_key(child))

        while len(population) < self.cfg.population_size:
            p1, p2 = self._select(scored), self._select(scored)
            children = self._crossover(p1, p2) if self.rng.random() < self.cfg.crossover_rate else (p1.copy(), p2.copy())
            for child in children:
                source = "resource_crossover" if self.cfg.profile in {"resource_crossover", "complete", "lightpath_move", "lightpath_beam"} else None
                if self.rng.random() < mutation:
                    child = self._mutate(child, scale=scale)
                    source = self._last_operator
                child = self._repair(child)
                child = self._novelize(child, seen, scale)
                child = self._local_search(child)
                if source:
                    self._mark_candidate(child, source)
                population.append(child)
                seen.add(self.instance.chromosome_key(child))
                if len(population) >= self.cfg.population_size:
                    break
        return population[:self.cfg.population_size]
