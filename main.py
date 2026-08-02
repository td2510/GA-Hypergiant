"""
main.py — Entry point for GA Cross-Layer Optimization for EON.

Run:
    python main.py                  # default: small network, GA
    python main.py --network large  # large network
    python main.py --output figures # save to figures/ directory

Produces matplotlib figures suitable for research reports.
"""

import argparse
import os
import time
import random
import json

from eon_types import GAConfig
from network import create_network, list_networks, load_from_json
from ga_engine import GAEngine
from temporal import run_temporal
from visualization import (
    plot_ga_convergence, plot_network, plot_temporal,
    plot_mbb, plot_transceivers, plot_batch,
)


def main():
    parser = argparse.ArgumentParser(
        description='GA Cross-Layer Optimization for EON')
    parser.add_argument('--network', default='small',
                        choices=['small', 'medium', 'large'],
                        help='Network topology (default: small)')
    parser.add_argument('--input', default=None,
                        help='Load network from a custom JSON file (overrides --network)')
    parser.add_argument('--pop', type=int, default=100,
                        help='Population size (default: 100)')
    parser.add_argument('--gens', type=int, default=200,
                        help='Max generations (default: 200)')
    parser.add_argument('--mutation', type=float, default=0.3,
                        help='Mutation rate (default: 0.3)')
    parser.add_argument('--seed', type=int, default=42,
                        help='Random seed (default: 42)')
    parser.add_argument('--output', default='figures',
                        help='Output directory for figures (default: figures)')
    parser.add_argument('--temporal', action='store_true',
                        help='Also run temporal optimization (3 timesteps)')
    parser.add_argument('--batch', type=int, default=0,
                        help='Run N batch iterations (default: 0, off)')
    parser.add_argument('--no-plot', action='store_true',
                        help='Skip displaying plots (only save to files)')
    args = parser.parse_args()

    random.seed(args.seed)
    os.makedirs(args.output, exist_ok=True)

    # ── Create Network ──────────────────────────────────────────────────────
    if args.input:
        net = load_from_json(args.input)
        network_label = f"JSON:{args.input}"
    else:
        net = create_network(args.network)
        network_label = args.network
    print(f"\n{'='*60}")
    print(f"  GA Cross-Layer Optimization for EON")
    print(f"  Network: {network_label} "
          f"({len(net.ip_nodes)} nodes, {len(net.demands)} demands, "
          f"{len(net.ip_links)} IP links)")
    print(f"{'='*60}\n")

    # ── Single GA Run ───────────────────────────────────────────────────────
    cfg = GAConfig(population_size=args.pop, max_generations=args.gens,
                   mutation_rate=args.mutation)
    print(f"Running GA (pop={cfg.population_size}, gens={cfg.max_generations})...")
    t0 = time.time()
    result = GAEngine(net, cfg).run()
    elapsed = time.time() - t0

    ev = result.best_evaluation
    print(f"  ✓ Done in {elapsed:.1f}s")
    print(f"  Best fitness:    {result.best_fitness:.2f}")
    print(f"  Total lightpaths:{ev.total_lightpaths if ev else '?'}")
    print(f"  Feasible:        {ev.feasible if ev else '?'}")
    print(f"  Generations:     {result.generation}")
    print(f"  Stopped:         {result.stopped_reason}")

    # Save convergence figure
    fig = plot_ga_convergence(result, duration_ms=elapsed*1000,
                              filepath=os.path.join(args.output, 'ga_convergence.png'))
    print(f"  → Saved ga_convergence.png")

    # Save network figure
    fig = plot_network(net, result, os.path.join(args.output, 'network_topology.png'))
    print(f"  → Saved network_topology.png")

    # Save transceiver figure
    if ev:
        fig = plot_transceivers(result, network=net,
                                filepath=os.path.join(args.output, 'transceivers.png'))
        if fig:
            print(f"  → Saved transceivers.png")

    # ── Temporal Run ────────────────────────────────────────────────────────
    if args.temporal:
        print(f"\nRunning temporal optimization (3 timesteps, ±30% variation)...")
        t_result = run_temporal(
            net, num_timesteps=3, demand_variation=0.3,
            reconfig_penalty_weight=5, max_reconfig_fraction=0.5,
            ga_config=cfg, seed=args.seed,
        )
        print(f"  ✓ Done in {t_result['duration_ms']/1000:.1f}s")
        print(f"  Combined fitness: {t_result['combined_fitness']:.2f}")
        print(f"  Total reconfigs:  {t_result['total_reconfigs']}")

        for r in t_result['results']:
            mbb = "MBB✓" if r.mbb_feasible else "MBB✗"
            print(f"    T{r.timestep+1}: fitness={r.fitness:.2f}, "
                  f"LPs={r.lightpaths}, reconfigs={r.reconfig_count}, {mbb}")

        fig = plot_temporal(t_result['results'],
                            duration_ms=t_result['duration_ms'],
                            filepath=os.path.join(args.output, 'temporal_results.png'))
        if fig:
            print(f"  → Saved temporal_results.png")

        fig = plot_mbb(t_result['results'], network=net,
                        filepath=os.path.join(args.output, 'mbb_transition.png'))
        if fig:
            print(f"  → Saved mbb_transition.png")

    # ── Batch Runs ─────────────────────────────────────────────────────────
    if args.batch > 0:
        print(f"\nRunning {args.batch} batch iterations...")
        fitnesses = []
        lps = []
        batch_t0 = time.time()
        for i in range(args.batch):
            r = GAEngine(net, cfg).run()
            if r.best_evaluation:
                fitnesses.append(r.best_fitness)
                lps.append(r.best_evaluation.total_lightpaths)
            print(f"  Run {i+1}/{args.batch}: fitness={r.best_fitness:.2f}, "
                  f"LPs={r.best_evaluation.total_lightpaths if r.best_evaluation else '?'}")

        if fitnesses:
            print(f"\n  Batch summary:")
            print(f"    Best fitness:   {min(fitnesses):.2f}")
            print(f"    Mean fitness:   {sum(fitnesses)/len(fitnesses):.2f}")
            print(f"    Min lightpaths: {min(lps)}")
            print(f"    Mean lightpaths:{sum(lps)/len(lps):.1f}")

            batch_t1 = time.time()
            fig = plot_batch(fitnesses, lps,
                            total_duration_ms=(batch_t1 - batch_t0)*1000,
                            filepath=os.path.join(args.output, 'batch_distribution.png'))
            if fig:
                print(f"  → Saved batch_distribution.png")

    print(f"\nAll figures saved to: {args.output}/")
    print("Done.")


if __name__ == '__main__':
    main()
