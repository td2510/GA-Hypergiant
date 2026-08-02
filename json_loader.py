"""
json_loader.py — Load network data from user's custom JSON format.

JSON format (prototype):
{
  "parameters": { "lightpathCapacityTbps": 0.1, ... },
  "opticalNodes": [ { "id": 0, "name": "Opt_0" }, ... ],
  "ipNodes": [ { "id": 0, "name": "IP_0", "transceivers": 20, "opticalNodeId": 0 }, ... ],
  "opticalLinks": [ { "src": 0, "dst": 1, "wavelengthCapacity": 20, "lengthKm": 100.0 }, ... ],
  "candidateIpLinks": [
    { "src": 0, "dst": 1, "opticalPaths": [ [ { "src": 0, "dst": 1 } ], ... ] }, ...
  ],
  "demands": [ { "source": 0, "destination": 1, "volume": 125.5 }, ... ]
}

Key mappings:
  opticalNodes    → separate optical-layer nodes
  ipNodes         → IP-layer nodes, each references an opticalNodeId
  opticalLinks    → fiber links between optical nodes
  candidateIpLinks→ possible IP links between IP nodes, each has opticalPaths
  demands         → traffic demands (source/destination are IP node IDs)
"""

import json
from typing import Dict, Set, List, Tuple

from eon_types import (
    OpticalNode,
    IPNode,
    FiberLink,
    IPLink,
    Demand,
    GAParams,
    NetworkData,
)
from network import k_shortest_paths, _adjacency, link_key


def load_network_from_json(filepath: str) -> NetworkData:
    """Load a network definition from a JSON file and return NetworkData.

    The JSON file must follow the prototype format described in this module's
    docstring.  Missing optional fields are handled with sensible defaults.
    """
    with open(filepath, "r") as f:
        data = json.load(f)

    # ── Parameters ──────────────────────────────────────────────────────────
    p = data.get("parameters", {})
    params = GAParams(
        lightpath_capacity=p.get("lightpathCapacityGbps", 100.0),
        max_utilization=p.get("maxUtilization", 0.5),
        k_paths=p.get("kPaths", 3),
        wavelength_capacity=p.get("wavelengthCapacity", 20),
        guardband=p.get("guardband", 1),
        spectrum_slots=p.get("spectrumSlots", 12),
    )

    # ── Optical Nodes ───────────────────────────────────────────────────────
    optical_nodes = []
    for on in data.get("opticalNodes", []):
        optical_nodes.append(
            OpticalNode(
                id=on["id"],
                name=on.get("name", f"Opt_{on['id']}"),
            )
        )

    # ── IP Nodes ────────────────────────────────────────────────────────────
    ip_nodes = []
    for ipn in data.get("ipNodes", []):
        ip_nodes.append(
            IPNode(
                id=ipn["id"],
                name=ipn.get("name", f"IP_{ipn['id']}"),
                transceivers=ipn.get("transceivers", params.transceivers_per_node),
                optical_node_id=ipn.get("opticalNodeId", ipn["id"]),
            )
        )

    # ── Optical (Fiber) Links ───────────────────────────────────────────────
    fiber_links = []
    for ol in data.get("opticalLinks", []):
        fiber_links.append(
            FiberLink(
                from_node=ol["src"],
                to_node=ol["dst"],
                wavelength_capacity=ol.get(
                    "wavelengthCapacity", params.wavelength_capacity
                ),
                spectrum_slots=ol.get("spectrumSlots", params.spectrum_slots),
                length_km=ol.get("lengthKm", 0.0),
            )
        )

    # ── Candidate IP Links ─────────────────────────────────────────────────
    ip_links = []
    ip_edges = []  # for IP adjacency graph (pairs of IP node IDs)
    for cil in data.get("candidateIpLinks", []):
        src = cil["src"]
        dst = cil["dst"]
        # Convert opticalPaths: list of paths, each path is list of {src,dst} hops
        # → list of optical node ID lists
        optical_paths = []
        for opath in cil.get("opticalPaths", []):
            if not opath:
                continue
            # Reconstruct optical node ID list from hop list
            node_list = _hops_to_node_list(opath)
            if node_list:
                optical_paths.append(node_list)
        # Fallback: if no optical paths provided, use direct path
        if not optical_paths:
            optical_paths.append([src, dst])

        # Ensure from_node < to_node for consistency
        a, b = min(src, dst), max(src, dst)
        ip_links.append(IPLink(a, b, optical_paths))
        ip_edges.append((a, b))

    # If no candidateIpLinks provided, fall back to all-pairs mesh
    if not ip_links:
        N = len(ip_nodes)
        opt_adj = _adjacency([(fl.from_node, fl.to_node) for fl in fiber_links])
        for i in range(N):
            for j in range(i + 1, N):
                cpy = {k: set(v) for k, v in opt_adj.items()}
                paths = k_shortest_paths(cpy, i, j, params.k_paths)
                ip_links.append(IPLink(i, j, paths if paths else [[i, j]]))
                ip_edges.append((i, j))

    # ── Demands ─────────────────────────────────────────────────────────────
    demands = []
    for i, d in enumerate(data.get("demands", [])):
        demands.append(
            Demand(
                id=i,
                source=d["source"],
                destination=d["destination"],
                volume=float(d.get("volume", 0.0)),
            )
        )

    # ── Demand Paths (k-shortest IP paths from IP topology) ────────────────
    # Build IP adjacency from candidateIpLinks
    ip_adj = _adjacency(ip_edges)
    demand_paths = []
    for dm in demands:
        cpy = {k: set(v) for k, v in ip_adj.items()}
        ps = k_shortest_paths(cpy, dm.source, dm.destination, params.k_paths)
        demand_paths.append(ps if ps else [[dm.source, dm.destination]])

    return NetworkData(
        ip_nodes=ip_nodes,
        fiber_links=fiber_links,
        ip_links=ip_links,
        demands=demands,
        demand_paths=demand_paths,
        params=params,
        optical_nodes=optical_nodes,
    )


def _hops_to_node_list(hops: list) -> List[int]:
    """Convert a list of {src, dst} hop dicts to an ordered node ID list.

    Example: [{'src': 0, 'dst': 1}, {'src': 1, 'dst': 2}] → [0, 1, 2]
    """
    if not hops:
        return []
    node_list = [hops[0]["src"]]
    for hop in hops:
        node_list.append(hop["dst"])
    return node_list
