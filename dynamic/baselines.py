"""The two unoptimized references the GA is measured against.

``y0_frozen`` never re-optimizes: it keeps the generator's initial state for
all 24 hours and only runs admission control.  That is the literal
"unoptimized state".

``greedy_incremental`` re-routes at each instant with the generator's own
section 4.3 heuristic and opens lightpaths as needed, but never releases one.
That is the realistic operating practice, and a harder reference to beat.

Both are re-implemented over our arc model rather than calling the
generator's ``route_demands``.  That function has no release path, re-parses
the whole candidate-path CSV on every call, and -- decisively -- keeps its own
undirected accounting, so its lightpath counts would not be comparable with
the GA's.  Three curves on one axis require one accounting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from strict_eon import LOCAL_SLOT, LightpathGene

from dynamic.instance import SlotDemands
from dynamic.topology import StaticTopology

FIBER_SLOTS = 100


@dataclass
class SlotPlan:
    """What a method decides for one slot, in the simulator's terms."""

    lp_count: Dict[int, int]
    routing_genes: List[int]
    opened: int = 0
    released: int = 0
    blocked_at_plan: List[str] = field(default_factory=list)
    block_reasons: Dict[str, str] = field(default_factory=dict)

    @property
    def total_lightpaths(self) -> int:
        return sum(self.lp_count.values())


def first_fit_slots(
    topology: StaticTopology, lp_count: Dict[int, int]
) -> List[LightpathGene]:
    """Materialise spectrum for a lightpath count, for reporting and z0."""
    occupancy: Dict[Tuple[int, int], set] = {}
    genes: List[LightpathGene] = []
    for arc in sorted(lp_count):
        for _ in range(lp_count[arc]):
            if topology.is_local(arc):
                genes.append(LightpathGene(arc, 0, LOCAL_SLOT))
                continue
            edges = topology.optical_edges_of(arc, 0)
            slot = next(
                (
                    candidate
                    for candidate in range(FIBER_SLOTS)
                    if all(candidate not in occupancy.get(edge, ()) for edge in edges)
                ),
                None,
            )
            if slot is None:
                raise ValueError(f"No free slot for a lightpath on arc {arc}")
            for edge in edges:
                occupancy.setdefault(edge, set()).add(slot)
            genes.append(LightpathGene(arc, 0, slot))
    return genes


def routing_genes_for_fixed_capacity(
    topology: StaticTopology,
    demands: SlotDemands,
    lp_count: Dict[int, int],
    usable_per_lp: float,
) -> SlotPlan:
    """Fit demands onto a configuration that cannot grow.

    Used by ``y0_frozen``: the same first-fit-over-ranked-candidates rule the
    simulator applies to arrivals, so the baseline differs from the GA in
    exactly one respect -- its lightpath count never changes.
    """
    load: Dict[int, float] = {}
    genes: List[int] = []
    blocked: List[str] = []
    reasons: Dict[str, str] = {}
    order = sorted(
        range(len(demands.specs)),
        key=lambda index: (-demands.specs[index].bandwidth, demands.specs[index].id),
    )
    chosen: Dict[int, int] = {}
    for index in order:
        spec = demands.specs[index]
        placed = False
        for rank, path in enumerate(demands.paths[index]):
            arcs = topology.arcs_for_path(path)
            if all(
                load.get(arc, 0.0) + spec.bandwidth
                <= lp_count.get(arc, 0) * usable_per_lp + 1e-9
                for arc in arcs
            ):
                for arc in arcs:
                    load[arc] = load.get(arc, 0.0) + spec.bandwidth
                chosen[index] = rank
                placed = True
                break
        if not placed:
            chosen[index] = 0
            blocked.append(spec.id)
            reasons[spec.id] = "capacity"
    genes = [chosen[index] for index in range(len(demands.specs))]
    return SlotPlan(
        lp_count=dict(lp_count),
        routing_genes=genes,
        blocked_at_plan=blocked,
        block_reasons=reasons,
    )


def greedy_incremental_plan(
    topology: StaticTopology,
    demands: SlotDemands,
    previous: Optional[SlotPlan],
    usable_per_lp: float,
    *,
    fiber_slots: int = FIBER_SLOTS,
) -> SlotPlan:
    """The generator's section 4.3 rule: open what is needed, release nothing.

    Over the observation this count is monotone non-decreasing, so the
    baseline eventually presses against the transceiver ceiling -- which is a
    legitimate and interesting outcome, and the reason block reasons
    distinguish transceiver and wavelength exhaustion from plain capacity.
    """
    lp_count: Dict[int, int] = dict(previous.lp_count) if previous else {}
    load: Dict[int, float] = {}
    transceivers: Dict[int, int] = {}
    for arc, count in lp_count.items():
        u, v = topology.ip_arcs[arc]
        transceivers[u] = transceivers.get(u, 0) + count
        transceivers[v] = transceivers.get(v, 0) + count
    fibers: Dict[Tuple[int, int], int] = {}
    for arc, count in lp_count.items():
        for edge in topology.optical_edges_of(arc, 0):
            fibers[edge] = fibers.get(edge, 0) + count

    chosen: Dict[int, int] = {}
    blocked: List[str] = []
    reasons: Dict[str, str] = {}
    opened = 0
    order = sorted(
        range(len(demands.specs)),
        key=lambda index: (-demands.specs[index].bandwidth, demands.specs[index].id),
    )

    for index in order:
        spec = demands.specs[index]
        placed = False
        reason = "capacity"
        for rank, path in enumerate(demands.paths[index]):
            arcs = topology.arcs_for_path(path)
            extra = {}
            for arc in arcs:
                needed = max(
                    1,
                    -(-(load.get(arc, 0.0) + spec.bandwidth) // usable_per_lp)
                    if usable_per_lp > 0
                    else 1,
                )
                extra[arc] = max(0, int(needed) - lp_count.get(arc, 0))
            verdict = _affordable(topology, extra, transceivers, fibers, fiber_slots)
            if verdict is not None:
                reason = verdict
                continue
            for arc in arcs:
                add = extra[arc]
                if add:
                    lp_count[arc] = lp_count.get(arc, 0) + add
                    opened += add
                    u, v = topology.ip_arcs[arc]
                    transceivers[u] = transceivers.get(u, 0) + add
                    transceivers[v] = transceivers.get(v, 0) + add
                    for edge in topology.optical_edges_of(arc, 0):
                        fibers[edge] = fibers.get(edge, 0) + add
                load[arc] = load.get(arc, 0.0) + spec.bandwidth
            chosen[index] = rank
            placed = True
            break
        if not placed:
            chosen[index] = 0
            blocked.append(spec.id)
            reasons[spec.id] = reason

    genes = [chosen[index] for index in range(len(demands.specs))]
    return SlotPlan(
        lp_count=lp_count,
        routing_genes=genes,
        opened=opened,
        released=0,
        blocked_at_plan=blocked,
        block_reasons=reasons,
    )


def _affordable(
    topology: StaticTopology,
    extra: Dict[int, int],
    transceivers: Dict[int, int],
    fibers: Dict[Tuple[int, int], int],
    fiber_slots: int,
) -> Optional[str]:
    """``None`` when the plan fits, otherwise the reason it does not."""
    node_delta: Dict[int, int] = {}
    fiber_delta: Dict[Tuple[int, int], int] = {}
    for arc, add in extra.items():
        if not add:
            continue
        u, v = topology.ip_arcs[arc]
        node_delta[u] = node_delta.get(u, 0) + add
        node_delta[v] = node_delta.get(v, 0) + add
        for edge in topology.optical_edges_of(arc, 0):
            fiber_delta[edge] = fiber_delta.get(edge, 0) + add
    for node, add in node_delta.items():
        limit = topology.transceivers.get(node)
        if limit is not None and transceivers.get(node, 0) + add > limit:
            return "transceiver"
    for edge, add in fiber_delta.items():
        if fibers.get(edge, 0) + add > fiber_slots:
            return "wavelength"
    return None
