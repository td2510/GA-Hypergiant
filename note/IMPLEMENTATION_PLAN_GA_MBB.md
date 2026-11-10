# Implementation Plan: GA lai với Strict MBB cho IP-over-EON

## Mục tiêu

Nâng cấp `ga-eon-optimization` để giải bài toán reoptimization ATC 2026,
dùng cùng instance và trạng thái ban đầu `z0` với SA, đồng thời benchmark hai
thuật toán công bằng.

## Kiến trúc đích

```text
routing genes + lightpath/path genes
                -> MBB-aware spectrum decoder
                -> repair + local search
                -> common strict validator
                -> feasibility-first GA selection
```

- Mỗi demand chọn một candidate IP path.
- Lightpath được lưu theo directed IP arc; số phần tử active suy ra `y`.
- Gene quyết định optical path; decoder quyết định slot, local search có thể
  ghi `slot_hint` để giữ cải thiện giữa các thế hệ.
- Objective chính là số lightpath; mọi violation chỉ xếp nghiệm infeasible
  phía sau nghiệm feasible.

## 1. Baseline và regression

- Giữ legacy count-only GA để không làm vỡ API cũ.
- Chuyển test JSON legacy từ byte-for-byte sang semantic JSON comparison:
  CRLF/LF không phải regression của topology.
- Thêm test cho baseline `z0`, strict-MBB collision và GA strict trên network
  nhỏ.

## 2. Shared schema v2

`converter_sa_to_ga.py` xây instance trực tiếp từ SA generator và export:

```text
schemaVersion, parameters, directed optical links, directed IP arcs,
IP-to-optical mapping, candidate IP paths, candidate optical paths,
demands, initialState z0, instanceHash, initialStateHash
```

- Không canonical hóa `(u,v)` thành `(min(u,v), max(u,v))`.
- Candidate paths giữ thứ tự `networkx.shortest_simple_paths` như SA.
- `z0` gồm routing gene, IP arc, optical-path index và exact spectrum slot.
- Seed cho mỗi case là `base_seed + 1000 * demand_count + repetition` để
  tương thích demand sweep của SA.

## 3. Strict model, decoder và validator

`strict_eon.py` và `strict_decoder.py` chịu trách nhiệm cho mathematical
model.

- `LightpathGene(ip_arc, optical_path, slot_hint)` là genotype.
- Number of active genes trên một arc suy ra `y`; `z` là output decoder.
- Decoder giữ occupancy của `z0`, sau đó cấp mọi `q+`; allocation mới không
  thể mượn spectrum của lightpath cũ trong MBB.
- Policy `first_fit` hoặc `least_fragmentation`; `slot_hint` được thử trước.
- Validator kiểm tra flow/single path, capacity theo directed arc, mapping,
  final per-slot spectrum, temporary `zbar=z0+q+`, temporary capacity và
  multiset `q+ + q- <= rho`.

## 4. Strict GA

`strict_ga.py` triển khai:

- exact `z0` elite seed và population lân cận `z0`;
- two-point crossover cho routing và link-block crossover cho lightpaths;
- mutation reroute/remove/add/path-change/slot-shift;
- capacity repair, MBB-aware decoder, removal local search;
- adaptive mutation + random immigrants khi stagnation;
- Deb feasibility-first rank: feasible trước, sau đó minimum lightpaths,
  rồi reconfiguration/delay tie-break;
- objective budget hard limit, đếm như SA neighbour evaluations.

## 5. SA adapter và protocol benchmark

`sa_adapter.py` dựng lại graph/state SA từ schema v2. `StrictSACost` dùng
common validator khi SA đánh giá final state, nên SA không thể report nghiệm
chỉ feasible sau khi break old lightpath.

Mỗi cặp GA/SA phải có cùng:

- `instance_hash`, `initial_state_hash`, case seed và rho;
- candidate-path set và initial allocation;
- number of objective evaluations.

Budget tính từ schedule SA:

```text
B = 1 + (#temperature levels × iterations per temperature)
```

Nếu truyền `--eval-budget`, benchmark giảm số iteration/temperature của SA để
cả hai thuật toán dùng cùng budget thực tế.

## 6. Outputs và experiments

`benchmark_ga_sa.py` tạo:

```text
results/
  benchmark_manifest.json
  instances/*.json
  runs.csv
  summary_by_demand.csv
  convergence.csv
  validation_failures.jsonl
  best_solutions/*.json
  report.md
figures/
  comparison_lightpaths.png
  comparison_runtime.png
  comparison_feasibility.png
  comparison_reconfiguration.png
  comparison_convergence_by_evaluations.png
  ga_convergence_new.png
  ga_diversity_new.png
```

Thử nghiệm publication: demand sweep
`2,4,6,8,10,12,15,18,20,25,30,40,50`, 30 paired seeds; sau đó rho sweep
`0,2,4,6,8,10,12,15,20` trên demand `20,40,60,80`.

## Dataset profiles

- `sa_repo_default`: lấy chính xác tham số từ SA `default.yaml`.
- `paper_table_iii`: W=100, C=80, bandwidth 10--100, rho=10 trong
  `configs/paper_table_iii.yaml`.

Manifest của mỗi benchmark phải ghi profile và toàn bộ seed để không trộn các
tham số mâu thuẫn giữa paper và SA hiện tại.

## Acceptance criteria

- GA/SA cho mỗi paired run có cùng `instance_hash` và `initial_state_hash`.
- Nghiệm ghi feasible có tất cả violation bằng 0 và reconfiguration distance
  không vượt rho.
- `total_lightpaths` được đếm từ allocations đã decode.
- Benchmark ghi raw runs, summary, convergence, best solutions và validation
  report trong `results/`; figures sinh từ raw CSV mới.
- Test unit/integration pass và command cùng seed tái tạo được output.

## Commands

```powershell
cd D:\workspace\Hypergiant-isp\ga-eon-optimization
python -m pip install -r requirements.txt

python converter_sa_to_ga.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --demand-points 2,4,8 --output-dir datasets\sa_repo_default

python strict_cli.py --input datasets\sa_repo_default\case_8d_seed_8042.json --population 80 --eval-budget 10000

python benchmark_ga_sa.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --demand-points 2,4,6,8,10,12,15,18,20,25,30,40,50 --repetitions 30

python benchmark_ga_sa.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --config configs\paper_table_iii.yaml --profile paper_table_iii --demand-points 8,20,40 --repetitions 30

python -m unittest discover -s tests -v
```
