"""
evaluator.py — NumPy-vectorized fitness evaluation with MBB support.

Fitness = α · totalLightpaths + β · latencyCost
        + w_tx · Σ overflow^1.5          (transceiver penalty)
        + w_cap · Σ deficit^1.5          (capacity penalty)
        + w_spec · failures · 10         (spectrum penalty)
        + w_mbb · Σ mbb_overflow^1.5     (MBB transition penalty)

All hot-path computations use pre-built NumPy arrays for ~80× speedup
over the pure-Python version.  The public API is identical to the old
evaluator, so ga_engine.py and other consumers work without changes.
"""

import math
from typing import Dict, List, Optional

import numpy as np

from eon_types import (
    NetworkData, Chromosome, EvaluationResult, GAConfig,
)
from network import node_to_links_map, link_key


class Evaluator:
    """Evaluates chromosomes for the EON cross-layer problem.

    Pre-computes NumPy arrays at construction time so that evaluate()
    runs entirely with vectorized operations (~0.2-0.5 s for large
    networks vs. ~16 s with pure Python).
    """

    def __init__(self, network: NetworkData, config: Optional[GAConfig] = None):
        self.net = network
        self.n2l = node_to_links_map(network.ip_links)
        c = config or GAConfig()
        self.w_tx   = c.penalty_weight_tx
        self.w_cap  = c.penalty_weight_cap
        self.w_spec = c.penalty_weight_spec
        self.w_mbb  = c.penalty_weight_mbb
        self.alpha  = c.alpha
        self.beta   = c.beta

        params = network.params
        self.eff_capacity = params.lightpath_capacity * params.max_utilization
        self.guardband = params.guardband

        D = len(network.demands)
        K = params.k_paths
        L = len(network.ip_links)
        N = len(network.ip_nodes)
        self.D = D
        self.K = K
        self.L = L
        self.N = N

        # ── Pre-compute NumPy arrays ────────────────────────────────────────

        # Demand volumes
        self.demand_volumes = np.array(
            [d.volume for d in network.demands], dtype=np.float64
        )

        # Node transceiver limits
        self.node_tx_limits = np.array(
            [n.transceivers for n in network.ip_nodes], dtype=np.float64
        )

        # For each demand d, path p: which IP links carry traffic and in
        # which direction.  path_link_fwd[d,p,l] = volume[d] if demand d
        # uses link l in the forward direction on path p (similarly bwd).
        self.path_link_fwd = np.zeros((D, K, L), dtype=np.float64)
        self.path_link_bwd = np.zeros((D, K, L), dtype=np.float64)

        # Path hop counts for latency calculation
        self.path_hops = np.zeros((D, K), dtype=np.float64)

        # Build link_key → index map
        self._link_key_to_idx: Dict[str, int] = {}
        self.link_keys: List[str] = []
        for i, lk in enumerate(network.ip_links):
            key = link_key(lk.from_node, lk.to_node)
            self._link_key_to_idx[key] = i
            self.link_keys.append(key)

        # Populate path_link_fwd/bwd and path_hops
        for d in range(D):
            paths_d = network.demand_paths[d]
            vol = network.demands[d].volume
            for p in range(K):
                # Pad with last path if fewer than K paths available
                path = paths_d[p] if p < len(paths_d) else paths_d[-1]
                self.path_hops[d, p] = len(path) - 1
                for k in range(len(path) - 1):
                    a, b = path[k], path[k + 1]
                    key = link_key(a, b)
                    l = self._link_key_to_idx[key]
                    if a < b:
                        self.path_link_fwd[d, p, l] += vol
                    else:
                        self.path_link_bwd[d, p, l] += vol

        # Node-to-link incidence matrix: node_link_inc[n, l] = 1
        # if link l is incident to node n (used for transceiver counting)
        self.node_link_inc = np.zeros((N, L), dtype=np.float64)
        for i, lk in enumerate(network.ip_links):
            self.node_link_inc[lk.from_node, i] = 1.0
            self.node_link_inc[lk.to_node, i] = 1.0

        # Link minimum spectrum: minimum spectrum slots across fibers
        # in each link's primary (first) optical path
        self.link_min_spectrum = np.full(L, float(params.spectrum_slots),
                                         dtype=np.float64)
        for i, lk in enumerate(network.ip_links):
            if not lk.optical_paths:
                continue
            opath = lk.optical_paths[0]
            min_avail = params.spectrum_slots
            for j in range(len(opath) - 1):
                for fl in network.fiber_links:
                    if {fl.from_node, fl.to_node} == {opath[j], opath[j + 1]}:
                        min_avail = min(min_avail, fl.spectrum_slots)
            self.link_min_spectrum[i] = min_avail

    # ── Public API ──────────────────────────────────────────────────────────

    def evaluate(self, chrom: Chromosome,
                 prev: Optional[Chromosome] = None) -> EvaluationResult:
        """Evaluate a chromosome.  Pass *prev* for MBB transition check."""
        routing = np.array(chrom.routing_genes, dtype=np.intp)   # (D,)
        lp = np.array(chrom.lightpath_genes, dtype=np.float64)   # (L,)
        d_idx = np.arange(self.D)

        # ── Directional loads (vectorized fancy indexing) ───────────────────
        fwd_loads = np.sum(self.path_link_fwd[d_idx, routing], axis=0)  # (L,)
        bwd_loads = np.sum(self.path_link_bwd[d_idx, routing], axis=0)  # (L,)
        max_loads = np.maximum(fwd_loads, bwd_loads)

        # ── Capacity check ─────────────────────────────────────────────────
        capacities = lp * self.eff_capacity
        deficits = np.maximum(0.0, max_loads - capacities)
        cap_violations = int(np.sum(deficits > 0))
        p_cap = float(np.sum(deficits ** 1.5))

        # ── Transceiver check (matrix-vector multiply) ─────────────────────
        usage = self.node_link_inc @ lp                              # (N,)
        overflows = np.maximum(0.0, usage - self.node_tx_limits)
        tx_violations = int(np.sum(overflows > 0))
        p_tx = float(np.sum(overflows ** 1.5))

        # ── Spectrum check ─────────────────────────────────────────────────
        active = lp > 0
        slots_needed = lp * (1 + self.guardband)
        spec_failures = int(np.sum(active & (slots_needed > self.link_min_spectrum)))
        p_spec = float(spec_failures * 10)

        # ── Latency ────────────────────────────────────────────────────────
        total_lp = int(np.sum(lp))
        latency = float(np.sum(
            self.demand_volumes * self.path_hops[d_idx, routing]
        ))

        # ── MBB check ──────────────────────────────────────────────────────
        if prev is not None:
            prev_lp = np.array(prev.lightpath_genes, dtype=np.float64)
            peak_per_link = np.maximum(prev_lp, lp)
            peak_usage = self.node_link_inc @ peak_per_link          # (N,)
            mbb_overflows = np.maximum(0.0, peak_usage - self.node_tx_limits)
            mbb_violations = int(np.sum(mbb_overflows > 0))
            p_mbb = float(np.sum(mbb_overflows ** 1.5))
        else:
            mbb_violations = 0
            p_mbb = 0.0
            peak_usage = usage  # not really "peak", just for dict building
            mbb_overflows = np.zeros(self.N, dtype=np.float64)

        # ── Fitness ────────────────────────────────────────────────────────
        fitness = (self.alpha * total_lp
                   + self.beta * latency
                   + self.w_tx * p_tx
                   + self.w_cap * p_cap
                   + self.w_spec * p_spec
                   + self.w_mbb * p_mbb)

        feasible = (tx_violations == 0
                    and cap_violations == 0
                    and spec_failures == 0
                    and mbb_violations == 0)

        # ── Build result dicts for API compatibility ───────────────────────
        link_loads = self._loads_to_dict(fwd_loads, bwd_loads)

        tx_usage_dict: Dict[int, int] = {}
        tx_overflow_dict: Dict[int, int] = {}
        for i, nd in enumerate(self.net.ip_nodes):
            u = int(usage[i])
            tx_usage_dict[nd.id] = u
            if overflows[i] > 0:
                tx_overflow_dict[nd.id] = int(overflows[i])

        mbb_overflow_dict: Dict[int, int] = {}
        mbb_peak_dict: Dict[int, int] = {}
        if prev is not None:
            for i, nd in enumerate(self.net.ip_nodes):
                pk = int(peak_usage[i])
                mbb_peak_dict[nd.id] = pk
                if mbb_overflows[i] > 0:
                    mbb_overflow_dict[nd.id] = int(mbb_overflows[i])
        else:
            # No MBB context — peak == current usage
            for i, nd in enumerate(self.net.ip_nodes):
                mbb_peak_dict[nd.id] = int(usage[i])

        return EvaluationResult(
            fitness=fitness, total_lightpaths=total_lp, latency_cost=latency,
            transceiver_penalty=p_tx, capacity_penalty=p_cap,
            spectrum_penalty=p_spec, mbb_penalty=p_mbb,
            transceiver_usage=tx_usage_dict,
            transceiver_overflow=tx_overflow_dict,
            mbb_overflow=mbb_overflow_dict,
            mbb_peak_usage=mbb_peak_dict,
            link_loads=link_loads, feasible=feasible,
            capacity_violations=cap_violations,
            transceiver_violations=tx_violations,
            mbb_violations=mbb_violations,
        )

    # ── Directional loads (public + private for compatibility) ─────────────

    def compute_directional_loads(self, routing: List[int]) -> Dict:
        """Compute directional link loads for a given routing.

        Returns dict format: {'0-1': {'fwd': 30.0, 'bwd': 0.0}, ...}
        """
        return self._directional_loads(routing)

    def _directional_loads(self, routing: List[int]) -> Dict:
        """Same as compute_directional_loads (kept for backward compat)."""
        routing_arr = np.array(routing, dtype=np.intp)
        d_idx = np.arange(len(routing))
        fwd_loads = np.sum(self.path_link_fwd[d_idx, routing_arr], axis=0)
        bwd_loads = np.sum(self.path_link_bwd[d_idx, routing_arr], axis=0)
        return self._loads_to_dict(fwd_loads, bwd_loads)

    # ── Initialization helpers ─────────────────────────────────────────────

    def compute_generous_lightpaths(self, routing: List[int]) -> List[int]:
        """Generous allocation: ceil(load / eff_cap), capped by transceivers."""
        loads = self._directional_loads(routing)
        eff = self.eff_capacity
        needed = []
        for i, lk in enumerate(self.net.ip_links):
            key = link_key(lk.from_node, lk.to_node)
            ld = loads.get(key, {'fwd': 0, 'bwd': 0})
            mx = max(ld['fwd'], ld['bwd'])
            needed.append(math.ceil(mx / eff) if mx > 0 else 0)

        avail = {n.id: n.transceivers for n in self.net.ip_nodes}
        genes = [0] * len(self.net.ip_links)
        order = sorted(range(len(needed)), key=lambda i: -needed[i])
        for i in order:
            if needed[i] == 0:
                continue
            lk = self.net.ip_links[i]
            mx = min(needed[i], avail.get(lk.from_node, 0),
                     avail.get(lk.to_node, 0))
            genes[i] = max(0, mx)
            avail[lk.from_node] -= genes[i]
            avail[lk.to_node]   -= genes[i]
        return genes

    def compute_fmlc(self, routing: List[int]) -> List[int]:
        """FMLC: inflate from zero with shuffled link order & TX tracking."""
        import random
        loads = self._directional_loads(routing)
        eff = self.eff_capacity
        needed = []
        for i, lk in enumerate(self.net.ip_links):
            key = link_key(lk.from_node, lk.to_node)
            ld = loads.get(key, {'fwd': 0, 'bwd': 0})
            mx = max(ld['fwd'], ld['bwd'])
            needed.append(math.ceil(mx / eff) if mx > 0 else 0)

        genes = [0] * len(self.net.ip_links)
        avail = {n.id: n.transceivers for n in self.net.ip_nodes}
        order = list(range(len(self.net.ip_links)))
        random.shuffle(order)

        changed = True
        while changed:
            changed = False
            for i in order:
                if genes[i] >= needed[i]:
                    continue
                lk = self.net.ip_links[i]
                if (avail.get(lk.from_node, 0) > 0
                        and avail.get(lk.to_node, 0) > 0):
                    genes[i] += 1
                    avail[lk.from_node] -= 1
                    avail[lk.to_node]   -= 1
                    changed = True
        return genes

    # ── Diagnostic helpers ─────────────────────────────────────────────────

    def get_tx_overflows(self, lp: List[int]) -> List[Dict]:
        """Return list of {node_id, used, limit, overflow} for overflowing nodes."""
        lp_arr = np.array(lp, dtype=np.float64)
        usage = self.node_link_inc @ lp_arr
        out = []
        for i, nd in enumerate(self.net.ip_nodes):
            u = int(usage[i])
            if u > nd.transceivers:
                out.append({'node_id': nd.id, 'used': u,
                            'limit': nd.transceivers, 'overflow': u - nd.transceivers})
        return out

    def get_mbb_peak(self, chrom: Chromosome, prev: Chromosome) -> List[Dict]:
        """MBB peak transceiver usage per node during transition."""
        lp = np.array(chrom.lightpath_genes, dtype=np.float64)
        prev_lp = np.array(prev.lightpath_genes, dtype=np.float64)
        peak_per_link = np.maximum(prev_lp, lp)
        peak_usage = self.node_link_inc @ peak_per_link
        out = []
        for i, nd in enumerate(self.net.ip_nodes):
            pk = int(peak_usage[i])
            if pk > nd.transceivers:
                out.append({'node_id': nd.id, 'peak': pk,
                            'limit': nd.transceivers, 'overflow': pk - nd.transceivers})
        return out

    def get_capacity_violations(self, chrom: Chromosome) -> List[Dict]:
        """Return list of dicts for links whose load exceeds capacity."""
        routing = np.array(chrom.routing_genes, dtype=np.intp)
        lp = np.array(chrom.lightpath_genes, dtype=np.float64)
        d_idx = np.arange(self.D)

        fwd_loads = np.sum(self.path_link_fwd[d_idx, routing], axis=0)
        bwd_loads = np.sum(self.path_link_bwd[d_idx, routing], axis=0)
        max_loads = np.maximum(fwd_loads, bwd_loads)
        capacities = lp * self.eff_capacity

        out = []
        for i in range(self.L):
            deficit = max_loads[i] - capacities[i]
            if deficit > 0:
                out.append({
                    'link_index': i,
                    'load': float(max_loads[i]),
                    'capacity': float(capacities[i]),
                    'deficit': float(deficit),
                })
        return out

    def get_spare_links(self, chrom: Chromosome) -> List[Dict]:
        """Return list of dicts for links with spare capacity."""
        routing = np.array(chrom.routing_genes, dtype=np.intp)
        lp = np.array(chrom.lightpath_genes, dtype=np.float64)
        d_idx = np.arange(self.D)

        fwd_loads = np.sum(self.path_link_fwd[d_idx, routing], axis=0)
        bwd_loads = np.sum(self.path_link_bwd[d_idx, routing], axis=0)
        max_loads = np.maximum(fwd_loads, bwd_loads)
        capacities = lp * self.eff_capacity

        out = []
        for i in range(self.L):
            if lp[i] <= 0:
                continue
            spare = capacities[i] - max_loads[i]
            if spare > 0:
                out.append({
                    'link_index': i,
                    'load': float(max_loads[i]),
                    'capacity': float(capacities[i]),
                    'spare': float(spare),
                })
        return out

    # ── Private helpers ─────────────────────────────────────────────────────

    def _loads_to_dict(self, fwd_loads: np.ndarray,
                       bwd_loads: np.ndarray) -> Dict:
        """Convert numpy load arrays to the legacy dict-of-dicts format."""
        loads: Dict[str, Dict[str, float]] = {}
        for i in range(self.L):
            f, b = float(fwd_loads[i]), float(bwd_loads[i])
            if f > 0 or b > 0:
                loads[self.link_keys[i]] = {'fwd': f, 'bwd': b}
        return loads
