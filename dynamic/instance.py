"""Assemble one slot's ``StrictInstance`` from the static topology.

Only ``demands``, ``demand_paths``, ``baseline`` and ``rhoLimit`` change from
slot to slot; everything else is shared.

Two things need care here.

*y0 has no spectrum.*  ``baseline_optical_lightpaths.csv`` leaves every
``slot_index`` blank, so the 175 lightpaths must be given concrete slots before
they can serve as z0.  First-fit suffices: the busiest fibre in y0 carries 29 of
its 100 wavelengths.

*Effective capacity is 50 Gbps, not 100.*  The generator pairs a 100 Gbps
lightpath with a 0.5 utilisation ceiling, and the validator compares load
against ``lightpathCapacityGbps`` with no utilisation factor of its own.
Loading 100 here would under-provision every solution by exactly a factor of
two, and no existing test would notice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import csv
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from strict_eon import (
    DEFAULT_OBJECTIVE_WEIGHTS,
    LOCAL_SLOT,
    DemandSpec,
    LightpathGene,
    ObjectiveWeights,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
)

from dynamic.peering import (
    LIGHTPATH_CAPACITY_GBPS,
    MAX_IP_LINK_UTILIZATION,
    USABLE_PER_LIGHTPATH_GBPS,
    OpticalDistanceCache,
    PeeringAllocator,
    assign_batch,
)
from dynamic.requests import RequestRecord
from dynamic.timeline import Timeline
from dynamic.topology import StaticTopology

SPECTRUM_SLOTS = 100
K_PATHS = 10
PROFILE = "dynamic_reopt"

Z0_FIELDS = [
    "ip_link_id",
    "ip_arc_index",
    "src_ip_node_id",
    "dst_ip_node_id",
    "lightpath_ordinal",
    "optical_path_index",
    "optical_path",
    "slot_index",
    "is_local",
]


@dataclass
class SlotDemands:
    """Requests turned into routable demands for one slot."""

    # Everything active at the instant, including anything that could not be
    # placed.  Conservation accounting needs these: a request nobody could
    # route is still offered traffic.
    offered_records: List[RequestRecord] = field(default_factory=list)
    records: List[RequestRecord] = field(default_factory=list)
    specs: List[DemandSpec] = field(default_factory=list)
    paths: List[List[List[int]]] = field(default_factory=list)
    index_of: Dict[str, int] = field(default_factory=dict)
    peering_of: Dict[str, str] = field(default_factory=dict)
    source_of: Dict[str, int] = field(default_factory=dict)
    unassignable: List[str] = field(default_factory=list)
    unroutable: List[str] = field(default_factory=list)
    allocator: Optional[PeeringAllocator] = None

    def __len__(self) -> int:
        return len(self.specs)

    @property
    def offered_gbps(self) -> float:
        return sum(record.bandwidth_gbps for record in self.offered_records)

    @property
    def dropped(self) -> List[str]:
        return self.unassignable + self.unroutable


def shortest_candidate(paths: Sequence[Sequence[int]]) -> int:
    """Index of the fewest-hop candidate, ties going to the lower rank."""
    best = 0
    best_key = (len(paths[0]) - 1, 0)
    for index in range(1, len(paths)):
        key = (len(paths[index]) - 1, index)
        if key < best_key:
            best, best_key = index, key
    return best


def default_routes(paths: Sequence[Sequence[Sequence[int]]]) -> List[int]:
    return [shortest_candidate(candidates) for candidates in paths]


def materialize_y0(topology: StaticTopology) -> List[LightpathGene]:
    """Give y0's lightpaths concrete spectrum slots.

    Deterministic first-fit over the canonical fibre occupancy.  Intra-PoP
    lightpaths take the sentinel slot: they cross no fibre, so they contend
    for nothing.
    """
    occupancy: Dict[Tuple[int, int], set] = {}
    genes: List[LightpathGene] = []
    for arc in sorted(topology.y0_lightpaths):
        path_index = topology.y0_optical_path[arc]
        for _ in range(topology.y0_lightpaths[arc]):
            if topology.is_local(arc):
                genes.append(LightpathGene(arc, path_index, LOCAL_SLOT))
                continue
            edges = topology.optical_edges_of(arc, path_index)
            slot = _first_free_slot(occupancy, edges)
            if slot is None:
                raise ValueError(
                    f"No free spectrum slot for a y0 lightpath on "
                    f"{topology.arc_link_id[arc]}; the initial state does not fit"
                )
            for edge in edges:
                occupancy.setdefault(edge, set()).add(slot)
            genes.append(LightpathGene(arc, path_index, slot))
    genes.sort(key=lambda gene: (gene.ip_arc, gene.optical_path, gene.slot_hint))
    return genes


def _first_free_slot(occupancy, edges, limit: int = SPECTRUM_SLOTS) -> Optional[int]:
    for slot in range(limit):
        if all(slot not in occupancy.get(edge, ()) for edge in edges):
            return slot
    return None


def build_slot_demands(
    topology: StaticTopology,
    cache: OpticalDistanceCache,
    records: Sequence[RequestRecord],
    *,
    allocator: Optional[PeeringAllocator] = None,
) -> SlotDemands:
    """Assign ingress peerings, then turn requests into demands.

    ``allocator`` lets a caller reuse live peering state; omitted, Algorithm 1
    runs from empty over the whole active set, which is what a re-optimization
    instant does.
    """
    hypergiant = [record for record in records if record.is_hypergiant]
    if allocator is None:
        assignment, unassignable, allocator = assign_batch(topology, cache, hypergiant)
    else:
        assignment, unassignable = {}, []
        for record in sorted(
            hypergiant, key=lambda item: (-item.bandwidth_gbps, item.request_id)
        ):
            chosen = allocator.assign(
                record.hypergiant_id, record.dst_ip, record.bandwidth_gbps
            )
            if chosen is None:
                unassignable.append(record.request_id)
            else:
                assignment[record.request_id] = chosen

    result = SlotDemands(
        offered_records=list(records),
        unassignable=list(unassignable),
        allocator=allocator,
    )
    dropped = set(unassignable)
    for record in records:
        if record.request_id in dropped:
            continue
        if record.is_hypergiant:
            source = assignment[record.request_id].peering_ip
            result.peering_of[record.request_id] = assignment[
                record.request_id
            ].cdn_node_id
        else:
            source = record.src_ip
        # The scope keys the per-hypergiant candidate family, whose transit
        # rules differ from BG's.
        key = (record.scope, source, record.dst_ip)
        candidates = topology.candidate_ip_paths.get(key)
        if not candidates:
            result.unroutable.append(record.request_id)
            if record.is_hypergiant:
                allocator.release(
                    result.peering_of.pop(record.request_id), record.bandwidth_gbps
                )
            continue
        result.index_of[record.request_id] = len(result.specs)
        result.source_of[record.request_id] = source
        result.records.append(record)
        result.specs.append(
            DemandSpec(
                record.request_id, source, record.dst_ip, record.bandwidth_gbps
            )
        )
        result.paths.append([list(path) for path in candidates])
    return result


def build_slot_instance(
    topology: StaticTopology,
    demands: SlotDemands,
    lightpaths: Sequence[LightpathGene],
    *,
    rho: int,
    slot_index: int,
    timeline: Timeline,
    routing_genes: Optional[Sequence[int]] = None,
    previous_routes: Optional[Dict[str, Tuple[int, ...]]] = None,
    objective_weights: ObjectiveWeights = DEFAULT_OBJECTIVE_WEIGHTS,
    dataset_hash: str = "",
    idmap_digest: str = "",
    optical_k: Optional[int] = None,
    mbb_transceiver_check: bool = True,
) -> StrictInstance:
    start, end = timeline.window_bounds(slot_index)
    genes = (
        list(routing_genes)
        if routing_genes is not None
        else default_routes(demands.paths)
    )
    if len(genes) != len(demands.specs):
        raise ValueError(
            f"{len(genes)} routing genes for {len(demands.specs)} demands"
        )
    instance = StrictInstance(
        parameters={
            # Effective, not nominal: see the module docstring.
            "lightpathCapacityGbps": USABLE_PER_LIGHTPATH_GBPS,
            "rawLightpathCapacityGbps": LIGHTPATH_CAPACITY_GBPS,
            "maxIpLinkUtilization": MAX_IP_LINK_UTILIZATION,
            "spectrumSlots": SPECTRUM_SLOTS,
            "kPaths": K_PATHS,
            "rhoLimit": int(rho),
            "pTransponder": 1.0,
            "profile": PROFILE,
            "linkModel": "undirected",
            "transceiversPerNode": max(topology.transceivers.values()),
            # Physically real, but beyond the paper, whose make-before-break
            # section constrains only spectrum during the transition.
            "mbbTransceiverCheck": bool(mbb_transceiver_check),
            "opticalK": int(optical_k if optical_k is not None else topology.optical_k),
            "opticalStretchMax": float(topology.optical_stretch_max),
            "slotIndex": int(slot_index),
            "snapshotId": timeline.snapshot_id(slot_index),
            "windowStart": start,
            "windowEnd": end,
            "datasetHash": dataset_hash,
            "idMapDigest": idmap_digest,
        },
        optical_nodes=list(topology.optical_nodes),
        optical_edges=list(topology.optical_edges),
        ip_nodes=list(topology.ip_nodes),
        ip_to_optical=dict(topology.ip_to_optical),
        ip_arcs=list(topology.ip_arcs),
        optical_paths=topology.optical_paths,
        demands=list(demands.specs),
        demand_paths=demands.paths,
        baseline=StrictChromosome(genes, [LightpathGene(g.ip_arc, g.optical_path, g.slot_hint) for g in lightpaths]),
        transceivers=dict(topology.transceivers),
        previous_routes=dict(previous_routes or {}),
        objective_weights=objective_weights,
        local_arcs=topology.local_arcs,
        slot_index=slot_index,
    )
    assign_hashes(instance)
    return instance


# ── z0 persistence ───────────────────────────────────────────────────────────


def write_z0(path: str | Path, topology: StaticTopology, genes: Sequence[LightpathGene]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    counters: Dict[int, int] = {}
    rows = []
    for gene in genes:
        ordinal = counters.get(gene.ip_arc, 0)
        counters[gene.ip_arc] = ordinal + 1
        u, v = topology.ip_arcs[gene.ip_arc]
        path_nodes = topology.optical_paths[gene.ip_arc][gene.optical_path]
        rows.append(
            {
                "ip_link_id": topology.arc_link_id[gene.ip_arc],
                "ip_arc_index": gene.ip_arc,
                "src_ip_node_id": topology.idmap.ip_name(u),
                "dst_ip_node_id": topology.idmap.ip_name(v),
                "lightpath_ordinal": ordinal,
                "optical_path_index": gene.optical_path,
                "optical_path": "-".join(
                    topology.idmap.opt_name(node) for node in path_nodes
                ),
                "slot_index": gene.slot_hint,
                "is_local": int(topology.is_local(gene.ip_arc)),
            }
        )
    with open(target, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=Z0_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_z0(path: str | Path) -> List[LightpathGene]:
    genes: List[LightpathGene] = []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            genes.append(
                LightpathGene(
                    int(row["ip_arc_index"]),
                    int(row["optical_path_index"]),
                    int(row["slot_index"]),
                )
            )
    genes.sort(key=lambda gene: (gene.ip_arc, gene.optical_path, gene.slot_hint))
    return genes
