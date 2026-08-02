# GA Cross-Layer Optimization for EON — Python

Genetic Algorithm for joint IP routing and optical resource allocation
in Elastic Optical Networks, with Make-Before-Break (MBB) transition support.

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

This runs GA on the small network and saves figures to `figures/`.

## Command-Line Options

```
python main.py --network large    # Use large topology (14 nodes)
python main.py --pop 200 --gens 400  # Larger population and more generations
python main.py --temporal          # Also run temporal optimization (3 timesteps)
python main.py --batch 10          # Run 10 batch iterations for statistics
python main.py --output my_figures # Save figures to different directory
python main.py --seed 123          # Different random seed
python main.py --no-plot           # Only save files, don't display
```

## File Structure

```
├── main.py              ← Entry point (run this)
├── types.py             ← All type definitions (dataclasses)
├── network.py           ← Network creation (small/medium/large)
├── evaluator.py         ← Fitness evaluation with MBB support
├── greedy_router.py     ← Deterministic greedy IP router
├── ga_engine.py         ← GA engine with MBB-aware operators
├── temporal.py          ← Multi-timestep temporal optimization
├── eon_types.py          ← All type definitions (dataclasses)
├── visualization.py     ← Matplotlib figures for reports
└── requirements.txt     ← Dependencies (numpy, matplotlib, networkx)
```

## How Each File Works

### `eon_types.py`
All data structures: `NetworkData`, `Chromosome`, `EvaluationResult`,
`GAConfig`, `GAResult`, `TimestepResult`. Pure Python dataclasses, no dependencies.

### `network.py`
Creates three predefined topologies:
- **small**: 6 nodes, 10 demands, 11 fibers
- **medium**: 10 nodes, 15 demands, 32 fibers
- **large**: 14 nodes, 20 demands, 47 fibers

Uses Yen's algorithm for k-shortest paths. Call `create_network('small')`.

### `evaluator.py`
The core fitness function:
```
fitness = α·totalLightpaths + β·latencyCost
        + w_tx·Σoverflow^1.5 + w_cap·Σdeficit^1.5
        + w_spec·failures·10 + w_mbb·Σmbb_overflow^1.5
```
MBB: `peak_v = Σ max(y_old, y_new) ≤ t_v` per node during transitions.

### `ga_engine.py`
GA with two-part chromosome:
- **Routing genes**: path index per demand (0..k-1)
- **Lightpath genes**: lightpath count per IP link

Operators:
- Tournament selection (size=3)
- Uniform crossover on lightpaths + two-point on routing
- Mutation: 50% remove / 30% add / 20% reroute (feasible)
- Fix MBB/TX/capacity violations (infeasible)
- MBB-aware initialization: 30% seeded from previous solution

### `temporal.py`
Multi-timestep optimization implementing Eq. 9a-9c:
- 9a: Minimize combined fitness
- 9b: Track reconfigurations
- 9c: Limit to ρ·|E_IP| reconfigs per transition (hard or soft)

### `visualization.py`
Matplotlib figures:
1. `ga_convergence.png` — 4-panel: fitness, feasibility, lightpaths, violations
2. `network_topology.png` — Network graph with solution overlay
3. `temporal_results.png` — 3-panel: fitness, lightpaths, reconfigs
4. `mbb_transition.png` — Stacked bar of MBB peak per node
5. `transceivers.png` — Per-node transceiver usage
6. `batch_distribution.png` — Histogram across batch runs

### `greedy_router.py`
Deterministic router: sorts demands by volume, picks first path with capacity.
Used for feasibility checks (`can_remove`).

## Using as a Library

```python
from network import create_network
from ga_engine import GAEngine
from eon_types import GAConfig
from temporal import run_temporal

net = create_network('large')
cfg = GAConfig(population_size=100, max_generations=200)
result = GAEngine(net, cfg).run()

print(f"Fitness: {result.best_fitness:.2f}")
print(f"Lightpaths: {result.best_evaluation.total_lightpaths}")

# Temporal with MBB
t = run_temporal(net, num_timesteps=3, demand_variation=0.3)
print(f"Combined fitness: {t['combined_fitness']:.2f}")
```
