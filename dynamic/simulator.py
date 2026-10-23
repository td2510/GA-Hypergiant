"""Admission control on a frozen configuration.

Between two re-optimizations the network does not change: no lightpath is
opened and none is torn down.  Requests keep arriving and leaving, and one that
finds no candidate path with room is blocked and counted.  That is what opens
the gap between offered load and carried throughput.

One simulator serves all three methods -- GA, y0-frozen and
greedy-incremental -- because a method's only job is to produce a
``FrozenConfig`` plus the routes for the demands alive at the instant.  Sharing
it is what makes the three curves comparable.

All time integrals are in Gbps * time-units (one unit is 15 minutes); the
reporting layer converts to Gbps-hours.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from dynamic.instance import SlotDemands
from dynamic.peering import PeeringAllocator
from dynamic.requests import ARRIVAL, DEPARTURE, RequestRecord, RequestStream
from dynamic.topology import StaticTopology

EPSILON = 1e-9

BLOCK_CAPACITY = "capacity"
BLOCK_PEERING = "peering"
BLOCK_UNROUTABLE = "unroutable"
DROP_AT_REOPT = "drop_at_reopt"


@dataclass(frozen=True)
class FrozenConfig:
    """The configuration held fixed for one window."""

    slot_index: int
    t_start: float
    t_end: float
    lp_count: Dict[int, int]
    usable_per_lp: float

    def capacity(self, arc: int) -> float:
        return self.lp_count.get(arc, 0) * self.usable_per_lp

    @property
    def total_lightpaths(self) -> int:
        return sum(self.lp_count.values())


@dataclass
class BlockRecord:
    request_id: str
    traffic_type: str
    hypergiant_id: str
    bandwidth_gbps: float
    time: float
    reason: str
    paths_tried: int = 0
    tightest_arc: Optional[int] = None
    tightest_residual_gbps: float = 0.0


@dataclass
class AdmissionState:
    arc_load: Dict[int, float] = field(default_factory=dict)
    route_of: Dict[str, Tuple[int, ...]] = field(default_factory=dict)
    peering_of: Dict[str, str] = field(default_factory=dict)
    # request id -> bandwidth, for every request alive right now whether or not
    # it is carried.  Blocked traffic is still offered traffic.
    active: Dict[str, float] = field(default_factory=dict)
    allocator: Optional[PeeringAllocator] = None

    @property
    def offered_gbps(self) -> float:
        return sum(self.active.values())

    @property
    def carried_gbps(self) -> float:
        return sum(self.active[key] for key in self.route_of if key in self.active)


@dataclass
class WindowTally:
    slot_index: int
    t_start: float
    t_end: float
    offered_gbps_timeunits: float = 0.0
    carried_gbps_timeunits: float = 0.0
    arrivals: int = 0
    departures: int = 0
    admitted: int = 0
    blocked: int = 0
    dropped_at_reopt: int = 0
    carried_at_start: float = 0.0
    carried_at_end: float = 0.0
    offered_at_start: float = 0.0
    blocks: List[BlockRecord] = field(default_factory=list)

    @property
    def blocked_gbps_timeunits(self) -> float:
        return self.offered_gbps_timeunits - self.carried_gbps_timeunits

    @property
    def blocking_rate_volume(self) -> float:
        if self.offered_gbps_timeunits <= EPSILON:
            return 0.0
        return self.blocked_gbps_timeunits / self.offered_gbps_timeunits

    @property
    def blocking_rate_requests(self) -> float:
        total = self.admitted + self.blocked
        return self.blocked / total if total else 0.0

    def blocks_by_reason(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for record in self.blocks:
            counts[record.reason] = counts.get(record.reason, 0) + 1
        return counts


class AdmissionSimulator:
    def __init__(
        self,
        topology: StaticTopology,
        *,
        usable_per_lp: float,
        epsilon: float = EPSILON,
    ):
        self.topology = topology
        self.usable_per_lp = usable_per_lp
        self.epsilon = epsilon

    # ── installing the optimized configuration ──────────────────────────────

    def seed_window(
        self,
        config: FrozenConfig,
        demands: SlotDemands,
        routing_genes: Sequence[int],
    ) -> Tuple[AdmissionState, List[BlockRecord]]:
        """Install the slot's chosen routes at the re-optimization instant.

        A demand whose route does not fit is left uncarried and recorded
        rather than being allowed to overload an arc: only an infeasible
        solver result can cause it, and silently exceeding capacity would
        corrupt every number downstream.
        """
        state = AdmissionState(allocator=demands.allocator)
        dropped: List[BlockRecord] = []
        for record in demands.offered_records:
            state.active[record.request_id] = record.bandwidth_gbps

        for index, record in enumerate(demands.records):
            position = demands.index_of[record.request_id]
            route = routing_genes[position]
            path = demands.paths[position][route]
            arcs = tuple(self.topology.arcs_for_path(path))
            if self._fits(config, state, arcs, record.bandwidth_gbps):
                self._charge(state, arcs, record.bandwidth_gbps)
                state.route_of[record.request_id] = arcs
                if record.request_id in demands.peering_of:
                    state.peering_of[record.request_id] = demands.peering_of[
                        record.request_id
                    ]
            else:
                dropped.append(
                    self._block_record(
                        record, config.t_start, DROP_AT_REOPT, 1, config, state, arcs
                    )
                )

        for request_id in demands.dropped:
            match = next(
                (r for r in demands.offered_records if r.request_id == request_id), None
            )
            if match is not None:
                dropped.append(
                    BlockRecord(
                        request_id=match.request_id,
                        traffic_type=match.traffic_type,
                        hypergiant_id=match.hypergiant_id,
                        bandwidth_gbps=match.bandwidth_gbps,
                        time=config.t_start,
                        reason=(
                            BLOCK_PEERING
                            if request_id in demands.unassignable
                            else BLOCK_UNROUTABLE
                        ),
                    )
                )
        return state, dropped

    # ── replaying the window ────────────────────────────────────────────────

    def run_window(
        self, config: FrozenConfig, state: AdmissionState, stream: RequestStream
    ) -> WindowTally:
        tally = WindowTally(
            slot_index=config.slot_index,
            t_start=config.t_start,
            t_end=config.t_end,
            carried_at_start=state.carried_gbps,
            offered_at_start=state.offered_gbps,
        )
        now = config.t_start
        offered = state.offered_gbps
        carried = state.carried_gbps

        for event in stream.events_in(config.t_start, config.t_end):
            span = event.time - now
            if span > 0:
                tally.offered_gbps_timeunits += offered * span
                tally.carried_gbps_timeunits += carried * span
                now = event.time
            if event.kind == DEPARTURE:
                tally.departures += 1
                self._depart(state, event.record)
            else:
                tally.arrivals += 1
                blocked = self._arrive(config, state, event.record, event.time)
                if blocked is None:
                    tally.admitted += 1
                else:
                    tally.blocked += 1
                    tally.blocks.append(blocked)
            offered = state.offered_gbps
            carried = state.carried_gbps

        span = config.t_end - now
        if span > 0:
            tally.offered_gbps_timeunits += offered * span
            tally.carried_gbps_timeunits += carried * span
        tally.carried_at_end = carried
        return tally

    # ── event handling ──────────────────────────────────────────────────────

    def _depart(self, state: AdmissionState, record: RequestRecord) -> None:
        state.active.pop(record.request_id, None)
        arcs = state.route_of.pop(record.request_id, None)
        if arcs is None:
            # It was blocked, so it never held anything; its departure is a
            # no-op rather than a release of capacity it never had.
            return
        for arc in arcs:
            state.arc_load[arc] = max(
                0.0, state.arc_load.get(arc, 0.0) - record.bandwidth_gbps
            )
        cdn = state.peering_of.pop(record.request_id, None)
        if cdn is not None and state.allocator is not None:
            state.allocator.release(cdn, record.bandwidth_gbps)

    def _arrive(
        self,
        config: FrozenConfig,
        state: AdmissionState,
        record: RequestRecord,
        now: float,
    ) -> Optional[BlockRecord]:
        state.active[record.request_id] = record.bandwidth_gbps

        source = record.src_ip
        cdn: Optional[str] = None
        if record.is_hypergiant:
            if state.allocator is None:
                return self._block_record(record, now, BLOCK_PEERING, 0, config, state, ())
            chosen = state.allocator.assign(
                record.hypergiant_id, record.dst_ip, record.bandwidth_gbps
            )
            if chosen is None:
                return self._block_record(record, now, BLOCK_PEERING, 0, config, state, ())
            source, cdn = chosen.peering_ip, chosen.cdn_node_id

        candidates = self.topology.candidate_ip_paths.get(
            (record.scope, source, record.dst_ip)
        )
        if not candidates:
            if cdn is not None and state.allocator is not None:
                state.allocator.release(cdn, record.bandwidth_gbps)
            return self._block_record(record, now, BLOCK_UNROUTABLE, 0, config, state, ())

        tried = 0
        last_arcs: Tuple[int, ...] = ()
        for path in candidates:
            tried += 1
            arcs = tuple(self.topology.arcs_for_path(path))
            last_arcs = arcs
            if self._fits(config, state, arcs, record.bandwidth_gbps):
                self._charge(state, arcs, record.bandwidth_gbps)
                state.route_of[record.request_id] = arcs
                if cdn is not None:
                    state.peering_of[record.request_id] = cdn
                return None

        # Roll the tentative ingress back, so a blocked request leaves no
        # residue behind in the peering allocation.
        if cdn is not None and state.allocator is not None:
            state.allocator.release(cdn, record.bandwidth_gbps)
        return self._block_record(
            record, now, BLOCK_CAPACITY, tried, config, state, last_arcs
        )

    # ── helpers ─────────────────────────────────────────────────────────────

    def _fits(
        self,
        config: FrozenConfig,
        state: AdmissionState,
        arcs: Sequence[int],
        gbps: float,
    ) -> bool:
        return all(
            state.arc_load.get(arc, 0.0) + gbps <= config.capacity(arc) + self.epsilon
            for arc in arcs
        )

    @staticmethod
    def _charge(state: AdmissionState, arcs: Sequence[int], gbps: float) -> None:
        for arc in arcs:
            state.arc_load[arc] = state.arc_load.get(arc, 0.0) + gbps

    def _block_record(
        self,
        record: RequestRecord,
        now: float,
        reason: str,
        tried: int,
        config: FrozenConfig,
        state: AdmissionState,
        arcs: Sequence[int],
    ) -> BlockRecord:
        tightest: Optional[int] = None
        residual = 0.0
        if arcs:
            tightest = min(
                arcs,
                key=lambda arc: config.capacity(arc) - state.arc_load.get(arc, 0.0),
            )
            residual = config.capacity(tightest) - state.arc_load.get(tightest, 0.0)
        return BlockRecord(
            request_id=record.request_id,
            traffic_type=record.traffic_type,
            hypergiant_id=record.hypergiant_id,
            bandwidth_gbps=record.bandwidth_gbps,
            time=now,
            reason=reason,
            paths_tried=tried,
            tightest_arc=tightest,
            tightest_residual_gbps=residual,
        )


def config_from_counts(
    slot_index: int,
    bounds: Tuple[float, float],
    lp_count: Dict[int, int],
    usable_per_lp: float,
) -> FrozenConfig:
    start, end = bounds
    return FrozenConfig(
        slot_index=slot_index,
        t_start=start,
        t_end=end,
        lp_count=dict(lp_count),
        usable_per_lp=usable_per_lp,
    )
