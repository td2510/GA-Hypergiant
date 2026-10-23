"""Connection requests and the event stream between re-optimizations.

Demands handed to the GA are the requests *alive at the re-optimization
instant*, not the generator's pre-aggregated two-hour demand matrices: the
matrices average over the window and destroy request identity, which the
rolling formulation needs in order to tell a surviving demand from a new one.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import csv
from pathlib import Path
from typing import Iterator, List, Optional, Sequence, Tuple

from dynamic.ids import IdMap

ARRIVAL = "arrival"
DEPARTURE = "departure"


@dataclass(frozen=True)
class RequestRecord:
    request_id: str
    traffic_type: str  # "H" or "BG"
    arrival_time: float
    end_time: float
    bandwidth_gbps: float
    hypergiant_id: str  # "" for BG
    dst_ip: int
    # BG: the fixed source.  H: the ingress peering the *generator* happened to
    # pick, kept only for provenance -- the greedy user-CDN layer re-chooses it.
    src_ip: Optional[int] = None
    cdn_node_id: str = ""
    end_user_node_id: str = ""

    @property
    def scope(self) -> str:
        """Candidate-path family: per-hypergiant for H, shared for BG.

        The transit rules differ (generator README section 2.4): BG may not
        cross any peering router, while H of hg_k may not cross another peering
        of hg_k.  Using the wrong scope yields routes that violate the model
        without any constraint catching it.
        """
        return self.hypergiant_id if self.traffic_type == "H" else "BG"

    @property
    def is_hypergiant(self) -> bool:
        return self.traffic_type == "H"


@dataclass(frozen=True)
class Event:
    time: float
    kind: str  # ARRIVAL or DEPARTURE
    record: RequestRecord


class RequestStream:
    """Immutable, index-backed view over ``all_dynamic_requests.csv``."""

    def __init__(self, records: Sequence[RequestRecord]):
        self._by_arrival: List[RequestRecord] = sorted(
            records, key=lambda r: (r.arrival_time, r.request_id)
        )
        self._arrivals: List[float] = [r.arrival_time for r in self._by_arrival]
        self._by_end: List[RequestRecord] = sorted(
            records, key=lambda r: (r.end_time, r.request_id)
        )
        self._ends: List[float] = [r.end_time for r in self._by_end]

    def __len__(self) -> int:
        return len(self._by_arrival)

    def __iter__(self) -> Iterator[RequestRecord]:
        return iter(self._by_arrival)

    @property
    def records(self) -> Tuple[RequestRecord, ...]:
        return tuple(self._by_arrival)

    def active_at(self, t: float) -> List[RequestRecord]:
        """Requests holding a connection at ``t``: arrival <= t < end."""
        upto = bisect_right(self._arrivals, t)
        return [record for record in self._by_arrival[:upto] if record.end_time > t]

    def offered_at(self, t: float) -> float:
        return sum(record.bandwidth_gbps for record in self.active_at(t))

    def events_in(self, t_start: float, t_end: float) -> Iterator[Event]:
        """Events strictly inside the window, in resolution order.

        Boundaries follow from ``active_at`` so that no request is installed
        twice or lost:

        * arrivals with ``t_start < arrival < t_end`` -- one at exactly
          ``t_start`` is already in ``active_at(t_start)``, and one at exactly
          ``t_end`` belongs to the next slot's active set;
        * departures with ``t_start < end <= t_end`` -- one ending exactly at
          ``t_start`` was never active, and one ending exactly at ``t_end``
          must be released before that slot begins.

        Ties resolve departures first so a freed route is available to an
        arrival at the same instant.
        """
        events: List[Event] = []

        low = bisect_right(self._arrivals, t_start)
        for record in self._by_arrival[low:]:
            if record.arrival_time >= t_end:
                break
            events.append(Event(record.arrival_time, ARRIVAL, record))

        low = bisect_right(self._ends, t_start)
        for record in self._by_end[low:]:
            if record.end_time > t_end:
                break
            events.append(Event(record.end_time, DEPARTURE, record))

        events.sort(
            key=lambda event: (
                event.time,
                0 if event.kind == DEPARTURE else 1,
                event.record.request_id,
            )
        )
        return iter(events)


def parse_request_row(row: dict, idmap: IdMap) -> RequestRecord:
    traffic_type = row["traffic_type"]
    src = row.get("src_ip_node_id") or ""
    return RequestRecord(
        request_id=row["request_id"],
        traffic_type=traffic_type,
        arrival_time=float(row["arrival_time"]),
        end_time=float(row["end_time"]),
        bandwidth_gbps=float(row["bandwidth_gbps"]),
        hypergiant_id=row.get("hypergiant_id") or "",
        dst_ip=idmap.ip(row["dst_ip_node_id"]),
        src_ip=idmap.ip(src) if src else None,
        cdn_node_id=row.get("cdn_node_id") or "",
        end_user_node_id=row.get("end_user_node_id") or "",
    )


def load_requests(path: str | Path, idmap: IdMap) -> RequestStream:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        records = [parse_request_row(row, idmap) for row in csv.DictReader(handle)]
    for record in records:
        if record.traffic_type not in {"H", "BG"}:
            raise ValueError(
                f"Request {record.request_id} has unknown traffic_type "
                f"{record.traffic_type!r}"
            )
        if record.traffic_type == "BG" and record.src_ip is None:
            raise ValueError(f"BG request {record.request_id} has no source router")
        if record.traffic_type == "H" and not record.hypergiant_id:
            raise ValueError(f"H request {record.request_id} has no hypergiant")
        if record.end_time <= record.arrival_time:
            raise ValueError(
                f"Request {record.request_id} ends at or before it arrives"
            )
    return RequestStream(records)
