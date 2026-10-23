"""Greedy ingress-peering assignment -- the user-CDN layer.

A hypergiant request names a hypergiant and a user router; which of that
hypergiant's peering routers carries it is a decision, and this module makes it
greedily, outside the GA.  Only once it is made does a request become a demand
with a concrete source that the GA can route.

This is a fork of the generator's Algorithm 1 rather than a call into it.  The
generator has two copies and neither is usable here: ``generate_h_demands``
invents its own demands and takes no arguments, while ``_greedy_feasible``
returns a bare bool, **throws the assignment away**, and rebuilds its Dijkstra
cache on every call.  The acceptance rule below is verbatim from both; the
ordering follows ``generate_h_demands``, whose tie-breaking is deterministic.

Unlike either copy this one can also *release*, which a dynamic simulation
needs when a connection ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import heapq
import math
from typing import Dict, Iterable, List, Optional, Protocol, Sequence, Tuple

from dynamic.topology import PeeringRecord, StaticTopology

LIGHTPATH_CAPACITY_GBPS = 100.0
MAX_IP_LINK_UTILIZATION = 0.5
USABLE_PER_LIGHTPATH_GBPS = LIGHTPATH_CAPACITY_GBPS * MAX_IP_LINK_UTILIZATION  # 50.0

# (kilometres, hops) -- the generator's lexicographic optical distance.
Distance = Tuple[float, int]
UNREACHABLE: Distance = (float("inf"), 1 << 30)


class HasDemand(Protocol):
    """What the allocator needs from a request."""

    request_id: str
    hypergiant_id: str
    dst_ip: int
    bandwidth_gbps: float


class OpticalDistanceCache:
    """Lexicographic (km, hops) shortest distances, computed once per study.

    The generator rebuilds this inside every feasibility call; over twelve
    slots and a parameter sweep that dominates the runtime for no reason.
    """

    def __init__(self, topology: StaticTopology):
        self._topology = topology
        self._adjacency: Dict[int, List[Tuple[int, float]]] = {
            node: [] for node in topology.optical_nodes
        }
        for u, v, length in topology.optical_edges:
            self._adjacency[u].append((v, float(length)))
            self._adjacency[v].append((u, float(length)))
        self._from_optical: Dict[int, Dict[int, Distance]] = {}

    def _distances_from(self, source: int) -> Dict[int, Distance]:
        cached = self._from_optical.get(source)
        if cached is not None:
            return cached
        best: Dict[int, Distance] = {source: (0.0, 0)}
        queue: List[Tuple[float, int, int]] = [(0.0, 0, source)]
        while queue:
            km, hops, node = heapq.heappop(queue)
            if (km, hops) > best.get(node, UNREACHABLE):
                continue
            for neighbour, length in self._adjacency[node]:
                candidate = (km + length, hops + 1)
                if candidate < best.get(neighbour, UNREACHABLE):
                    best[neighbour] = candidate
                    heapq.heappush(queue, (candidate[0], candidate[1], neighbour))
        self._from_optical[source] = best
        return best

    def between(self, ip_a: int, ip_b: int) -> Distance:
        source = self._topology.ip_to_optical[ip_a]
        target = self._topology.ip_to_optical[ip_b]
        return self._distances_from(source).get(target, UNREACHABLE)


def accepts(
    allocated_gbps: float,
    new_gbps: float,
    peering: PeeringRecord,
    *,
    usable_per_lightpath: float = USABLE_PER_LIGHTPATH_GBPS,
) -> bool:
    """The generator's acceptance test, verbatim.

    Both conditions matter: the peering must have the headroom, and the
    router must have enough transceivers to open the lightpaths that much
    traffic would need (one at each end, hence the halving).
    """
    total = allocated_gbps + new_gbps
    if total > peering.capacity_gbps + 1e-9:
        return False
    needed = math.ceil(total / usable_per_lightpath - 1e-9)
    return needed <= peering.transceivers // 2


def peering_order(
    topology: StaticTopology,
    hypergiant_id: str,
    dst_ip: int,
    cache: OpticalDistanceCache,
) -> List[PeeringRecord]:
    """Nearest first; ties broken on the CDN id so the result is reproducible.

    ``_greedy_feasible`` sorts on distance alone, which makes it depend on CSV
    row order whenever two peerings tie.
    """
    records = topology.peerings_by_hg.get(hypergiant_id, [])
    return sorted(
        records,
        key=lambda record: (cache.between(dst_ip, record.peering_ip), record.cdn_node_id),
    )


@dataclass
class PeeringAllocator:
    """Live per-peering load, carried across the whole observation.

    Incremental ``assign``/``release`` is what lets the simulator admit and
    drop connections inside a frozen window without disturbing the ingress
    already chosen for a connection that is still running -- moving one would
    itself be a service disruption.
    """

    topology: StaticTopology
    cache: OpticalDistanceCache
    usable_per_lightpath: float = USABLE_PER_LIGHTPATH_GBPS
    allocated: Dict[str, float] = field(default_factory=dict)

    def load_of(self, cdn_node_id: str) -> float:
        return self.allocated.get(cdn_node_id, 0.0)

    def assign(
        self, hypergiant_id: str, dst_ip: int, gbps: float
    ) -> Optional[PeeringRecord]:
        for record in peering_order(self.topology, hypergiant_id, dst_ip, self.cache):
            if accepts(
                self.load_of(record.cdn_node_id),
                gbps,
                record,
                usable_per_lightpath=self.usable_per_lightpath,
            ):
                self.allocated[record.cdn_node_id] = self.load_of(record.cdn_node_id) + gbps
                return record
        return None

    def release(self, cdn_node_id: str, gbps: float) -> None:
        remaining = self.load_of(cdn_node_id) - gbps
        # Clamp rather than trust arithmetic: repeated add/subtract of floats
        # would otherwise drift a peering permanently negative or positive.
        self.allocated[cdn_node_id] = remaining if remaining > 1e-9 else 0.0

    def utilization(self) -> Dict[str, float]:
        by_hypergiant: Dict[str, Tuple[float, float]] = {}
        for record in self.topology.peerings:
            used, capacity = by_hypergiant.get(record.hypergiant_id, (0.0, 0.0))
            by_hypergiant[record.hypergiant_id] = (
                used + self.load_of(record.cdn_node_id),
                capacity + record.capacity_gbps,
            )
        return {
            hypergiant: (used / capacity if capacity > 0 else 0.0)
            for hypergiant, (used, capacity) in by_hypergiant.items()
        }

    def snapshot(self) -> Dict[str, float]:
        return dict(self.allocated)

    def restore(self, state: Dict[str, float]) -> None:
        self.allocated = dict(state)


def assign_batch(
    topology: StaticTopology,
    cache: OpticalDistanceCache,
    requests: Iterable[HasDemand],
    *,
    usable_per_lightpath: float = USABLE_PER_LIGHTPATH_GBPS,
) -> Tuple[Dict[str, PeeringRecord], List[str], PeeringAllocator]:
    """Algorithm 1 over a whole active set, starting from empty.

    Returns ``(request_id -> peering, unassignable ids, allocator)``.  Largest
    demands go first, per hypergiant, so the ones with the least placement
    freedom are served while the near peerings still have room.
    """
    allocator = PeeringAllocator(
        topology=topology, cache=cache, usable_per_lightpath=usable_per_lightpath
    )
    by_hypergiant: Dict[str, List[HasDemand]] = {}
    for request in requests:
        by_hypergiant.setdefault(request.hypergiant_id, []).append(request)

    assignment: Dict[str, PeeringRecord] = {}
    unassignable: List[str] = []
    for hypergiant_id in sorted(by_hypergiant):
        ordered = sorted(
            by_hypergiant[hypergiant_id],
            key=lambda item: (-item.bandwidth_gbps, item.request_id),
        )
        for request in ordered:
            record = allocator.assign(
                hypergiant_id, request.dst_ip, request.bandwidth_gbps
            )
            if record is None:
                unassignable.append(request.request_id)
            else:
                assignment[request.request_id] = record
    return assignment, unassignable, allocator


def is_feasible(
    topology: StaticTopology,
    cache: OpticalDistanceCache,
    requests: Sequence[HasDemand],
    *,
    usable_per_lightpath: float = USABLE_PER_LIGHTPATH_GBPS,
) -> Tuple[bool, str]:
    """``(feasible, first failing request id)`` -- the generator's verdict."""
    _, unassignable, _ = assign_batch(
        topology, cache, requests, usable_per_lightpath=usable_per_lightpath
    )
    return (not unassignable), (unassignable[0] if unassignable else "")
