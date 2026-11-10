## Kết luận kiến trúc

Nên refactor `ga-eon-optimization` thành GA lai theo đúng khuyến nghị trong [compare_2_ga.txt](D:/workspace/Hypergiant-isp/compare_2_ga.txt:219):

```text
Routing gene + lightpath/path gene
              ↓
    MBB-aware spectrum decoder
              ↓
   Feasibility repair + local search
              ↓
   Common strict validator
              ↓
  Feasibility-first GA selection
```

Thiết kế cụ thể:

- `routing_gene[d]`: chỉ số một trong `k` IP candidate paths.
- Lightpath dùng danh sách variable-length theo từng directed IP arc; số phần tử chính là số lightpath active.
- Mỗi lightpath gene trực tiếp quyết định `optical_path_id`.
- Slot được decoder cấp bằng randomized First-Fit hoặc least-fragmentation.
- Local search thử đổi optical path và spectrum slot; slot tốt có thể ghi lại thành `slot_hint`.
- Không giữ đồng thời `lightpath_count` và danh sách lightpath như hai nguồn dữ liệu độc lập. `y` phải được suy ra từ lightpath genes; `z` từ nghiệm đã decode.
- Dùng minimization trực tiếp và feasibility-first, không dùng `1 / cost`.

## Những vấn đề phải sửa trước tiên

Khảo sát code hiện tại cho thấy:

- Chromosome mới chỉ có route và số lightpath tại [eon_types.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/eon_types.py:72).
- Capacity vẫn gộp hai chiều bằng `max(fwd,bwd)` tại [evaluator.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/evaluator.py:131).
- Spectrum chỉ kiểm tra số slot tổng hợp tại [evaluator.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/evaluator.py:147).
- MBB hiện chỉ là peak transceiver, chưa phải `z̄ = z0 + q+`, tại [evaluator.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/evaluator.py:160).
- Loader ép arc thành undirected tại [json_loader.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/json_loader.py:115).
- Converter dùng đường dẫn tuyệt đối, `k=3`, bỏ chiều link và chưa export `z0`, tại [converter_sa_to_ga.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/converter_sa_to_ga.py:7).
- Reconfiguration hiện đếm “số IP link thay đổi”, không phải `q+ + q-`, tại [temporal.py](D:/workspace/Hypergiant-isp/ga-eon-optimization/temporal.py:135).
- Test baseline hiện có 41 test: 37 pass, 4 fail do danh sách sample mới và so sánh JSON theo byte/newline.

Đặc biệt, converter hiện tại chưa cung cấp cùng trạng thái ban đầu `z0`. Do đó hai thuật toán chưa thực sự giải cùng một bài toán reoptimization.

## Kế hoạch triển khai

| Phase | Công việc chính | File liên quan | Điều kiện hoàn thành |
|---|---|---|---|
| 0. Baseline | Sửa 4 test đang fail; thay byte snapshot JSON bằng semantic comparison; lưu kết quả GA legacy | `tests/` | Toàn bộ test cũ xanh trước refactor |
| 1. Shared dataset | Tạo JSON schema v2 chứa directed topology, demands, candidate paths, parameters và exact initial state `z0` | `converter_sa_to_ga.py`, `json_loader.py` | GA và SA có cùng instance hash và cùng `z0` signature |
| 2. Domain model | Thêm `LightpathGene`, `LightpathAllocation`, `DecodedSolution`, `BaselineState`, `ConstraintReport`; chuyển IP/fiber sang directed | `eon_types.py`, `graph_utils.py`, `network.py` | Không còn canonical hóa `(u,v)` thành `(min,max)` |
| 3. Decoder | Viết MBB-aware spectrum decoder: giữ/reuse LP cũ trước; cấp `q+` trong occupancy `z0 + q+`; thử First-Fit, least-fragmentation và alternate path | mới: `decoder.py` | Mọi decode thành công có final spectrum và transient spectrum hợp lệ |
| 4. Validator | Validator độc lập cho Eq. (6)–(19): route, directed capacity, y–z consistency, spectrum, strict MBB, `rho` | mới: `validator.py` | Validator không phụ thuộc GA; dùng được cho cả GA và SA |
| 5. GA core | Seed `z0`, multi-zone crossover, adaptive mutation, repair, random immigrants, local search, feasibility-first selection | `ga_engine.py`, `ga_operators.py`, mới: `local_search.py` | Best solution luôn là best feasible, không phải lowest penalized infeasible |
| 6. CLI/output | Thêm CLI optimize/validate/benchmark; serial hóa nghiệm, history và constraint report | `main.py`, mới: `result_io.py` | Một lệnh tạo đủ CSV, JSON và hình |
| 7. SA adapter | Import SA repo không hardcode path; chạy SA trên cùng objects và cùng `z0`; dùng common strict-MBB validator | mới: `experiments/sa_adapter.py` | Không nhận nghiệm SA vi phạm strict MBB làm kết quả hợp lệ |
| 8. Benchmark/figures | Chạy paired seeds, tổng hợp thống kê, sinh ảnh mới | mới: `experiments/benchmark_ga_sa.py`, `visualization.py` | `results/` và `figures/` tái tạo được hoàn toàn |

## Chi tiết objective và constraint

Primary comparison phải bám theo implementation SA hiện tại:

```text
objective = total_lightpaths
energy_cost = p_transponder × total_lightpaths
```

Delay chỉ được report hoặc dùng làm tie-break, không cộng vào objective chính. Các constraint:

1. Route gene bảo đảm flow conservation và single-path.
2. Capacity kiểm tra riêng từng directed arc.
3. `y` được suy ra từ số lightpath genes trên từng `(u,v,path)`.
4. Final spectrum kiểm tra từng `(directed fiber, slot)`.
5. `q+` và `q-` tính bằng multiset/`Counter`, không dùng `set`, vì có thể tồn tại nhiều lightpath cùng signature.
6. Strict MBB kiểm tra `z̄ = z0 + q+`.
7. Reconfiguration distance là `|q+| + |q-| ≤ rho`.
8. Transceiver/ROADM không dùng trong primary GA–SA comparison vì SA và phần constraint Eq. (6)–(19) hiện không có chúng. Có thể giữ dưới profile mở rộng tùy chọn.

Selection nên theo Deb constraint domination:

- Feasible luôn thắng infeasible.
- Giữa hai nghiệm feasible: ít lightpath hơn thắng.
- Nếu bằng nhau: ít reconfiguration hơn, rồi delay thấp hơn làm tie-break.
- Giữa hai nghiệm infeasible: tổng violation chuẩn hóa nhỏ hơn thắng.

## Dataset và các profile

Không nên trộn các tham số mâu thuẫn giữa paper và code SA.

### Primary: `sa_repo_default`

Đọc trực tiếp từ `Cross-Layer-Optimization_Hung_HUST/config/default.yaml`:

- Optical: 10 nodes, 14 undirected pairs biểu diễn thành directed arcs.
- IP: 6 nodes, 8 undirected pairs biểu diễn thành directed arcs.
- `W=70`, `C=80`.
- Bandwidth `20–100`.
- `k=10`.
- `rho=35`.

### Secondary: `paper_table_iii`

- `W=100`, `C=80`.
- Bandwidth `10–100`.
- `k=10`.
- `rho=10` theo Table III.

Paper lại ghi `rho=35` trong phần mô tả thí nghiệm, nên manifest phải lưu rõ profile và nguồn tham số; không được âm thầm chọn một giá trị.

Schema converter mới cần chứa:

```text
schemaVersion
instanceSeed
topologySeed
demandSeed
parameters
directedOpticalLinks
directedIpLinks
ipToOpticalMap
candidateIpPaths
candidateOpticalPaths
demands
initialState:
  routing
  lightpaths:
    ipArc
    opticalPath
    slot
    width
instanceHash
```

## Kế hoạch benchmark GA–SA

### Protocol công bằng

- Cùng topology, demands, candidate path ordering và exact `z0`.
- Paired instance/algo seeds.
- Cùng số objective evaluations, không chỉ cùng runtime.
- Evaluation budget được suy ra từ cấu hình SA:

```text
B = 1 + iterations_per_temperature
        × ceil(log(Tmin/Tmax) / log(cooling_rate))
```

- Mọi local-search evaluation của GA cũng tính vào budget.
- Chạy tối thiểu 30 seed cho kết quả dùng trong paper.

### Các bộ chạy

1. Smoke test:

   - Demand levels: `8,20,50`.
   - 3 seeds.
   - Dùng để kiểm tra pipeline, không dùng kết luận khoa học.

2. Demand sweep chính:

   - `2,4,6,8,10,12,15,18,20,25,30,40,50`.
   - `rho=35`.
   - 30 paired seeds.

3. Rho sweep:

   - Demands: `20,40,60,80`.
   - Rho: `0,2,4,6,8,10,12,15,20`.
   - 30 paired seeds.

4. GA ablation:

   - Decoder First-Fit thuần.
   - Decoder + alternate optical path.
   - Decoder + local spectrum/path search.
   - Bật/tắt adaptive mutation và random immigrants.

### Metrics bắt buộc

- Initial và best number of lightpaths.
- Improvement percentage.
- `q+`, `q-`, tổng lightpath changes.
- Final feasibility và strict-MBB feasibility.
- Directed-capacity, spectrum, MBB và rho violations.
- Feasible population rate.
- Decoder/repair failure count.
- Best feasible lightpaths theo số evaluations.
- Runtime, evaluations, generation.
- GA–SA win/tie/loss; median, IQR, mean và độ lệch chuẩn.

Không đặt tiêu chí “GA phải tốt hơn SA”. Tiêu chí đúng là kết quả hợp lệ, reproducible và so sánh công bằng.

## Cấu trúc output

Trong `ga-eon-optimization/results/`:

```text
results/
├── benchmark_manifest.json
├── instances.jsonl
├── runs.csv
├── summary_by_demand.csv
├── summary_by_rho.csv
├── convergence.csv
├── ablation_summary.csv
├── validation_failures.jsonl
├── best_solutions/
└── report.md
```

Trong `figures/` tạo mới:

```text
comparison_lightpaths.png
comparison_improvement.png
comparison_runtime.png
comparison_feasibility.png
comparison_reconfiguration.png
comparison_convergence_by_evaluations.png
rho_sweep_lightpaths.png
ga_convergence_new.png
ga_diversity_new.png
ga_mbb_repairs_new.png
ga_spectrum_utilization_new.png
```

Các số liệu `130 vs 149` trong `walkthrough_after_upgrade.md` hiện chưa được code hiện tại chứng minh, nên không tái sử dụng; toàn bộ hình và kết luận phải được sinh lại từ `runs.csv`.

## Cách sử dụng dự kiến sau khi triển khai

```powershell
cd D:\workspace\Hypergiant-isp\ga-eon-optimization
python -m pip install -r requirements.txt
python converter_sa_to_ga.py --sa-repo ..\Cross-Layer-Optimization_Hung_HUST --config ..\Cross-Layer-Optimization_Hung_HUST\config\default.yaml --output-dir datasets\sa_default
python main.py optimize --input datasets\sa_default\case_20d_seed_20042.json --population 100 --eval-budget 17161 --seed 42
python -m experiments.benchmark_ga_sa --profile quick
python -m experiments.benchmark_ga_sa --profile publication --repetitions 30
python -m experiments.plot_benchmark --results-dir results --figures-dir figures
python -m unittest discover -s tests -v
```

## Tiêu chí nghiệm thu cuối cùng

- 100% unit/integration tests pass.
- Converter không còn đường dẫn tuyệt đối và deterministic theo seed.
- GA và SA row tương ứng có cùng `instanceHash` và `initial_state_hash`.
- Mọi nghiệm được ghi là feasible có tất cả violation bằng 0 và `q+ + q- ≤ rho`.
- `total_lightpaths` được đếm từ decoded allocations, không từ gene count không đồng bộ.
- Chạy lại cùng command/seed cho cùng CSV và nghiệm.
- `results/` chứa raw data, summary và validation report.
- Tất cả ảnh trong `figures/` được dựng từ CSV mới, không dùng số liệu hardcode.

Đây là plan tôi khuyến nghị dùng thay cho [implementation_plan_upgrade_GA.md](D:/workspace/Hypergiant-isp/ga-eon-optimization/implementation_plan_upgrade_GA.md), vì plan cũ chưa giải quyết shared `z0`, directed model đầy đủ, multiset reconfiguration và strict-MBB validation cho cả hai thuật toán. Chưa có file code nào được sửa trong lượt lập kế hoạch này.