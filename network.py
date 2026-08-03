"""
network.py — Network topology creation for EON optimization.

Provides three predefined topologies (small / medium / large) and
helper functions for path-finding and adjacency maps.
"""

from typing import Dict, List

from eon_types import IPNode, FiberLink, IPLink, Demand, GAParams, NetworkData
from graph_utils import (
    _adjacency,
    _bfs_shortest,
    all_pair_paths,
    k_shortest_paths,
    link_key,
    node_to_links_map,
)
from topologies import TOPOLOGIES


# Compatibility alias for existing imports.
_TOPOLOGIES = TOPOLOGIES


def create_network(name: str = 'small') -> NetworkData:
    """Build a NetworkData object for the given topology name."""
    cfg = _TOPOLOGIES[name]
    N = cfg['ip_nodes']
    params = GAParams(transceivers_per_node=cfg['tx'])

    ip_nodes = [IPNode(i, f"N{i}", cfg['tx']) for i in range(N)]

    fiber_links = [FiberLink(a, b, params.wavelength_capacity, params.spectrum_slots)
                   for a, b in cfg['fibers']]
    opt_adj = _adjacency(cfg['fibers'])

    ip_links = [
        IPLink(i, j, paths)
        for i, j, paths in all_pair_paths(N, opt_adj, params.k_paths)
    ]

    demands = [Demand(i, s, d, v) for i, (s, d, v) in enumerate(cfg['demands'])]

    ip_edges = [(i, j) for i in range(N) for j in range(i + 1, N)]
    ip_adj = _adjacency(ip_edges)
    demand_paths = []
    for dm in demands:
        cpy = {k: set(v) for k, v in ip_adj.items()}
        ps = k_shortest_paths(cpy, dm.source, dm.destination, params.k_paths)
        demand_paths.append(ps if ps else [[dm.source, dm.destination]])

    return NetworkData(ip_nodes, fiber_links, ip_links, demands, demand_paths, params)


def load_from_json(filepath: str) -> NetworkData:
    """Load a network from a custom JSON file.

    Delegates to json_loader.load_network_from_json().
    """
    from json_loader import load_network_from_json
    return load_network_from_json(filepath)


def list_networks() -> List[Dict[str, object]]:
    """Return metadata for all available topologies."""
    return [
        {'name': n, 'nodes': c['ip_nodes'], 'demands': len(c['demands']),
         'fibers': len(c['fibers']), 'tx': c['tx']}
        for n, c in _TOPOLOGIES.items()
    ]
