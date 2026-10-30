"""Row builders and CSV schemas for a rolling study.

Time integrals are in Gbps * time-units, one unit being 15 minutes; the
``*_gbps_hours`` columns convert for reading.  Conservation is stated on those
integrals rather than on request counts, because a blocked request is still
offered traffic for as long as it is alive.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import csv
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from strict_rolling import SlotOutcome

from dynamic.simulator import BlockRecord, FrozenConfig, WindowTally
from dynamic.timeline import Timeline
from dynamic.topology import StaticTopology

HOURS_PER_UNIT = 0.25

SLOT_FIELDS = [
    "run_id", "method", "rho_ratio", "safety_margin", "seed",
    "slot_index", "snapshot_id", "reported", "status",
    "t_start", "t_end", "hour_start", "hour_end",
    "num_active", "num_h", "num_bg", "num_surviving", "num_new", "num_departed", "churn",
    "offered_gbps_timeunits", "carried_gbps_timeunits", "blocked_gbps_timeunits",
    "offered_gbps_hours", "carried_gbps_hours", "blocked_gbps_hours",
    "blocking_rate_volume", "blocking_rate_requests",
    "arrivals", "departures", "admitted", "blocked",
    "blocked_capacity", "blocked_peering", "blocked_transceiver",
    "blocked_wavelength", "blocked_unroutable", "dropped_at_reopt",
    "lightpaths", "local_lightpaths", "lightpath_timeunits", "lightpath_hours",
    "rho", "added_lightpaths", "removed_lightpaths", "reconfiguration_distance",
    "rho_binding", "reroute_count", "feasible", "violation_score",
    "transceiver_violations", "transceiver_excess",
    "max_transceiver_used", "max_transceiver_utilization",
    "max_wavelength_used", "max_wavelength_utilization",
    "lightpath_lower_bound", "lower_bound_source", "gap_to_lower_bound",
    "ga_evaluations", "ga_generations", "ga_runtime_s", "stop_reason",
    "instance_hash", "initial_state_hash", "notes",
]

BLOCK_FIELDS = [
    "run_id", "method", "rho_ratio", "safety_margin", "seed", "slot_index",
    "request_id", "traffic_type", "hypergiant_id", "bandwidth_gbps",
    "time", "hour", "reason", "paths_tried",
    "tightest_arc", "tightest_ip_link_id", "tightest_residual_gbps",
]

TIMELINE_FIELDS = [
    "run_id", "method", "rho_ratio", "safety_margin", "seed",
    "slot_index", "t", "hour", "boundary",
    "offered_gbps", "carried_gbps", "lightpaths",
]

RUN_FIELDS = [
    "run_id", "method", "rho_ratio", "safety_margin", "seed",
    "slots_total", "slots_reported", "slots_held", "slots_infeasible",
    "offered_gbps_hours", "carried_gbps_hours", "blocked_gbps_hours",
    "blocking_rate_volume", "blocking_rate_requests",
    "lightpath_hours", "mean_lightpaths", "min_lightpaths", "max_lightpaths",
    "final_lightpaths", "bootstrap_lightpaths",
    "total_added", "total_removed", "total_reconfiguration", "total_reroute",
    "total_dropped_at_reopt", "transceiver_violations",
    "ga_total_evaluations", "optimization_runtime_s", "wall_clock_s",
    "dataset_hash", "id_map_digest", "chain_fingerprint", "status", "error",
]


# Wall-clock columns vary between identical runs, so they are excluded when
# comparing two runs for reproducibility.
RUNTIME_FIELDS = ("ga_runtime_s", "optimization_runtime_s", "wall_clock_s")


def strip_runtime(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {key: value for key, value in row.items() if key not in RUNTIME_FIELDS}
        for row in rows
    ]


def _fmt(value: Any) -> Any:
    if isinstance(value, float):
        return f"{value:.6f}"
    if isinstance(value, bool):
        return str(value)
    return value


def write_csv(path: str | Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    """Atomic: a long sweep must never leave a half-written results file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    os.replace(temporary, target)


def read_csv(path: str | Path) -> List[Dict[str, str]]:
    target = Path(path)
    if not target.is_file():
        return []
    with open(target, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@dataclass
class SlotMetrics:
    """One slot of one run, before it becomes a CSV row."""

    outcome: Optional[SlotOutcome]
    tally: WindowTally
    config: FrozenConfig
    dropped: List[BlockRecord] = field(default_factory=list)
    num_h: int = 0
    num_bg: int = 0
    status: str = "solved"
    transceiver_usage: Dict[int, int] = field(default_factory=dict)
    wavelength_usage: Dict[Any, int] = field(default_factory=dict)


def resource_usage(
    topology: StaticTopology, lp_count: Dict[int, int]
) -> tuple[Dict[int, int], Dict[Any, int]]:
    """Transceivers per router and wavelengths per fibre for a configuration.

    Computed here, independently of the validator, so the number appears in
    the report whether or not the solver enforced it.
    """
    transceivers: Dict[int, int] = {}
    wavelengths: Dict[Any, int] = {}
    for arc, count in lp_count.items():
        if not count:
            continue
        u, v = topology.ip_arcs[arc]
        transceivers[u] = transceivers.get(u, 0) + count
        transceivers[v] = transceivers.get(v, 0) + count
        for edge in topology.optical_edges_of(arc, 0):
            wavelengths[edge] = wavelengths.get(edge, 0) + count
    return transceivers, wavelengths


def slot_row(
    metrics: SlotMetrics,
    *,
    run_id: str,
    method: str,
    rho_ratio: float,
    safety_margin: float,
    seed: int,
    timeline: Timeline,
    topology: StaticTopology,
    fiber_slots: int = 100,
) -> Dict[str, Any]:
    tally = metrics.tally
    outcome = metrics.outcome
    report = outcome.report if outcome is not None else None
    churn = outcome.churn if outcome is not None else None
    slot = tally.slot_index
    reasons = tally.blocks_by_reason()
    for record in metrics.dropped:
        reasons[record.reason] = reasons.get(record.reason, 0) + 1

    transceivers = metrics.transceiver_usage or {}
    wavelengths = metrics.wavelength_usage or {}
    tx_limit = max(topology.transceivers.values()) if topology.transceivers else 0
    lightpaths = metrics.config.total_lightpaths
    span = tally.t_end - tally.t_start

    return {
        "run_id": run_id,
        "method": method,
        "rho_ratio": rho_ratio,
        "safety_margin": safety_margin,
        "seed": seed,
        "slot_index": slot,
        "snapshot_id": timeline.snapshot_id(slot),
        # Filtering on a column, not on a magic index, keeps the bootstrap
        # out of every aggregate by construction.
        "reported": not (outcome.bootstrap if outcome is not None else slot == 0),
        "status": metrics.status,
        "t_start": tally.t_start,
        "t_end": tally.t_end,
        "hour_start": timeline.to_hours(tally.t_start),
        "hour_end": timeline.to_hours(tally.t_end),
        "num_active": metrics.num_h + metrics.num_bg,
        "num_h": metrics.num_h,
        "num_bg": metrics.num_bg,
        "num_surviving": churn.surviving if churn else "",
        "num_new": churn.arrived if churn else "",
        "num_departed": churn.departed if churn else "",
        "churn": churn.l1_ratio if churn else "",
        "offered_gbps_timeunits": tally.offered_gbps_timeunits,
        "carried_gbps_timeunits": tally.carried_gbps_timeunits,
        "blocked_gbps_timeunits": tally.blocked_gbps_timeunits,
        "offered_gbps_hours": tally.offered_gbps_timeunits * HOURS_PER_UNIT,
        "carried_gbps_hours": tally.carried_gbps_timeunits * HOURS_PER_UNIT,
        "blocked_gbps_hours": tally.blocked_gbps_timeunits * HOURS_PER_UNIT,
        "blocking_rate_volume": tally.blocking_rate_volume,
        "blocking_rate_requests": tally.blocking_rate_requests,
        "arrivals": tally.arrivals,
        "departures": tally.departures,
        "admitted": tally.admitted,
        "blocked": tally.blocked,
        "blocked_capacity": reasons.get("capacity", 0),
        "blocked_peering": reasons.get("peering", 0),
        "blocked_transceiver": reasons.get("transceiver", 0),
        "blocked_wavelength": reasons.get("wavelength", 0),
        "blocked_unroutable": reasons.get("unroutable", 0),
        "dropped_at_reopt": reasons.get("drop_at_reopt", 0),
        "lightpaths": lightpaths,
        "local_lightpaths": report.local_lightpaths if report else 0,
        "lightpath_timeunits": lightpaths * span,
        "lightpath_hours": lightpaths * span * HOURS_PER_UNIT,
        "rho": outcome.rho if outcome is not None else "",
        "added_lightpaths": report.added_lightpaths if report else 0,
        "removed_lightpaths": report.removed_lightpaths if report else 0,
        "reconfiguration_distance": report.reconfiguration_distance if report else 0,
        "rho_binding": (
            bool(outcome is not None and report is not None
                 and report.reconfiguration_distance >= outcome.rho)
        ),
        "reroute_count": report.reroute_count if report else 0,
        "feasible": report.feasible if report else "",
        "violation_score": report.violation_score if report else "",
        "transceiver_violations": report.transceiver_violations if report else 0,
        "transceiver_excess": report.transceiver_excess if report else 0,
        "max_transceiver_used": max(transceivers.values(), default=0),
        "max_transceiver_utilization": (
            max(transceivers.values(), default=0) / tx_limit if tx_limit else 0.0
        ),
        "max_wavelength_used": max(wavelengths.values(), default=0),
        "max_wavelength_utilization": (
            max(wavelengths.values(), default=0) / fiber_slots if fiber_slots else 0.0
        ),
        "lightpath_lower_bound": outcome.lightpath_lower_bound if outcome else "",
        "lower_bound_source": outcome.lower_bound_source if outcome else "",
        "gap_to_lower_bound": (
            outcome.gap_to_lower_bound if outcome and outcome.gap_to_lower_bound is not None else ""
        ),
        "ga_evaluations": outcome.evaluations if outcome else 0,
        "ga_generations": outcome.generations if outcome else 0,
        "ga_runtime_s": outcome.runtime_s if outcome else 0.0,
        "stop_reason": outcome.stop_reason if outcome else "",
        "instance_hash": outcome.instance.instance_hash if outcome else "",
        "initial_state_hash": outcome.instance.initial_state_hash if outcome else "",
        "notes": "; ".join(outcome.notes) if outcome and outcome.notes else "",
    }


def block_rows(
    records: Iterable[BlockRecord],
    *,
    run_id: str,
    method: str,
    rho_ratio: float,
    safety_margin: float,
    seed: int,
    slot_index: int,
    timeline: Timeline,
    topology: StaticTopology,
) -> List[Dict[str, Any]]:
    rows = []
    for record in records:
        link = (
            topology.arc_link_id.get(record.tightest_arc)
            if record.tightest_arc is not None
            else ""
        )
        rows.append(
            {
                "run_id": run_id,
                "method": method,
                "rho_ratio": rho_ratio,
                "safety_margin": safety_margin,
                "seed": seed,
                "slot_index": slot_index,
                "request_id": record.request_id,
                "traffic_type": record.traffic_type,
                "hypergiant_id": record.hypergiant_id,
                "bandwidth_gbps": record.bandwidth_gbps,
                "time": record.time,
                "hour": timeline.to_hours(record.time),
                "reason": record.reason,
                "paths_tried": record.paths_tried,
                "tightest_arc": record.tightest_arc if record.tightest_arc is not None else "",
                "tightest_ip_link_id": link or "",
                "tightest_residual_gbps": record.tightest_residual_gbps,
            }
        )
    return rows


def run_row(
    slot_rows: Sequence[Dict[str, Any]],
    *,
    run_id: str,
    method: str,
    rho_ratio: float,
    safety_margin: float,
    seed: int,
    wall_clock_s: float,
    dataset_hash: str,
    id_map_digest: str,
    chain_fingerprint: str,
    status: str = "ok",
    error: str = "",
) -> Dict[str, Any]:
    def number(row, key):
        value = row.get(key, 0)
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    reported = [row for row in slot_rows if row["reported"]]
    pool = reported or slot_rows
    offered = sum(number(row, "offered_gbps_hours") for row in pool)
    carried = sum(number(row, "carried_gbps_hours") for row in pool)
    blocked = offered - carried
    counts = [int(row["lightpaths"]) for row in pool]
    bootstrap = [row for row in slot_rows if not row["reported"]]
    arrivals = sum(int(row["admitted"]) + int(row["blocked"]) for row in pool)
    blocked_requests = sum(int(row["blocked"]) for row in pool)

    return {
        "run_id": run_id,
        "method": method,
        "rho_ratio": rho_ratio,
        "safety_margin": safety_margin,
        "seed": seed,
        "slots_total": len(slot_rows),
        "slots_reported": len(reported),
        "slots_held": sum(1 for row in slot_rows if row["status"] == "held"),
        "slots_infeasible": sum(
            1 for row in slot_rows if str(row.get("feasible")) == "False"
        ),
        "offered_gbps_hours": offered,
        "carried_gbps_hours": carried,
        "blocked_gbps_hours": blocked,
        "blocking_rate_volume": blocked / offered if offered > 0 else 0.0,
        "blocking_rate_requests": blocked_requests / arrivals if arrivals else 0.0,
        "lightpath_hours": sum(number(row, "lightpath_hours") for row in pool),
        "mean_lightpaths": sum(counts) / len(counts) if counts else 0.0,
        "min_lightpaths": min(counts) if counts else 0,
        "max_lightpaths": max(counts) if counts else 0,
        "final_lightpaths": counts[-1] if counts else 0,
        "bootstrap_lightpaths": int(bootstrap[0]["lightpaths"]) if bootstrap else "",
        "total_added": sum(int(row["added_lightpaths"]) for row in pool),
        "total_removed": sum(int(row["removed_lightpaths"]) for row in pool),
        "total_reconfiguration": sum(
            int(row["reconfiguration_distance"]) for row in pool
        ),
        "total_reroute": sum(int(row["reroute_count"]) for row in pool),
        "total_dropped_at_reopt": sum(int(row["dropped_at_reopt"]) for row in pool),
        "transceiver_violations": sum(
            int(row["transceiver_violations"]) for row in pool
        ),
        "ga_total_evaluations": sum(int(row["ga_evaluations"]) for row in slot_rows),
        "optimization_runtime_s": sum(number(row, "ga_runtime_s") for row in slot_rows),
        "wall_clock_s": wall_clock_s,
        "dataset_hash": dataset_hash,
        "id_map_digest": id_map_digest,
        "chain_fingerprint": chain_fingerprint,
        "status": status,
        "error": error,
    }


def check_conservation(
    slot_rows: Sequence[Dict[str, Any]], tolerance: float = 1e-6
) -> List[Dict[str, Any]]:
    """Slots where offered != carried + blocked.

    Asserted empty by the tests and written to validation_failures.jsonl by
    the runner, following the existing study modules.
    """
    failures = []
    for row in slot_rows:
        offered = float(row["offered_gbps_timeunits"])
        carried = float(row["carried_gbps_timeunits"])
        blocked = float(row["blocked_gbps_timeunits"])
        residual = abs(offered - carried - blocked)
        if residual > tolerance:
            failures.append(
                {
                    "run_id": row["run_id"],
                    "slot_index": row["slot_index"],
                    "offered": offered,
                    "carried": carried,
                    "blocked": blocked,
                    "residual": residual,
                }
            )
    return failures
