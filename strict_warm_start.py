"""Carry a solution from one slot to the next.

Around 80% of demands survive a re-optimization instant, so the previous
slot's answer is a strong starting point -- but it is indexed by the previous
slot's demand ordering, and roughly a fifth of the demands have changed.  These
helpers re-index it by demand id and fill in the newcomers.

This is the GA's structural advantage over a single-solution search in a
rolling setting: a population carries information forward, where simulated
annealing can carry only one point and a MILP must start again.
"""

from __future__ import annotations

from hashlib import sha256
import json
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from strict_eon import LightpathGene, StrictChromosome, StrictInstance

DEFAULT_ROUTE_POLICIES = ("shortest", "first", "baseline")


def _unordered_hops(path: Sequence[int]) -> set:
    return {frozenset((u, v)) for u, v in zip(path, path[1:])}


def project_previous_routes(
    instance: StrictInstance, chromosome: StrictChromosome
) -> Dict[str, Tuple[int, ...]]:
    """Demand id -> the node path it actually used.

    Keyed by id, not index, because the next slot reorders and resizes the
    demand list.  Duplicate ids would make the mapping ambiguous, so they are
    rejected rather than silently collapsed.
    """
    routes: Dict[str, Tuple[int, ...]] = {}
    for index, demand in enumerate(instance.demands):
        if demand.id in routes:
            raise ValueError(f"Duplicate demand id {demand.id!r}")
        if index >= len(chromosome.routing_genes):
            continue
        choice = chromosome.routing_genes[index]
        candidates = instance.demand_paths[index]
        if not 0 <= choice < len(candidates):
            continue
        routes[demand.id] = tuple(candidates[choice])
    return routes


def closest_candidate(
    old_path: Sequence[int], candidates: Sequence[Sequence[int]]
) -> int:
    """Index of the candidate most like ``old_path``.

    Used when a surviving demand's previous path is no longer offered, which
    happens if the candidate set was regenerated.  Overlap of hops first, then
    a similar hop count, then the lowest index for determinism.
    """
    old_hops = _unordered_hops(old_path)
    best_index = 0
    best_key: Optional[Tuple[float, int, int]] = None
    for index, candidate in enumerate(candidates):
        hops = _unordered_hops(candidate)
        union = old_hops | hops
        similarity = len(old_hops & hops) / len(union) if union else 1.0
        key = (-similarity, abs(len(candidate) - len(old_path)), index)
        if best_key is None or key < best_key:
            best_index, best_key = index, key
    return best_index


def _default_route(
    target: StrictInstance, index: int, policy: str
) -> int:
    candidates = target.demand_paths[index]
    if policy == "first":
        return 0
    if policy == "baseline":
        if index < len(target.baseline.routing_genes):
            choice = target.baseline.routing_genes[index]
            if 0 <= choice < len(candidates):
                return choice
        return 0
    if policy != "shortest":
        raise ValueError(
            f"Unknown default route policy {policy!r}; expected one of "
            f"{DEFAULT_ROUTE_POLICIES}"
        )
    return min(
        range(len(candidates)), key=lambda c: (len(candidates[c]) - 1, c)
    )


def project_chromosome(
    previous: StrictInstance,
    chromosome: StrictChromosome,
    target: StrictInstance,
    *,
    default_route: str = "shortest",
    lightpaths: Optional[Sequence[LightpathGene]] = None,
    previous_routes: Optional[Dict[str, Tuple[int, ...]]] = None,
) -> StrictChromosome:
    """Re-index ``chromosome`` onto ``target``'s demand ordering.

    Returned unrepaired: repair depends on the engine's capacity margin, so it
    is the engine's job.
    """
    if previous.ip_arcs != target.ip_arcs:
        # Lightpath genes are arc indices.  Projecting across a different arc
        # ordering would silently relabel every lightpath.
        raise ValueError(
            "Cannot project between instances with different IP arc sets"
        )
    routes = (
        previous_routes
        if previous_routes is not None
        else project_previous_routes(previous, chromosome)
    )
    genes: List[int] = []
    for index, demand in enumerate(target.demands):
        candidates = target.demand_paths[index]
        old = routes.get(demand.id)
        if old is None:
            genes.append(_default_route(target, index, default_route))
            continue
        as_list = list(old)
        try:
            genes.append(candidates.index(as_list))
        except ValueError:
            genes.append(closest_candidate(old, candidates))
    carried = list(lightpaths) if lightpaths is not None else list(chromosome.lightpaths)
    return StrictChromosome(genes, carried)


def build_warm_start(
    previous: StrictInstance,
    previous_best: StrictChromosome,
    target: StrictInstance,
    *,
    population: Sequence[StrictChromosome] = (),
    top_k: int = 0,
    default_route: str = "shortest",
    lightpaths: Optional[Sequence[LightpathGene]] = None,
) -> Tuple[StrictChromosome, ...]:
    """The previous incumbent first, then up to ``top_k`` of its population."""
    routes = project_previous_routes(previous, previous_best)
    seeds: List[StrictChromosome] = [
        project_chromosome(
            previous,
            previous_best,
            target,
            default_route=default_route,
            lightpaths=lightpaths,
            previous_routes=routes,
        )
    ]
    seen = {target.chromosome_key(seeds[0])}
    for chromosome in list(population)[:top_k]:
        candidate = project_chromosome(
            previous,
            chromosome,
            target,
            default_route=default_route,
            lightpaths=lightpaths,
        )
        key = target.chromosome_key(candidate)
        if key in seen:
            continue
        seeds.append(candidate)
        seen.add(key)
    return tuple(seeds)


def warm_start_digest(
    seeds: Iterable[StrictChromosome], instance: StrictInstance
) -> str:
    """Fingerprint component, so a resume cannot reuse a run seeded differently."""
    payload = sorted(
        json.dumps(instance.chromosome_key(seed), sort_keys=True, default=list)
        for seed in seeds
    )
    return sha256("\n".join(payload).encode("utf-8")).hexdigest()
