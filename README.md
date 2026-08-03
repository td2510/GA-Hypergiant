# GA Cross-Layer Optimization for EON — Python

Genetic Algorithm for joint IP routing and optical resource allocation
in Elastic Optical Networks, with Make-Before-Break (MBB) transition support.

## Quick Start

```bash
pip install -r requirements.txt
```
## Test command
python main.py --pop 200 --gens 400 --input .\sample_networks\network_heavy_50d.json
This runs GA on the heavy network with lightpath capacity = 400gbps and saves figures to `figures/`.

## Command-Line Options

```
Other option for testing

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
├── eon_types.py         ← Shared dataclasses and result types
├── graph_utils.py       ← Graph, path-finding, and link helpers
├── topologies.py        ← Built-in topology definitions
├── network.py           ← Network construction and loading facade
├── json_loader.py       ← Custom JSON network loader
├── evaluator.py         ← Fitness evaluation with MBB support
├── greedy_router.py     ← Standalone deterministic IP router
├── ga_engine.py         ← GA lifecycle, selection, crossover, generation
├── ga_operators.py      ← Stateless mutation and repair operators
├── temporal.py          ← Multi-timestep temporal optimization
├── visualization.py     ← Matplotlib figures for reports
├── generate_samples.py  ← Built-in JSON sample generator
└── requirements.txt     ← Dependencies (numpy, matplotlib, networkx)
```

## How Each File Works

### `eon_types.py`
Shared data structures: `NetworkData`, `Chromosome`, `EvaluationResult`,
`GAConfig`, `GAResult`, and `TimestepResult`. This dependency-light layer uses
only Python standard-library modules.

### `graph_utils.py`
Owns adjacency and canonical link helpers, Yen's k-shortest-path algorithm,
and ordered all-pairs path construction used across network creation, loading,
evaluation, and tooling.

### `topologies.py`
Provides the canonical data definitions for the built-in `small`, `medium`,
and `large` topologies.

### `network.py`
The public construction facade. `create_network()` builds the three predefined
topologies, while `load_from_json()` delegates custom input to `json_loader.py`:
- **small**: 6 nodes, 10 demands, 11 fibers
- **medium**: 10 nodes, 15 demands, 32 fibers
- **large**: 14 nodes, 20 demands, 46 fibers

For compatibility with existing imports, this module re-exports the graph
helpers moved to `graph_utils.py` and retains `_TOPOLOGIES` as an alias for
the canonical `topologies.TOPOLOGIES` mapping. Call `create_network('small')`.

### `json_loader.py`
Parses the custom JSON network format into `NetworkData`, including optical
nodes and links, candidate IP links, demands, and optional path construction.

### `evaluator.py`
The core fitness function:
```
fitness = α·totalLightpaths + β·latencyCost
        + w_tx·Σoverflow^1.5 + w_cap·Σdeficit^1.5
        + w_spec·failures·10 + w_mbb·Σmbb_overflow^1.5
```
MBB: `peak_v = Σ max(y_old, y_new) ≤ t_v` per node during transitions.

### `ga_engine.py`
GA lifecycle and orchestration with two-part chromosome:
- **Routing genes**: path index per demand (0..k-1)
- **Lightpath genes**: lightpath count per IP link

Owns:
- Tournament selection (size=3)
- Uniform crossover on lightpaths + two-point on routing
- Generation cycle, elitism, and convergence/history
- MBB-aware initialization: 30% seeded from previous solution
- Thin wrappers that delegate mutation/repair to `ga_operators.py`

### `ga_operators.py`
Stateless mutation and repair operators with keyword-only dependencies
(`evaluator`, `net`, `prev`, `n2l`, and bound engine callbacks for dispatch):
- Mutation: 50% remove / 30% add / 20% reroute (feasible)
- Fix MBB/TX/capacity violations (infeasible)
- Canonical `_copy_chromosome`, re-exported by `ga_engine.py`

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

### `generate_samples.py`
Thin root-level tooling that reads the canonical topology definitions from
`topologies.py` and uses `graph_utils.py` to generate the built-in JSON samples.

### `greedy_router.py`
Standalone importable router that sorts demands by volume and selects the first
path with enough capacity. It is retained as a compatibility utility; its
routing and feasibility methods are not currently called by GA internals.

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
