"""
temporal.py — Multi-timestep temporal optimization with MBB.

Implements Eq. 9a-9c from the research paper:
  9a: Minimize combined fitness across all timesteps
  9b: Track reconfigurations between timesteps
  9c: Limit reconfigurations to ρ × |E_IP| per transition

Supports hard and soft reconfiguration constraints, and automatic
MBB (Make-Before-Break) transition analysis.
"""

import random
import time as _time
from dataclasses import replace
from typing import List, Dict, Optional

from eon_types import (
    NetworkData, Chromosome, GAConfig, TimestepResult, Demand,
)
from ga_engine import GAEngine
from evaluator import Evaluator


def run_temporal(
    network: NetworkData,
    num_timesteps: int = 3,
    demand_variation: float = 0.3,
    reconfig_penalty_weight: float = 5.0,
    max_reconfig_fraction: float = 0.5,
    hard_constraint: bool = False,
    ga_config: Optional[GAConfig] = None,
    seed: int = 42,
) -> Dict:
    """Run a multi-timestep GA optimization.

    Returns a dict with keys:
        results      — list of TimestepResult
        combined_fitness — sum of fitness + reconfig penalties
        total_reconfigs — total link reconfigurations
        duration_ms   — wall-clock time in ms
    """
    cfg = ga_config or GAConfig()
    random.seed(seed)

    timestep_demands = _generate_timestep_demands(network, num_timesteps, demand_variation)

    results: List[TimestepResult] = []
    prev_chrom: Optional[Chromosome] = None
    combined_fitness = 0.0
    total_reconfigs = 0
    t0 = _time.time()

    for t in range(num_timesteps):
        ts_net = _make_timestep_network(network, timestep_demands[t])

        engine = GAEngine(ts_net, cfg, prev_chromosome=prev_chrom)
        state = engine.run()

        chrom = state.best_chromosome
        ev = state.best_evaluation

        reconfig_count = _count_reconfigs(prev_chrom, chrom)

        # Hard constraint: reject if too many reconfigs
        max_reconfig = int(max_reconfig_fraction * len(ts_net.ip_links))
        reconfig_penalty = reconfig_count * reconfig_penalty_weight

        hard_fallback = False
        if reconfig_count > max_reconfig and hard_constraint and prev_chrom:
            chrom = prev_chrom
            ev = Evaluator(ts_net, cfg).evaluate(prev_chrom)
            reconfig_count = 0
            reconfig_penalty = 0.0
            hard_fallback = True

        # MBB transition check
        mbb_feasible = True
        mbb_peak: Dict[int, int] = {}
        if prev_chrom and chrom and ev:
            overflows = (
                ev.transceiver_overflow if hard_fallback else ev.mbb_overflow
            )
            violations = (
                ev.transceiver_violations if hard_fallback else ev.mbb_violations
            )
            mbb_feasible = (violations == 0)
            for node_id in overflows:
                mbb_peak[node_id] = ev.mbb_peak_usage[node_id]
            for node_id, peak in ev.mbb_peak_usage.items():
                if node_id not in mbb_peak:
                    mbb_peak[node_id] = peak

        fitness = ev.fitness if ev else 0.0
        combined_fitness += fitness + reconfig_penalty
        total_reconfigs += reconfig_count

        results.append(TimestepResult(
            timestep=t, fitness=fitness,
            lightpaths=ev.total_lightpaths if ev else 0,
            feasible=ev.feasible if ev else False,
            mbb_feasible=mbb_feasible,
            mbb_peak_usage=mbb_peak,
            reconfig_count=reconfig_count,
            reconfig_penalty=reconfig_penalty,
            chromosome=chrom, evaluation=ev,
        ))
        prev_chrom = chrom

    return {
        'results': results,
        'combined_fitness': combined_fitness,
        'total_reconfigs': total_reconfigs,
        'duration_ms': (_time.time() - t0) * 1000,
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

def _generate_timestep_demands(net, num_ts, variation):
    all_demands = []
    for _ in range(num_ts):
        varied = []
        for d in net.demands:
            v = d.volume * (1 + variation * (2 * random.random() - 1))
            varied.append(Demand(d.id, d.source, d.destination, v))
        all_demands.append(varied)
    return all_demands


def _make_timestep_network(net, demands):
    return replace(net, demands=demands)


def _count_reconfigs(prev: Optional[Chromosome], curr: Optional[Chromosome]) -> int:
    """Count IP links whose lightpath count changed."""
    if not prev or not curr:
        return 0
    return sum(1 for i in range(len(curr.lightpath_genes))
               if curr.lightpath_genes[i] != prev.lightpath_genes[i])
