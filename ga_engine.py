"""
ga_engine.py — Genetic Algorithm engine with MBB support.

Key design choices (from research paper + implementation):
  - Two-part chromosome: routing genes + lightpath genes
  - Fitness: α·LPs + β·latency + penalties (TX, cap, spectrum, MBB)
  - Tournament selection (size=3)
  - Uniform crossover on lightpaths + two-point on routing
  - Mutation: 50% remove / 30% add / 20% reroute (when feasible)
  - MBB-aware initialization: 30% seeded from previous solution
"""

import random
import math
from typing import Optional, List

from eon_types import (
    NetworkData, Chromosome, EvaluationResult, GAConfig,
    GenerationRecord, GAResult,
)
from evaluator import Evaluator
from greedy_router import GreedyRouter
from network import node_to_links_map, link_key


class GAEngine:
    """Genetic Algorithm for EON cross-layer optimization."""

    def __init__(self, network: NetworkData,
                 config: Optional[GAConfig] = None,
                 prev_chromosome: Optional[Chromosome] = None):
        self.net = network
        self.cfg = config or GAConfig()
        self.evaluator = Evaluator(network, self.cfg)
        self.router = GreedyRouter(network)
        self.n2l = node_to_links_map(network.ip_links)
        self.prev = prev_chromosome       # for MBB transition awareness

    # ── Public API ──────────────────────────────────────────────────────────

    def run(self) -> GAResult:
        """Execute the full GA and return the result."""
        import time as _time
        cfg = self.cfg
        population = self._init_population()
        best_fitness = math.inf
        best_chrom = None
        best_eval = None
        history: List[GenerationRecord] = []
        last_improvement = 0
        prev_best = math.inf
        converged = False
        stopped_reason = ""
        _total_cpu = 0.0

        for gen in range(cfg.max_generations):
            _t0 = _time.perf_counter()
            # Evaluate
            scored = [(c, self.evaluator.evaluate(c, self.prev)) for c in population]
            scored.sort(key=lambda x: x[1].fitness)
            _total_cpu += _time.perf_counter() - _t0

            # Track best
            if scored[0][1].fitness < best_fitness:
                best_fitness = scored[0][1].fitness
                best_chrom = Chromosome(list(scored[0][0].routing_genes),
                                        list(scored[0][0].lightpath_genes))
                best_eval = scored[0][1]

            # Convergence check
            improvement = prev_best - scored[0][1].fitness
            if improvement > cfg.convergence_threshold:
                last_improvement = gen
            prev_best = scored[0][1].fitness
            if gen - last_improvement >= cfg.convergence_window and gen > cfg.convergence_window:
                converged = True
                stopped_reason = f"Converged (no improvement for {cfg.convergence_window} gens)"
                self._record(gen, scored, best_fitness, history)
                break

            self._record(gen, scored, best_fitness, history)

            # Next generation
            _t1 = _time.perf_counter()
            population = self._next_generation(scored)
            _total_cpu += _time.perf_counter() - _t1

        if not stopped_reason:
            stopped_reason = f"Completed {cfg.max_generations} generations"

        print(f"  [TIMING] Pure CPU time: {_total_cpu:.2f}s")

        return GAResult(
            best_fitness=best_fitness,
            best_chromosome=best_chrom,
            best_evaluation=best_eval,
            history=history,
            generation=gen,
            converged=converged,
            stopped_reason=stopped_reason,
        )

    # ── Initialization ─────────────────────────────────────────────────────

    def _init_population(self) -> List[Chromosome]:
        pop: List[Chromosome] = []
        if self.prev:
            # MBB mode: seed from previous solution
            pop.append(Chromosome(list(self.prev.routing_genes),
                                  list(self.prev.lightpath_genes)))
            for _ in range(int(self.cfg.population_size * 0.3)):
                pop.append(self._near_previous(self.prev))
            while len(pop) < self.cfg.population_size:
                r = [random.randint(0, self.net.params.k_paths - 1)
                     for _ in self.net.demands]
                pop.append(Chromosome(r, self.evaluator.compute_fmlc(r)))
        else:
            for _ in range(self.cfg.population_size):
                r = [random.randint(0, self.net.params.k_paths - 1)
                     for _ in self.net.demands]
                pop.append(Chromosome(r, self.evaluator.compute_generous_lightpaths(r)))
        return pop

    def _near_previous(self, prev: Chromosome) -> Chromosome:
        """Small perturbation of previous solution (keeps MBB cost low)."""
        r = list(prev.routing_genes)
        lp = list(prev.lightpath_genes)
        # Change 1-2 routing genes
        for _ in range(1 + random.randint(0, 1)):
            d = random.randint(0, len(r) - 1)
            alts = [p for p in range(self.net.params.k_paths) if p != r[d]]
            if alts:
                r[d] = random.choice(alts)
        # Recompute lightpaths, cap at prev+1 per link (MBB-safe)
        generous = self.evaluator.compute_fmlc(r)
        for i in range(len(lp)):
            lp[i] = min(generous[i], (prev.lightpath_genes[i] or 0) + 1)
        return Chromosome(r, lp)

    # ── Selection ───────────────────────────────────────────────────────────

    def _select(self, scored):
        t = min(self.cfg.tournament_size, len(scored))
        picks = random.sample(scored, t)
        return min(picks, key=lambda x: x[1].fitness)[0]

    # ── Crossover ───────────────────────────────────────────────────────────

    def _crossover(self, p1: Chromosome, p2: Chromosome):
        D, L = len(p1.routing_genes), len(p1.lightpath_genes)
        # Uniform on lightpaths
        lp1 = [p1.lightpath_genes[i] if random.random() < 0.5
               else p2.lightpath_genes[i] for i in range(L)]
        lp2 = [p2.lightpath_genes[i] if random.random() < 0.5
               else p1.lightpath_genes[i] for i in range(L)]
        # Two-point on routing
        r1, r2 = list(p1.routing_genes), list(p2.routing_genes)
        a, b = sorted(random.sample(range(D), 2))
        for i in range(a, b + 1):
            r1[i], r2[i] = p2.routing_genes[i], p1.routing_genes[i]
        return Chromosome(r1, lp1), Chromosome(r2, lp2)

    # ── Mutation ────────────────────────────────────────────────────────────

    def _mutate(self, chrom: Chromosome) -> Chromosome:
        ev = self.evaluator.evaluate(chrom, self.prev)
        if not ev.feasible:
            # Fix worst violation
            if ev.mbb_violations > 0 and self.prev:
                return self._fix_mbb(chrom, ev)
            if ev.transceiver_violations > 0:
                return self._fix_tx(chrom)
            if ev.capacity_violations > 0:
                return self._fix_cap(chrom)
            return chrom
        # Feasible → optimize
        roll = random.random()
        if roll < 0.5:
            return self._remove_lp(chrom)
        elif roll < 0.8:
            return self._add_lp(chrom)
        else:
            return self._reroute(chrom)

    def _fix_mbb(self, chrom, ev):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        peaks = self.evaluator.get_mbb_peak(nc, self.prev)
        if not peaks:
            return nc
        peaks.sort(key=lambda x: -x['overflow'])
        worst = peaks[0]
        links = self.n2l.get(worst['node_id'], [])
        increasing = [i for i in links
                      if nc.lightpath_genes[i] > (self.prev.lightpath_genes[i] or 0)]
        increasing.sort(key=lambda i: nc.lightpath_genes[i] - (self.prev.lightpath_genes[i] or 0),
                        reverse=True)
        if increasing:
            i = increasing[0]
            nc.lightpath_genes[i] = max(self.prev.lightpath_genes[i],
                                         nc.lightpath_genes[i] - 1)
        else:
            reducible = [i for i in links if nc.lightpath_genes[i] > 0]
            if reducible:
                reducible.sort(key=lambda i: -nc.lightpath_genes[i])
                nc.lightpath_genes[reducible[0]] -= 1
        return nc

    def _fix_tx(self, chrom):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        overflows = self.evaluator.get_tx_overflows(nc.lightpath_genes)
        if not overflows:
            return nc
        overflows.sort(key=lambda x: -x['overflow'])
        worst = overflows[0]
        links = self.n2l.get(worst['node_id'], [])
        top = sorted([i for i in links if nc.lightpath_genes[i] > 0],
                     key=lambda i: -nc.lightpath_genes[i])
        if top:
            nc.lightpath_genes[top[0]] = max(0, nc.lightpath_genes[top[0]] - 1)
        return nc

    def _fix_cap(self, chrom):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        violations = self.evaluator.get_capacity_violations(nc)
        if not violations:
            return nc
        violations.sort(key=lambda x: -x['deficit'])
        eff = self.net.params.lightpath_capacity * self.net.params.max_utilization
        for v in violations:
            lk = self.net.ip_links[v['link_index']]
            need = math.ceil(v['load'] / eff)
            fl = self.n2l.get(lk.from_node, [])
            tl = self.n2l.get(lk.to_node, [])
            fu = sum(nc.lightpath_genes[i] for i in fl)
            tu = sum(nc.lightpath_genes[i] for i in tl)
            f_lim = self.net.ip_nodes[lk.from_node].transceivers
            t_lim = self.net.ip_nodes[lk.to_node].transceivers
            add = min(need - nc.lightpath_genes[v['link_index']],
                      f_lim - fu, t_lim - tu)
            if add > 0:
                nc.lightpath_genes[v['link_index']] += add
        return nc

    def _remove_lp(self, chrom):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        spare = self.evaluator.get_spare_links(nc)
        if not spare:
            nz = [(i, v) for i, v in enumerate(nc.lightpath_genes) if v > 0]
            if not nz:
                return nc
            pick_i, pick_v = random.choice(nz)
            if self.prev:
                old = self.prev.lightpath_genes[pick_i] or 0
                if nc.lightpath_genes[pick_i] <= old and random.random() < 0.7:
                    return nc
            eff = self.net.params.lightpath_capacity * self.net.params.max_utilization
            loads = self.evaluator.compute_directional_loads(nc.routing_genes)
            lk = self.net.ip_links[pick_i]
            key = link_key(lk.from_node, lk.to_node)
            ld = loads.get(key, {'fwd': 0, 'bwd': 0})
            if (nc.lightpath_genes[pick_i] - 1) * eff >= max(ld['fwd'], ld['bwd']):
                nc.lightpath_genes[pick_i] -= 1
            return nc

        # Sort by MBB impact or spare
        if self.prev:
            spare.sort(key=lambda x: nc.lightpath_genes[x['link_index']]
                       - (self.prev.lightpath_genes[x['link_index']] or 0),
                       reverse=True)
        else:
            spare.sort(key=lambda x: -x['spare'])
        top = spare[:min(3, len(spare))]
        chosen = random.choice(top)
        if nc.lightpath_genes[chosen['link_index']] > 0:
            nc.lightpath_genes[chosen['link_index']] -= 1
        return nc

    def _add_lp(self, chrom):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        idx = random.randint(0, len(nc.lightpath_genes) - 1)
        lk = self.net.ip_links[idx]
        fu = sum(nc.lightpath_genes[i] for i in self.n2l.get(lk.from_node, []))
        tu = sum(nc.lightpath_genes[i] for i in self.n2l.get(lk.to_node, []))
        f_lim = self.net.ip_nodes[lk.from_node].transceivers
        t_lim = self.net.ip_nodes[lk.to_node].transceivers
        if fu < f_lim and tu < t_lim:
            if self.prev:
                old = self.prev.lightpath_genes[idx] or 0
                new = nc.lightpath_genes[idx] + 1
                if new > old:
                    mp_f = fu + (new - max(nc.lightpath_genes[idx], old))
                    mp_t = tu + (new - max(nc.lightpath_genes[idx], old))
                    if mp_f > f_lim or mp_t > t_lim:
                        return nc
            nc.lightpath_genes[idx] += 1
        return nc

    def _reroute(self, chrom):
        nc = Chromosome(list(chrom.routing_genes), list(chrom.lightpath_genes))
        d = random.randint(0, len(nc.routing_genes) - 1)
        alts = [p for p in range(self.net.params.k_paths) if p != nc.routing_genes[d]]
        if alts:
            nc.routing_genes[d] = random.choice(alts)
            generous = self.evaluator.compute_fmlc(nc.routing_genes)
            for i in range(len(generous)):
                nc.lightpath_genes[i] = max(nc.lightpath_genes[i], generous[i])
        return nc

    # ── Generation cycle ───────────────────────────────────────────────────

    def _next_generation(self, scored):
        cfg = self.cfg
        elite_n = max(1, int(cfg.population_size * cfg.elite_ratio))
        nxt = [Chromosome(list(scored[i][0].routing_genes),
                          list(scored[i][0].lightpath_genes))
               for i in range(elite_n)]

        while len(nxt) < cfg.population_size:
            p1, p2 = self._select(scored), self._select(scored)
            if random.random() < cfg.crossover_rate:
                c1, c2 = self._crossover(p1, p2)
            else:
                c1, c2 = Chromosome(list(p1.routing_genes), list(p1.lightpath_genes)), \
                          Chromosome(list(p2.routing_genes), list(p2.lightpath_genes))
            if random.random() < cfg.mutation_rate:
                c1 = self._mutate(c1)
            if random.random() < cfg.mutation_rate:
                c2 = self._mutate(c2)
            nxt.append(c1)
            if len(nxt) < cfg.population_size:
                nxt.append(c2)
        return nxt

    def _record(self, gen, scored, best_fit, history):
        n = len(scored)
        avg = sum(ev.fitness for _, ev in scored) / n
        feas = sum(1 for _, ev in scored if ev.feasible) / n
        _, top_ev = scored[0]
        history.append(GenerationRecord(
            generation=gen, best_fitness=best_fit, avg_fitness=avg,
            feasibility_rate=feas, total_lightpaths=top_ev.total_lightpaths,
            tx_overflow=sum(top_ev.transceiver_overflow.values()),
            cap_violations=top_ev.capacity_violations,
            mbb_violations=top_ev.mbb_violations,
        ))
