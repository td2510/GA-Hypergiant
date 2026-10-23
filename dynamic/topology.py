"""Static network, shared by all twelve slots.

Read once per study.  Only ``demands``, ``demand_paths``, ``baseline`` and
``rhoLimit`` change from slot to slot.

Two modelling points are settled here.

*Undirected IP links.*  The generator keeps ``num_lightpaths`` per *undirected*
link and aggregates load from both directions onto it, so arcs are canonical
``(min, max)`` pairs and a hop in either orientation charges the same arc.  That
is 70 arcs, not 140.

*Optical path candidates.*  ``candidate_optical_paths.csv`` offers exactly one
path per IP link: the generator takes "all equal-cost shortest paths", but with
continuous Euclidean fibre lengths an exact tie essentially never occurs, so the
set always collapses to one.  That would make the GA's optical-path gene
degenerate, reducing the optical layer from routing+spectrum to spectrum alone.
We therefore extend each arc with k-shortest alternatives, keeping the
generator's own path at index 0 so ``optical_k=1`` reproduces the dataset.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import csv
from itertools import islice
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Sequence, Tuple

import networkx as nx

from dynamic.ids import IdMap, build_id_map
from dynamic.paths import DatasetPaths

Arc = Tuple[int, int]

DEFAULT_OPTICAL_K = 3
DEFAULT_OPTICAL_STRETCH_MAX = 2.0

# Sentinel the generator writes for a lightpath between two routers sharing a
# PoP.  Such a lightpath crosses no fibre and so consumes no wavelength, but it
# still burns a transceiver at each end.
LOCAL_COLLOCATION = "local_collocation"


@dataclass(frozen=True)
class PeeringRecord:
    cdn_node_id: str
    hypergiant_id: str
    peering_ip: int
    capacity_gbps: float
    transceivers: int


@dataclass
class StaticTopology:
    idmap: IdMap
    optical_nodes: List[int]
    optical_edges: List[Tuple[int, int, float]]  # undirected, (u, v, length_km)
    ip_nodes: List[int]
    ip_to_optical: Dict[int, int]
    ip_arcs: List[Arc]  # canonical (min, max)
    arc_index: Dict[Arc, int]
    arc_link_id: Dict[int, str]  # arc index -> "ip_link_k"
    link_arc: Dict[str, int]  # "ip_link_k" -> arc index
    optical_paths: List[List[List[int]]]  # per arc; index 0 is the dataset's
    transceivers: Dict[int, int]
    local_arcs: FrozenSet[int]
    peerings: List[PeeringRecord]
    peerings_by_hg: Dict[str, List[PeeringRecord]]
    user_routers: FrozenSet[int]
    candidate_ip_paths: Dict[Tuple[str, int, int], List[List[int]]]
    y0_lightpaths: Dict[int, int]  # arc index -> lightpath count, sums to 175
    y0_optical_path: Dict[int, int]  # arc index -> optical path index (always 0)
    optical_k: int = DEFAULT_OPTICAL_K
    optical_stretch_max: float = DEFAULT_OPTICAL_STRETCH_MAX

    def arc_of(self, u: int, v: int) -> Optional[int]:
        """Arc index for a hop in either orientation (undirected model)."""
        key = (u, v) if u <= v else (v, u)
        return self.arc_index.get(key)

    def arcs_for_path(self, path: Sequence[int]) -> List[int]:
        arcs: List[int] = []
        for u, v in zip(path, path[1:]):
            index = self.arc_of(u, v)
            if index is None:
                raise KeyError(f"Hop ({u}, {v}) is not an IP link")
            arcs.append(index)
        return arcs

    def is_local(self, arc: int) -> bool:
        return arc in self.local_arcs

    def optical_edges_of(self, arc: int, path_index: int) -> List[Arc]:
        path = self.optical_paths[arc][path_index]
        return [
            (a, b) if a <= b else (b, a) for a, b in zip(path, path[1:])
        ]

    @property
    def total_y0_lightpaths(self) -> int:
        return sum(self.y0_lightpaths.values())


def _read(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _canonical(u: int, v: int) -> Arc:
    return (u, v) if u <= v else (v, u)


def _optical_graph(edges: Sequence[Tuple[int, int, float]]) -> nx.Graph:
    graph = nx.Graph()
    for u, v, length in edges:
        graph.add_edge(u, v, length_km=float(length))
    return graph


def _path_length(graph: nx.Graph, path: Sequence[int]) -> float:
    return sum(
        graph[u][v]["length_km"] for u, v in zip(path, path[1:])
    )


def _k_shortest_optical(
    graph: nx.Graph,
    source: int,
    target: int,
    dataset_path: List[int],
    *,
    k: int,
    stretch_max: float,
) -> List[List[int]]:
    """Dataset path first, then alternatives within the stretch budget.

    The stretch cap matters: on this topology the third simple path is a median
    1.35x the shortest but reaches 13.89x in the worst case, and such a detour
    burns wavelengths on every fibre it crosses for no routing benefit.
    """
    if source == target:
        return [list(dataset_path)]
    paths: List[List[int]] = [list(dataset_path)]
    if k <= 1:
        return paths

    try:
        generated = list(
            islice(nx.shortest_simple_paths(graph, source, target, weight="length_km"), k * 3)
        )
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return paths

    if not generated:
        return paths
    reference = _path_length(graph, generated[0])
    budget = reference * stretch_max if reference > 0 else float("inf")

    for candidate in generated:
        if len(paths) >= k:
            break
        if candidate in paths:
            continue
        if _path_length(graph, candidate) > budget + 1e-9:
            continue
        paths.append(list(candidate))
    return paths


def _parse_ip_path(value: str, idmap: IdMap) -> List[int]:
    return [idmap.ip(name) for name in value.split("-") if name]


def _parse_optical_path(value: str, idmap: IdMap) -> List[int]:
    return [idmap.opt(name) for name in value.split("-") if name]


def load_static_topology(
    paths: DatasetPaths,
    *,
    optical_k: int = DEFAULT_OPTICAL_K,
    optical_stretch_max: float = DEFAULT_OPTICAL_STRETCH_MAX,
) -> StaticTopology:
    ip_rows = _read(paths["ip_nodes"])
    optical_rows = _read(paths["optical_nodes"])
    idmap = build_id_map(
        [row["ip_node_id"] for row in ip_rows],
        [row["optical_node_id"] for row in optical_rows],
    )

    ip_nodes = sorted(idmap.ip(row["ip_node_id"]) for row in ip_rows)
    optical_nodes = sorted(idmap.opt(row["optical_node_id"]) for row in optical_rows)
    ip_to_optical = {
        idmap.ip(row["ip_node_id"]): idmap.opt(row["optical_node_id"])
        for row in ip_rows
    }
    transceivers = {
        idmap.ip(row["ip_node_id"]): int(row["transceivers"]) for row in ip_rows
    }

    collocation = _read(paths["ip_optical"])
    for row in collocation:
        node = idmap.ip(row["ip_node_id"])
        expected = idmap.opt(row["optical_node_id"])
        if ip_to_optical[node] != expected:
            raise ValueError(
                f"ip_optical_collocation disagrees with ip_nodes for "
                f"{row['ip_node_id']}"
            )

    optical_edges: List[Tuple[int, int, float]] = []
    for row in _read(paths["optical_links"]):
        u = idmap.opt(row["src_optical_node_id"])
        v = idmap.opt(row["dst_optical_node_id"])
        a, b = _canonical(u, v)
        optical_edges.append((a, b, float(row["length_km"])))
    optical_edges.sort()
    graph = _optical_graph(optical_edges)

    ip_arcs: List[Arc] = []
    arc_link_id: Dict[int, str] = {}
    link_arc: Dict[str, int] = {}
    raw_links: List[Tuple[Arc, str]] = []
    for row in _read(paths["ip_links"]):
        u = idmap.ip(row["src_ip_node_id"])
        v = idmap.ip(row["dst_ip_node_id"])
        raw_links.append((_canonical(u, v), row["ip_link_id"]))
    raw_links.sort()
    for index, (arc, link_id) in enumerate(raw_links):
        ip_arcs.append(arc)
        arc_link_id[index] = link_id
        link_arc[link_id] = index
    arc_index = {arc: index for index, arc in enumerate(ip_arcs)}
    if len(arc_index) != len(ip_arcs):
        raise ValueError("Duplicate IP link after canonicalisation")

    dataset_optical: Dict[Arc, List[int]] = {}
    for row in _read(paths["candidate_optical_paths"]):
        u = idmap.ip(row["ip_src"])
        v = idmap.ip(row["ip_dst"])
        arc = _canonical(u, v)
        if arc not in arc_index or arc in dataset_optical:
            continue
        path = _parse_optical_path(row["optical_path"], idmap)
        if (u, v) != arc:
            path = list(reversed(path))
        dataset_optical[arc] = path

    optical_paths: List[List[List[int]]] = []
    local_arcs: List[int] = []
    for index, arc in enumerate(ip_arcs):
        u, v = arc
        source, target = ip_to_optical[u], ip_to_optical[v]
        if source == target:
            local_arcs.append(index)
            optical_paths.append([[source]])
            continue
        dataset_path = dataset_optical.get(arc)
        if dataset_path is None:
            raise ValueError(f"No candidate optical path for IP link {arc_link_id[index]}")
        if dataset_path[0] != source or dataset_path[-1] != target:
            raise ValueError(
                f"Optical path for {arc_link_id[index]} does not span its endpoints"
            )
        optical_paths.append(
            _k_shortest_optical(
                graph,
                source,
                target,
                dataset_path,
                k=optical_k,
                stretch_max=optical_stretch_max,
            )
        )

    candidate_ip_paths: Dict[Tuple[str, int, int], List[List[int]]] = {}
    ranked: Dict[Tuple[str, int, int], List[Tuple[int, List[int]]]] = {}
    for row in _read(paths["candidate_ip_paths"]):
        scope = row["scope"]
        src = idmap.ip(row["src_ip_node_id"])
        dst = idmap.ip(row["dst_ip_node_id"])
        node_path = _parse_ip_path(row["ip_path"], idmap)
        _verify_link_path(node_path, row["ip_link_path"], link_arc, ip_arcs, row)
        ranked.setdefault((scope, src, dst), []).append(
            (int(row["path_rank"]), node_path)
        )
    for key, entries in ranked.items():
        entries.sort(key=lambda item: item[0])
        candidate_ip_paths[key] = [path for _, path in entries]

    peerings: List[PeeringRecord] = []
    for row in _read(paths["cdn_peering"]):
        node = idmap.ip(row["peering_ip_node_id"])
        peerings.append(
            PeeringRecord(
                cdn_node_id=row["cdn_node_id"],
                hypergiant_id=row["hypergiant_id"],
                peering_ip=node,
                capacity_gbps=float(row["peering_capacity_gbps"]),
                transceivers=transceivers[node],
            )
        )
    peerings.sort(key=lambda record: (record.hypergiant_id, record.cdn_node_id))
    peerings_by_hg: Dict[str, List[PeeringRecord]] = {}
    for record in peerings:
        peerings_by_hg.setdefault(record.hypergiant_id, []).append(record)

    user_routers = frozenset(
        idmap.ip(row["ip_node_id"]) for row in _read(paths["end_user_mapping"])
    )

    y0_lightpaths: Dict[int, int] = {}
    y0_optical_path: Dict[int, int] = {}
    for row in _read(paths["initial_lightpath_loads"]):
        link_id = row["ip_link_id"]
        if link_id not in link_arc:
            raise ValueError(f"y0 references unknown IP link {link_id}")
        index = link_arc[link_id]
        count = int(row["num_lightpaths"])
        if count < 0:
            raise ValueError(f"Negative lightpath count on {link_id}")
        if count:
            y0_lightpaths[index] = count
            y0_optical_path[index] = 0

    return StaticTopology(
        idmap=idmap,
        optical_nodes=optical_nodes,
        optical_edges=optical_edges,
        ip_nodes=ip_nodes,
        ip_to_optical=ip_to_optical,
        ip_arcs=ip_arcs,
        arc_index=arc_index,
        arc_link_id=arc_link_id,
        link_arc=link_arc,
        optical_paths=optical_paths,
        transceivers=transceivers,
        local_arcs=frozenset(local_arcs),
        peerings=peerings,
        peerings_by_hg=peerings_by_hg,
        user_routers=user_routers,
        candidate_ip_paths=candidate_ip_paths,
        y0_lightpaths=y0_lightpaths,
        y0_optical_path=y0_optical_path,
        optical_k=optical_k,
        optical_stretch_max=optical_stretch_max,
    )


def _verify_link_path(
    node_path: Sequence[int],
    link_path: str,
    link_arc: Dict[str, int],
    ip_arcs: Sequence[Arc],
    row: Dict[str, str],
) -> None:
    """Cross-check the two encodings the generator writes for every path.

    ``ip_path`` and ``ip_link_path`` are independent columns; if a future
    regeneration lets them drift, every downstream load figure silently shifts.
    """
    link_ids = [item for item in link_path.split("-") if item]
    hops = list(zip(node_path, node_path[1:]))
    if len(link_ids) != len(hops):
        raise ValueError(
            f"ip_path/ip_link_path length mismatch for {row.get('ip_path_id')}: "
            f"{len(hops)} hops vs {len(link_ids)} links"
        )
    for (u, v), link_id in zip(hops, link_ids):
        index = link_arc.get(link_id)
        if index is None:
            raise ValueError(f"Candidate path references unknown link {link_id}")
        if ip_arcs[index] != _canonical(u, v):
            raise ValueError(
                f"Candidate path {row.get('ip_path_id')} hop ({u}, {v}) does not "
                f"match {link_id}"
            )
