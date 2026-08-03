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
    NetworkData, Chromosome, GAConfig, GenerationRecord, GAResult,
)
from evaluator import Evaluator
from greedy_router import GreedyRouter
from graph_utils import node_to_links_map, link_key


def _copy_chromosome(chromosome: Chromosome) -> Chromosome:
    return Chromosome(
        list(chromosome.routing_genes),
        list(chromosome.lightpath_genes),
    )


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
        config = self.cfg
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

        for gen in range(config.max_generations):
            _t0 = _time.perf_counter()
            scored = [(c, self.evaluator.evaluate(c, self.prev)) for c in population]
            scored.sort(key=lambda x: x[1].fitness)
            _total_cpu += _time.perf_counter() - _t0

            if scored[0][1].fitness < best_fitness:
                best_fitness = scored[0][1].fitness
                best_chrom = _copy_chromosome(scored[0][0])
                best_eval = scored[0][1]

            improvement = prev_best - scored[0][1].fitness
            if improvement > config.convergence_threshold:
                last_improvement = gen
            prev_best = scored[0][1].fitness
            if gen - last_improvement >= config.convergence_window and gen > config.convergence_window:
                converged = True
                stopped_reason = f"Converged (no improvement for {config.convergence_window} gens)"
                self._record(gen, scored, best_fitness, history)
                break

            self._record(gen, scored, best_fitness, history)

            _t1 = _time.perf_counter()
            population = self._next_generation(scored)
            _total_cpu += _time.perf_counter() - _t1

        if not stopped_reason:
            stopped_reason = f"Completed {config.max_generations} generations"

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
            pop.append(_copy_chromosome(self.prev))
            for _ in range(int(self.cfg.population_size * 0.3)):
                pop.append(self._near_previous(self.prev))
            while len(pop) < self.cfg.population_size:
                routing_genes = [random.randint(0, self.net.params.k_paths - 1)
                                 for _ in self.net.demands]
                pop.append(Chromosome(
                    routing_genes,
                    self.evaluator.compute_fmlc(routing_genes),
                ))
        else:
            for _ in range(self.cfg.population_size):
                routing_genes = [random.randint(0, self.net.params.k_paths - 1)
                                 for _ in self.net.demands]
                pop.append(Chromosome(
                    routing_genes,
                    self.evaluator.compute_generous_lightpaths(routing_genes),
                ))
        return pop

    def _near_previous(self, prev: Chromosome) -> Chromosome:
        """Small perturbation of previous solution (keeps MBB cost low)."""
        routing_genes = list(prev.routing_genes)
        lightpath_genes = list(prev.lightpath_genes)
        # Change 1-2 routing genes
        for _ in range(1 + random.randint(0, 1)):
            demand_index = random.randint(0, len(routing_genes) - 1)
            alternatives = [
                path_index
                for path_index in range(self.net.params.k_paths)
                if path_index != routing_genes[demand_index]
            ]
            if alternatives:
                routing_genes[demand_index] = random.choice(alternatives)
        # Recompute lightpaths, cap at prev+1 per link (MBB-safe)
        generous = self.evaluator.compute_fmlc(routing_genes)
        for i in range(len(lightpath_genes)):
            lightpath_genes[i] = min(
                generous[i],
                (prev.lightpath_genes[i] or 0) + 1,
            )
        return Chromosome(routing_genes, lightpath_genes)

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
            if ev.mbb_violations > 0 and self.prev:
                return self._fix_mbb(chrom, ev)
            if ev.transceiver_violations > 0:
                return self._fix_tx(chrom)
            if ev.capacity_violations > 0:
                return self._fix_cap(chrom)
            return chrom
        roll = random.random()
        if roll < 0.5:
            return self._remove_lp(chrom)
        elif roll < 0.8:
            return self._add_lp(chrom)
        else:
            return self._reroute(chrom)

    def _fix_mbb(self, chrom, ev):
        candidate = _copy_chromosome(chrom)
        peaks = self.evaluator.get_mbb_peak(candidate, self.prev)
        if not peaks:
            return candidate
        peaks.sort(key=lambda x: -x['overflow'])
        worst = peaks[0]
        links = self.n2l.get(worst['node_id'], [])
        increasing = [i for i in links
                      if candidate.lightpath_genes[i] > (self.prev.lightpath_genes[i] or 0)]
        increasing.sort(key=lambda i: candidate.lightpath_genes[i] - (self.prev.lightpath_genes[i] or 0),
                        reverse=True)
        if increasing:
            i = increasing[0]
            candidate.lightpath_genes[i] = max(self.prev.lightpath_genes[i],
                                         candidate.lightpath_genes[i] - 1)
        else:
            reducible = [i for i in links if candidate.lightpath_genes[i] > 0]
            if reducible:
                reducible.sort(key=lambda i: -candidate.lightpath_genes[i])
                candidate.lightpath_genes[reducible[0]] -= 1
        return candidate

    def _fix_tx(self, chrom):
        candidate = _copy_chromosome(chrom)
        overflows = self.evaluator.get_tx_overflows(candidate.lightpath_genes)
        if not overflows:
            return candidate
        overflows.sort(key=lambda x: -x['overflow'])
        worst = overflows[0]
        links = self.n2l.get(worst['node_id'], [])
        top = sorted([i for i in links if candidate.lightpath_genes[i] > 0],
                     key=lambda i: -candidate.lightpath_genes[i])
        if top:
            candidate.lightpath_genes[top[0]] = max(0, candidate.lightpath_genes[top[0]] - 1)
        return candidate

    def _fix_cap(self, chrom):
        candidate = _copy_chromosome(chrom)
        violations = self.evaluator.get_capacity_violations(candidate)
        if not violations:
            return candidate
        violations.sort(key=lambda x: -x['deficit'])
        eff = self.net.params.lightpath_capacity * self.net.params.max_utilization
        for v in violations:
            lk = self.net.ip_links[v['link_index']]
            need = math.ceil(v['load'] / eff)
            fl = self.n2l.get(lk.from_node, [])
            tl = self.n2l.get(lk.to_node, [])
            fu = sum(candidate.lightpath_genes[i] for i in fl)
            tu = sum(candidate.lightpath_genes[i] for i in tl)
            f_lim = self.net.ip_nodes[lk.from_node].transceivers
            t_lim = self.net.ip_nodes[lk.to_node].transceivers
            add = min(need - candidate.lightpath_genes[v['link_index']],
                      f_lim - fu, t_lim - tu)
            if add > 0:
                candidate.lightpath_genes[v['link_index']] += add
        return candidate

    def _remove_lp(self, chrom):
        candidate = _copy_chromosome(chrom)
        spare = self.evaluator.get_spare_links(candidate)
        if not spare:
            nz = [(i, v) for i, v in enumerate(candidate.lightpath_genes) if v > 0]
            if not nz:
                return candidate
            selected_link_index, _ = random.choice(nz)
            if self.prev:
                old = self.prev.lightpath_genes[selected_link_index] or 0
                if (candidate.lightpath_genes[selected_link_index] <= old
                        and random.random() < 0.7):
                    return candidate
            eff = self.net.params.lightpath_capacity * self.net.params.max_utilization
            loads = self.evaluator.compute_directional_loads(candidate.routing_genes)
            lk = self.net.ip_links[selected_link_index]
            key = link_key(lk.from_node, lk.to_node)
            ld = loads.get(key, {'fwd': 0, 'bwd': 0})
            if ((candidate.lightpath_genes[selected_link_index] - 1) * eff
                    >= max(ld['fwd'], ld['bwd'])):
                candidate.lightpath_genes[selected_link_index] -= 1
            return candidate

        # Sort by MBB impact or spare
        if self.prev:
            spare.sort(key=lambda x: candidate.lightpath_genes[x['link_index']]
                       - (self.prev.lightpath_genes[x['link_index']] or 0),
                       reverse=True)
        else:
            spare.sort(key=lambda x: -x['spare'])
        top = spare[:min(3, len(spare))]
        chosen = random.choice(top)
        if candidate.lightpath_genes[chosen['link_index']] > 0:
            candidate.lightpath_genes[chosen['link_index']] -= 1
        return candidate

    def _add_lp(self, chrom):
        candidate = _copy_chromosome(chrom)
        idx = random.randint(0, len(candidate.lightpath_genes) - 1)
        lk = self.net.ip_links[idx]
        fu = sum(candidate.lightpath_genes[i] for i in self.n2l.get(lk.from_node, []))
        tu = sum(candidate.lightpath_genes[i] for i in self.n2l.get(lk.to_node, []))
        f_lim = self.net.ip_nodes[lk.from_node].transceivers
        t_lim = self.net.ip_nodes[lk.to_node].transceivers
        if fu < f_lim and tu < t_lim:
            if self.prev:
                old = self.prev.lightpath_genes[idx] or 0
                new = candidate.lightpath_genes[idx] + 1
                if new > old:
                    mp_f = fu + (new - max(candidate.lightpath_genes[idx], old))
                    mp_t = tu + (new - max(candidate.lightpath_genes[idx], old))
                    if mp_f > f_lim or mp_t > t_lim:
                        return candidate
            candidate.lightpath_genes[idx] += 1
        return candidate

    def _reroute(self, chrom):
        candidate = _copy_chromosome(chrom)
        d = random.randint(0, len(candidate.routing_genes) - 1)
        alts = [p for p in range(self.net.params.k_paths) if p != candidate.routing_genes[d]]
        if alts:
            candidate.routing_genes[d] = random.choice(alts)
            generous = self.evaluator.compute_fmlc(candidate.routing_genes)
            for i in range(len(generous)):
                candidate.lightpath_genes[i] = max(candidate.lightpath_genes[i], generous[i])
        return candidate

    # ── Generation cycle ───────────────────────────────────────────────────

    def _next_generation(self, scored):
        config = self.cfg
        elite_n = max(1, int(config.population_size * config.elite_ratio))
        next_population = [
            _copy_chromosome(scored[i][0])
            for i in range(elite_n)
        ]

        while len(next_population) < config.population_size:
            p1, p2 = self._select(scored), self._select(scored)
            if random.random() < config.crossover_rate:
                c1, c2 = self._crossover(p1, p2)
            else:
                c1, c2 = _copy_chromosome(p1), _copy_chromosome(p2)
            if random.random() < config.mutation_rate:
                c1 = self._mutate(c1)
            if random.random() < config.mutation_rate:
                c2 = self._mutate(c2)
            next_population.append(c1)
            if len(next_population) < config.population_size:
                next_population.append(c2)
        return next_population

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
