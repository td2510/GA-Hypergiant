"""Feasibility-first, diversity-aware GA for the strict shared model."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from time import perf_counter
from typing import Dict, List, Optional, Sequence, Tuple

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import ConstraintReport, DecodedSolution, LightpathGene, StrictChromosome, StrictInstance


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


@dataclass
class StrictGeneration:
    generation: int
    evaluations: int
    evaluation_requests: int
    cache_hits: int
    best_lightpaths: Optional[int]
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


class StrictGAEngine:
    def __init__(self, instance: StrictInstance, config: Optional[StrictGAConfig] = None):
        self.instance = instance
        self.cfg = config or StrictGAConfig()
        if self.cfg.evaluation_budget is None and self.cfg.max_generations is None:
            raise ValueError("At least one stopping limit must be enabled")
        self.rng = random.Random(self.cfg.seed)
        self.decoder = SpectrumDecoder(instance, self.cfg.decoder_policy, self.cfg.seed)
        self.validator = StrictValidator(instance)
        self.full_evaluations = 0
        self.evaluation_requests = 0
        self.cache_hits = 0
        self.cache: Dict[Tuple[object, ...], Tuple[DecodedSolution, ConstraintReport]] = {}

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
            return cached
        if self.cfg.evaluation_budget is not None and self.full_evaluations >= self.cfg.evaluation_budget:
            raise RuntimeError("StrictGA evaluation budget exhausted")
        decoded = self.decoder.decode(chrom)
        report = self.validator.evaluate(decoded)
        self.full_evaluations += 1
        self.cache[key] = (decoded, report)
        return decoded, report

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
        return True

    def run(self) -> StrictGAResult:
        start = perf_counter()
        population = self._initial_population()
        history: List[StrictGeneration] = []
        best_chrom = self.instance.baseline.copy()
        best_decoded, best_report = self.evaluate(best_chrom)
        generation = 0
        stagnant = 0

        while self._continue(generation):
            scored = []
            for chrom in population:
                if not self._can_evaluate(chrom):
                    break
                decoded, report = self.evaluate(chrom)
                scored.append((chrom, decoded, report))
            if not scored:
                break
            scored.sort(key=lambda item: item[2].rank())
            if scored[0][2].rank() < best_report.rank():
                best_chrom = scored[0][0].copy()
                best_decoded, best_report = scored[0][1], scored[0][2]
                stagnant = 0
            else:
                stagnant += 1

            diversity = self._population_diversity([item[0] for item in scored])
            mutation, immigrant_fraction = self._adaptive_parameters(stagnant, diversity)
            feasible = [item[2].total_lightpaths for item in scored if item[2].feasible]
            planned_immigrants = self._immigrant_count(stagnant, immigrant_fraction)
            history.append(StrictGeneration(
                generation=generation,
                evaluations=self.full_evaluations,
                evaluation_requests=self.evaluation_requests,
                cache_hits=self.cache_hits,
                best_lightpaths=best_report.total_lightpaths if best_report.feasible else (min(feasible) if feasible else None),
                best_rank=best_report.rank(),
                feasible_rate=len(feasible) / len(scored),
                diversity=diversity,
                mutation_rate=mutation,
                stagnant_generations=stagnant,
                immigrants=planned_immigrants,
            ))
            generation += 1
            if not self._continue(generation):
                break
            population = self._next_generation(scored, best_chrom, stagnant, diversity)

        return StrictGAResult(
            best_chromosome=best_chrom,
            best_decoded=best_decoded,
            best_report=best_report,
            history=history,
            evaluations=self.full_evaluations,
            evaluation_requests=self.evaluation_requests,
            cache_hits=self.cache_hits,
            generations=len(history),
            runtime_s=perf_counter() - start,
        )

    def _initial_population(self) -> List[StrictChromosome]:
        population = [self._repair(self.instance.baseline.copy())]
        seen = {self.instance.chromosome_key(population[0])}
        demand_count = len(self.instance.demands)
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

    def _required_counts(self, chrom: StrictChromosome) -> Dict[int, int]:
        loads: Dict[int, float] = {}
        arc_idx = {arc: i for i, arc in enumerate(self.instance.ip_arcs)}
        for d_idx, demand in enumerate(self.instance.demands):
            if d_idx >= len(chrom.routing_genes):
                continue
            route_idx = chrom.routing_genes[d_idx]
            candidates = self.instance.demand_paths[d_idx]
            if not 0 <= route_idx < len(candidates):
                continue
            for arc in zip(candidates[route_idx], candidates[route_idx][1:]):
                if arc in arc_idx:
                    idx = arc_idx[arc]
                    loads[idx] = loads.get(idx, 0.0) + demand.bandwidth
        return {arc: math.ceil(load / self.instance.capacity) for arc, load in loads.items() if load > 0}

    @staticmethod
    def _gene_key(gene: LightpathGene) -> Tuple[int, int, Optional[int]]:
        return gene.ip_arc, gene.optical_path, gene.slot_hint

    def _repair(self, chrom: StrictChromosome) -> StrictChromosome:
        """Normalize every IP arc to exactly the required lightpath count.

        z0-identical genes are retained first.  This simultaneously removes
        surplus lightpaths (the old implementation never did), reduces the
        objective and protects make-before-break reuse.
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
        repaired.lightpaths = normalized
        return repaired

    def _select(self, scored):
        pool = self.rng.sample(scored, min(self.cfg.tournament_size, len(scored)))
        return min(pool, key=lambda item: item[2].rank())[0]

    def _crossover(self, a: StrictChromosome, b: StrictChromosome) -> Tuple[StrictChromosome, StrictChromosome]:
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

    def _mutate(self, chrom: StrictChromosome, scale: int = 1) -> StrictChromosome:
        action = self.rng.choices(
            ["reroute", "multi_reroute", "optical", "baseline_pull"],
            weights=[45, 30, 15, 10],
        )[0]
        if action == "reroute":
            return self._perturb_routes(chrom, 1)
        if action == "multi_reroute":
            return self._perturb_routes(chrom, self.rng.randint(2, max(2, scale)))
        if action == "optical":
            return self._mutate_optical(chrom)
        child = chrom.copy()
        if child.lightpaths:
            idx = self.rng.randrange(len(child.lightpaths))
            arc = child.lightpaths[idx].ip_arc
            old = [gene for gene in self.instance.baseline.lightpaths if gene.ip_arc == arc]
            if old:
                child.lightpaths[idx] = self.rng.choice(old)
        return child

    def _population_diversity(self, population: Sequence[StrictChromosome]) -> float:
        if len(population) <= 1:
            return 0.0
        unique_ratio = len({self.instance.chromosome_key(chrom) for chrom in population}) / len(population)
        route_pairs = 0
        route_differences = 0
        reference = population[0].routing_genes
        for chrom in population[1:]:
            route_pairs += len(reference)
            route_differences += sum(a != b for a, b in zip(reference, chrom.routing_genes))
        route_ratio = route_differences / max(1, route_pairs)
        return 0.65 * unique_ratio + 0.35 * route_ratio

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
        return min(0.95, mutation), min(self.cfg.max_immigrant_fraction, immigrants)

    def _immigrant_count(self, stagnant: int, fraction: float) -> int:
        if stagnant < self.cfg.stagnation_window:
            return 0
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
            population.append(child)
            seen.add(self.instance.chromosome_key(child))

        while len(population) < self.cfg.population_size:
            p1, p2 = self._select(scored), self._select(scored)
            children = self._crossover(p1, p2) if self.rng.random() < self.cfg.crossover_rate else (p1.copy(), p2.copy())
            for child in children:
                if self.rng.random() < mutation:
                    child = self._mutate(child, scale=scale)
                child = self._repair(child)
                child = self._novelize(child, seen, scale)
                child = self._local_search(child)
                population.append(child)
                seen.add(self.instance.chromosome_key(child))
                if len(population) >= self.cfg.population_size:
                    break
        return population[:self.cfg.population_size]
