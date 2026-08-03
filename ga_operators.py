"""ga_operators.py — Stateless GA mutation and repair operators."""

import math
import random
from typing import Callable, Dict, List, Optional

from eon_types import Chromosome, NetworkData
from graph_utils import link_key


def _copy_chromosome(chromosome: Chromosome) -> Chromosome:
    return Chromosome(
        list(chromosome.routing_genes),
        list(chromosome.lightpath_genes),
    )


def mutate(
    chrom: Chromosome,
    *,
    evaluator,
    prev: Optional[Chromosome],
    fix_mbb: Callable[[Chromosome], Chromosome],
    fix_tx: Callable[[Chromosome], Chromosome],
    fix_cap: Callable[[Chromosome], Chromosome],
    remove_lp: Callable[[Chromosome], Chromosome],
    add_lp: Callable[[Chromosome], Chromosome],
    reroute: Callable[[Chromosome], Chromosome],
) -> Chromosome:
    ev = evaluator.evaluate(chrom, prev)
    if not ev.feasible:
        if ev.mbb_violations > 0 and prev:
            return fix_mbb(chrom)
        if ev.transceiver_violations > 0:
            return fix_tx(chrom)
        if ev.capacity_violations > 0:
            return fix_cap(chrom)
        return chrom
    roll = random.random()
    if roll < 0.5:
        return remove_lp(chrom)
    elif roll < 0.8:
        return add_lp(chrom)
    else:
        return reroute(chrom)


def fix_mbb(
    chrom: Chromosome,
    *,
    evaluator,
    prev: Optional[Chromosome],
    n2l: Dict[int, List[int]],
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    peaks = evaluator.get_mbb_peak(candidate, prev)
    if not peaks:
        return candidate
    peaks.sort(key=lambda x: -x['overflow'])
    worst = peaks[0]
    links = n2l.get(worst['node_id'], [])
    increasing = [i for i in links
                  if candidate.lightpath_genes[i] > (prev.lightpath_genes[i] or 0)]
    increasing.sort(key=lambda i: candidate.lightpath_genes[i] - (prev.lightpath_genes[i] or 0),
                    reverse=True)
    if increasing:
        i = increasing[0]
        candidate.lightpath_genes[i] = max(prev.lightpath_genes[i],
                                           candidate.lightpath_genes[i] - 1)
    else:
        reducible = [i for i in links if candidate.lightpath_genes[i] > 0]
        if reducible:
            reducible.sort(key=lambda i: -candidate.lightpath_genes[i])
            candidate.lightpath_genes[reducible[0]] -= 1
    return candidate


def fix_tx(
    chrom: Chromosome,
    *,
    evaluator,
    n2l: Dict[int, List[int]],
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    overflows = evaluator.get_tx_overflows(candidate.lightpath_genes)
    if not overflows:
        return candidate
    overflows.sort(key=lambda x: -x['overflow'])
    worst = overflows[0]
    links = n2l.get(worst['node_id'], [])
    top = sorted([i for i in links if candidate.lightpath_genes[i] > 0],
                 key=lambda i: -candidate.lightpath_genes[i])
    if top:
        candidate.lightpath_genes[top[0]] = max(0, candidate.lightpath_genes[top[0]] - 1)
    return candidate


def fix_cap(
    chrom: Chromosome,
    *,
    evaluator,
    net: NetworkData,
    n2l: Dict[int, List[int]],
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    violations = evaluator.get_capacity_violations(candidate)
    if not violations:
        return candidate
    violations.sort(key=lambda x: -x['deficit'])
    eff = net.params.lightpath_capacity * net.params.max_utilization
    for v in violations:
        lk = net.ip_links[v['link_index']]
        need = math.ceil(v['load'] / eff)
        fl = n2l.get(lk.from_node, [])
        tl = n2l.get(lk.to_node, [])
        fu = sum(candidate.lightpath_genes[i] for i in fl)
        tu = sum(candidate.lightpath_genes[i] for i in tl)
        f_lim = net.ip_nodes[lk.from_node].transceivers
        t_lim = net.ip_nodes[lk.to_node].transceivers
        add = min(need - candidate.lightpath_genes[v['link_index']],
                  f_lim - fu, t_lim - tu)
        if add > 0:
            candidate.lightpath_genes[v['link_index']] += add
    return candidate


def remove_lp(
    chrom: Chromosome,
    *,
    evaluator,
    net: NetworkData,
    prev: Optional[Chromosome],
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    spare = evaluator.get_spare_links(candidate)
    if not spare:
        nz = [(i, v) for i, v in enumerate(candidate.lightpath_genes) if v > 0]
        if not nz:
            return candidate
        selected_link_index, _ = random.choice(nz)
        if prev:
            old = prev.lightpath_genes[selected_link_index] or 0
            if (candidate.lightpath_genes[selected_link_index] <= old
                    and random.random() < 0.7):
                return candidate
        eff = net.params.lightpath_capacity * net.params.max_utilization
        loads = evaluator.compute_directional_loads(candidate.routing_genes)
        lk = net.ip_links[selected_link_index]
        key = link_key(lk.from_node, lk.to_node)
        ld = loads.get(key, {'fwd': 0, 'bwd': 0})
        if ((candidate.lightpath_genes[selected_link_index] - 1) * eff
                >= max(ld['fwd'], ld['bwd'])):
            candidate.lightpath_genes[selected_link_index] -= 1
        return candidate

    # Sort by MBB impact or spare
    if prev:
        spare.sort(key=lambda x: candidate.lightpath_genes[x['link_index']]
                   - (prev.lightpath_genes[x['link_index']] or 0),
                   reverse=True)
    else:
        spare.sort(key=lambda x: -x['spare'])
    top = spare[:min(3, len(spare))]
    chosen = random.choice(top)
    if candidate.lightpath_genes[chosen['link_index']] > 0:
        candidate.lightpath_genes[chosen['link_index']] -= 1
    return candidate


def add_lp(
    chrom: Chromosome,
    *,
    net: NetworkData,
    prev: Optional[Chromosome],
    n2l: Dict[int, List[int]],
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    idx = random.randint(0, len(candidate.lightpath_genes) - 1)
    lk = net.ip_links[idx]
    fu = sum(candidate.lightpath_genes[i] for i in n2l.get(lk.from_node, []))
    tu = sum(candidate.lightpath_genes[i] for i in n2l.get(lk.to_node, []))
    f_lim = net.ip_nodes[lk.from_node].transceivers
    t_lim = net.ip_nodes[lk.to_node].transceivers
    if fu < f_lim and tu < t_lim:
        if prev:
            old = prev.lightpath_genes[idx] or 0
            new = candidate.lightpath_genes[idx] + 1
            if new > old:
                mp_f = fu + (new - max(candidate.lightpath_genes[idx], old))
                mp_t = tu + (new - max(candidate.lightpath_genes[idx], old))
                if mp_f > f_lim or mp_t > t_lim:
                    return candidate
        candidate.lightpath_genes[idx] += 1
    return candidate


def reroute(
    chrom: Chromosome,
    *,
    evaluator,
    net: NetworkData,
) -> Chromosome:
    candidate = _copy_chromosome(chrom)
    d = random.randint(0, len(candidate.routing_genes) - 1)
    alts = [p for p in range(net.params.k_paths) if p != candidate.routing_genes[d]]
    if alts:
        candidate.routing_genes[d] = random.choice(alts)
        generous = evaluator.compute_fmlc(candidate.routing_genes)
        for i in range(len(generous)):
            candidate.lightpath_genes[i] = max(candidate.lightpath_genes[i], generous[i])
    return candidate
