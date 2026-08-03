"""Graph and link helpers for EON network construction and evaluation."""

from collections import defaultdict
from typing import Dict, Set, List, Tuple, Optional

from eon_types import IPLink


# ── K-Shortest Paths (Yen's algorithm, hop-count) ──────────────────────────

def _bfs_shortest(adj: Dict[int, Set[int]], src: int, dst: int) -> Optional[List[int]]:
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


def all_pair_paths(node_count: int, adjacency: Dict[int, Set[int]],
                   path_count: int):
    """Return ordered (source, destination, paths) records for all node pairs."""
    records = []
    for i in range(node_count):
        for j in range(i + 1, node_count):
            cpy = {k: set(v) for k, v in adjacency.items()}
            paths = k_shortest_paths(cpy, i, j, path_count)
            if not paths:
                paths = [[i, j]]
            records.append((i, j, paths))
    return records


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
