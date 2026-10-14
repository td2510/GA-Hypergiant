# GA Cross-Layer Optimization for EON — Python

Genetic Algorithm for joint IP routing and optical resource allocation
in Elastic Optical Networks, with Make-Before-Break (MBB) transition support.

## Quick Start

```bash
pip install -r requirements.txt
```

## Strict-MBB GA / SA benchmark

The legacy entry point remains available below.  The research comparison
pipeline uses schema-v2 data, directed arcs, per-slot spectrum allocation and
the common strict-MBB validator.

```powershell
# Export exact SA topology, demands and initial state z0.
python converter_sa_to_ga.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --demand-points 2,10,20 --output-dir datasets\sa_repo_default

```

### Nghiên cứu GA giảm lightpath trên instance mới

Lệnh dưới đây không dùng lại kết quả cũ. Nó tạo và khóa 12 instance pilot cùng 24 instance kiểm chứng trong `figures/ga_lightpath_study/`; mỗi instance có traffic `uniform` hoặc `hotspot` và baseline `random-k-shortest` hoặc `shortest-path` strict-valid.

```powershell
# Chỉ tạo, strict-validate và khóa manifest/input hashes
python run_ga_lightpath_study.py --phase prepare

# Pilot: 144 lượt (GA đối chứng, GA move, GA beam, SA); tối đa hai case song song
python run_ga_lightpath_study.py --phase pilot --workers 2 --resume

# Kiểm chứng: 216 lượt (GA đối chứng, GA beam, SA)
python run_ga_lightpath_study.py --phase validation --workers 2 --resume

# Vẽ GA mới nhất so với SA; tự dùng validation khi đủ 216 run, nếu chưa thì dùng pilot hoàn chỉnh
python plot_lightpath_study.py --phase auto

# Kiểm thử toàn bộ, gồm mutation move/beam và accounting hồi quy
pytest -q
```

`--resume` chỉ nhận checkpoint có cùng instance hash, baseline hash, profile, budget và source hash. Kết quả raw, checkpoint, log, report và biểu đồ đều nằm dưới `figures/ga_lightpath_study/`; runtime được tách thành optimisation, checkpoint I/O và wall-clock.

```powershell
# Run the new GA on one shared instance.
python strict_cli.py --input datasets\sa_repo_default\case_10d_seed_10042.json --eval-budget 10000

# Paired, equal-evaluation GA versus SA comparison.
python benchmark_ga_sa.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --demand-points 2,10,20 --repetitions 30
```

### GA/SA experiment

The improved strict GA separates cached fitness requests from real decoder
evaluations, prunes surplus lightpaths during repair, prevents duplicate-heavy
populations, and raises mutation/immigration in tiers during stagnation.  A
periodic restart explores perturbations around the current best solution while
retaining make-before-break feasibility inherited from `z0`.

```powershell
python run_ga_experiment.py --generations 2000 --population 20 --local-search 0 --demand-points 20,40,60,80,100,120
```

Defaults use the canonical 20/40/60/80/100/120-demand instances in `results/instances`,
write raw CSV/JSON files to `results/`, and refresh `figures/`. The script runs
both GA and SA and records their different evaluation budgets in the manifest
and report. Add `--resume` to retain completed pairs and run only missing demand
points.

For a lightpath comparison with the same expensive-evaluation budget, use:

```powershell
python run_ga_experiment.py --eval-budget 33409 --generations 2500 --population 20 --local-search 0 --demand-points 100,120,140,160,180,200 --results-dir results/equal_budget --figures-dir figures/equal_budget
```

### GA refinement (reuse stored SA results)

Run the bounded ablation study first:

```powershell
python run_ga_ablation.py --resume
```

Then run only the refined GA. The command validates and imports SA artifacts from the previous run; it never starts SA:

```powershell
python run_ga_experiment.py `
  --algorithms GA `
  --reuse-sa-results results/equal_budget `
  --ga-profile complete `
  --demand-points 100,120,140,160,180,200 `
  --population 20 `
  --generations 10000 `
  --eval-budget 33409 `
  --checkpoint-evaluations 33177,33409 `
  --no-stop-on-bound `
  --results-dir figures/ga_refinement/raw_results `
  --figures-dir figures/ga_refinement `
  --resume
```

All GA initialization and operator evaluations consume the same full-evaluation budget. A cache hit does not. The main run records snapshots at 33,177 and 33,409 evaluations and can resume from an atomic checkpoint whose fingerprint includes the instance, baseline, profile, seed, budget, and SHA-256 hashes of every strict GA/decoder/model implementation module. Checkpoints produced by different code are rejected.

Here `--generations` is only a safety ceiling. Both algorithms stop at 33,409
reported full evaluations per instance; GA cache hits do not consume that
budget. This common budget is the first SA-reachable budget above the largest
GA full-evaluation count in the 2,000-generation reference runs (33,350).
Equal-budget raw data and plots are kept separate from that reference experiment.

The commands write reproducible raw data under `results/` and generated plots
under `figures/`.  A result is reported feasible only if directed capacity,
final spectrum, strict MBB transient spectrum and `q+ + q- <= rho` all pass.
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
