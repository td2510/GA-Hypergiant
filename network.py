"""
network.py — Network topology creation for EON optimization.

Provides three predefined topologies (small / medium / large) and
helper functions for path-finding and adjacency maps.
"""

from collections import defaultdict
from typing import Dict, Set, List, Tuple, Optional

from eon_types import IPNode, FiberLink, IPLink, Demand, GAParams, NetworkData


# ── K-Shortest Paths (Yen's algorithm, hop-count) ──────────────────────────

def _bfs_shortest(adj: Dict[int, Set[int]], src: int, dst: int) -> Optional[List[int]]:
    """BFS shortest path by hop count."""
    if src == dst:
        return [src]
    visited = {src}
    queue = [[src]]
    while queue:
        path = queue.pop(0)
        node = path[-1]
        if node == dst:
            return path
        for nb in adj.get(node, set()):
            if nb not in visited:
                visited.add(nb)
                queue.append(path + [nb])
    return None


def k_shortest_paths(adj: Dict[int, Set[int]], src: int, dst: int, k: int) -> List[List[int]]:
    """Yen's algorithm for k-shortest paths (by hop count)."""
    if src == dst:
        return [[src]]
    first = _bfs_shortest(adj, src, dst)
    if not first:
        return []
    result = [first]
    candidates: List[Tuple[List[int], int]] = []
    for i in range(1, k):
        prev = result[i - 1]
        for spur_idx in range(len(prev) - 1):
            spur_node = prev[spur_idx]
            root_path = prev[:spur_idx + 1]
            removed_edges = []
            for p in result:
                if p[:spur_idx + 1] == root_path and spur_idx + 1 < len(p):
                    a, b = p[spur_idx], p[spur_idx + 1]
                    if b in adj.get(a, set()):
                        adj[a].discard(b); adj[b].discard(a)
                        removed_edges.append((a, b))
            removed_nodes = set()
            for n in root_path[:-1]:
                removed_nodes.add(n)
                for nb in list(adj.get(n, set())):
                    adj[nb].discard(n); removed_edges.append((n, nb))
            spur_path = _bfs_shortest(adj, spur_node, dst)
            for a, b in removed_edges:
                adj.setdefault(a, set()).add(b)
                adj.setdefault(b, set()).add(a)
            if spur_path:
                total = root_path[:-1] + spur_path
                if total not in result and total not in [c[0] for c in candidates]:
                    candidates.append((total, len(total)))
        if not candidates:
            break
        candidates.sort(key=lambda c: c[1])
        result.append(candidates.pop(0)[0])
    return result


# ── Helpers ──────────────────────────────────────────────────────────────────

def _adjacency(edges: List[Tuple[int, int]]) -> Dict[int, Set[int]]:
    g: Dict[int, Set[int]] = defaultdict(set)
    for a, b in edges:
        g[a].add(b); g[b].add(a)
    return dict(g)


def node_to_links_map(ip_links: List[IPLink]) -> Dict[int, List[int]]:
    """node_id → list of IP-link indices incident to that node."""
    m: Dict[int, List[int]] = defaultdict(list)
    for i, lk in enumerate(ip_links):
        m[lk.from_node].append(i)
        m[lk.to_node].append(i)
    return dict(m)


def link_key(a: int, b: int) -> str:
    """Canonical string key for an IP link (smaller id first)."""
    return f"{min(a, b)}-{max(a, b)}"


# ── Predefined Topologies ───────────────────────────────────────────────────

_TOPOLOGIES = {
    'small': {
        'ip_nodes': 6,
        'transit_optical': 2,
        'fibers': [
            (0,1),(0,7),(1,2),(1,6),(2,3),(2,6),(3,4),(4,5),(4,7),(5,6),(6,7),
        ],
        'demands': [
            (0,3,40),(0,5,30),(1,4,50),(1,5,25),(2,5,45),
            (3,5,35),(0,4,20),(1,3,55),(2,4,30),(0,2,40),
        ],
        'tx': 20,
    },
    'medium': {
        'ip_nodes': 10,
        'transit_optical': 4,
        'fibers': [
            (0,1),(0,2),(0,10),(1,2),(1,3),(1,10),(2,3),(2,4),(2,11),(3,4),
            (3,5),(3,11),(4,5),(4,6),(4,12),(5,6),(5,7),(5,12),(6,7),(6,8),
            (6,13),(7,8),(7,9),(7,13),(8,9),(8,10),(9,10),(10,11),(11,12),
            (12,13),(0,13),(9,11),
        ],
        'demands': [
            (0,5,45),(0,9,35),(1,6,50),(1,8,30),(2,7,40),(2,9,55),
            (3,8,25),(4,9,45),(0,7,35),(1,9,40),(2,6,30),(3,7,50),
            (4,8,25),(5,9,35),(0,4,20),
        ],
        'tx': 25,
    },
    'large': {
        'ip_nodes': 14,
        'transit_optical': 6,
        'fibers': [
            (0,1),(0,2),(0,14),(1,2),(1,3),(1,14),(2,3),(2,4),(2,15),(3,4),
            (3,5),(3,15),(4,5),(4,6),(4,16),(5,6),(5,7),(5,16),(6,7),(6,8),
            (6,17),(7,8),(7,9),(7,17),(8,9),(8,10),(8,18),(9,10),(9,11),
            (9,18),(10,11),(10,12),(10,19),(11,12),(11,13),(11,19),(12,13),
            (12,14),(13,14),(14,15),(15,16),(16,17),(17,18),(18,19),(0,19),(13,15),
        ],
        'demands': [
            (0,7,50),(0,13,40),(1,8,55),(1,12,35),(2,9,45),(2,13,60),
            (3,10,30),(4,11,50),(5,12,40),(6,13,35),(0,5,25),(1,6,45),
            (2,7,30),(3,8,40),(4,9,35),(5,10,50),(6,11,25),(7,12,45),
            (8,13,30),(0,10,20),
        ],
        'tx': 30,
    },
}


def create_network(name: str = 'small') -> NetworkData:
    """Build a NetworkData object for the given topology name."""
    cfg = _TOPOLOGIES[name]
    N = cfg['ip_nodes']
    params = GAParams(transceivers_per_node=cfg['tx'])

    # IP nodes
    ip_nodes = [IPNode(i, f"N{i}", cfg['tx']) for i in range(N)]

    # Fiber links
    fiber_links = [FiberLink(a, b, params.wavelength_capacity, params.spectrum_slots)
                   for a, b in cfg['fibers']]
    opt_adj = _adjacency(cfg['fibers'])

    # IP links (all N*(N-1)/2 pairs)
    ip_links = []
    for i in range(N):
        for j in range(i + 1, N):
            cpy = {k: set(v) for k, v in opt_adj.items()}
            paths = k_shortest_paths(cpy, i, j, params.k_paths)
            ip_links.append(IPLink(i, j, paths if paths else [[i, j]]))

    # Demands
    demands = [Demand(i, s, d, v) for i, (s, d, v) in enumerate(cfg['demands'])]

    # Demand paths (k-shortest IP paths)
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
