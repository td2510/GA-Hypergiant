"""
greedy_router.py — Deterministic greedy IP router.

Routes demands by descending volume, picking the first k-shortest
path with enough remaining capacity.  Used for feasibility checks.
"""

from typing import List, Dict

from eon_types import NetworkData, Chromosome
from network import link_key


class GreedyRouter:
    """Deterministic greedy IP-layer router."""

    def __init__(self, net: NetworkData):
        self.net = net

    def route(self, lp_genes: List[int]) -> Dict:
        """Route all demands greedily given a lightpath configuration.

        Returns dict with keys: success, routing_genes, link_loads, unroutable.
        """
        eff = self.net.params.lightpath_capacity * self.net.params.max_utilization
        remaining = {}
        for i, lk in enumerate(self.net.ip_links):
            remaining[link_key(lk.from_node, lk.to_node)] = lp_genes[i] * eff

        sorted_demands = sorted(
            enumerate(self.net.demands), key=lambda x: -x[1].volume
        )
        routing = [0] * len(self.net.demands)
        loads: Dict[str, Dict[str, float]] = {}
        unroutable = []

        for d_idx, demand in sorted_demands:
            best = -1
            for p in range(self.net.params.k_paths):
                if p >= len(self.net.demand_paths[d_idx]):
                    break
                path = self.net.demand_paths[d_idx][p]
                ok = True
                for k in range(len(path) - 1):
                    a, b = path[k], path[k + 1]
                    if remaining.get(link_key(a, b), 0) < demand.volume:
                        ok = False
                        break
                if ok:
                    best = p
                    break

            if best >= 0:
                routing[d_idx] = best
                path = self.net.demand_paths[d_idx][best]
                for k in range(len(path) - 1):
                    a, b = path[k], path[k + 1]
                    key = link_key(a, b)
                    remaining[key] -= demand.volume
                    if key not in loads:
                        loads[key] = {'fwd': 0.0, 'bwd': 0.0}
                    if a < b:
                        loads[key]['fwd'] += demand.volume
                    else:
                        loads[key]['bwd'] += demand.volume
            else:
                unroutable.append(d_idx)

        return {
            'success': len(unroutable) == 0,
            'routing_genes': routing,
            'link_loads': loads,
            'unroutable': unroutable,
        }

    def can_remove(self, lp_genes: List[int], link_idx: int) -> bool:
        """Check if removing one lightpath from link_idx still routes all demands."""
        if lp_genes[link_idx] <= 0:
            return False
        trial = list(lp_genes)
        trial[link_idx] -= 1
        return self.route(trial)['success']
