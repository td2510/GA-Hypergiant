# Luồng dữ liệu động và cách tạo input

Tài liệu này mô tả **bộ giải đọc gì, biến nó thành gì, và bạn tạo input mới
bằng cách nào**. Mọi tên hàm và tên cột đều là tên thật trong code.

## 0. Hai tầng tách rời

```
Cross-Layer-Optimization_Data_Gen/Data_Generation/Output/    ← bộ SINH (repo khác)
                    │  chỉ CSV
                    ▼
ga-eon-optimization/dynamic/                                 ← bộ GIẢI (repo này)
```

**Bộ giải chỉ đọc CSV, không bao giờ import code của bộ sinh.** Module của bộ
sinh là tên phẳng (`Config`, `topology_common`, `traffic_common`…); nhét thư
mục đó vào `sys.path` sẽ làm `import config` của bất kỳ thư viện nào cũng có
thể bắt nhầm `Config.py` trên hệ tập tin không phân biệt hoa thường. Hệ quả
thực tế: thiếu repo bộ sinh thì pipeline báo lỗi rõ ràng, còn `pytest` vẫn
xanh (110/298 test chạy trên fixture tí hon).

## 1. Dataset nằm ở đâu

`dynamic/paths.py` phân giải theo thứ tự ưu tiên. **Nguồn nào được cấu hình
thì nguồn đó có thẩm quyền** — không có chuyện rơi âm thầm sang dataset khác:

| # | Nguồn | Ví dụ |
|---|---|---|
| 1 | `--dataset-root` | `--dataset-root D:/.../Output` |
| 2 | `$GA_EON_DATASET_ROOT` | biến môi trường |
| 3 | `configs/dynamic_study.json` khoá `dataset_root` | đường dẫn tương đối với repo |
| 4 | Mặc định sibling-repo | `../Cross-Layer-Optimization_Data_Gen/Data_Generation/Output` |

Thiếu file → `FileNotFoundError` liệt kê **mọi** file thiếu và **cả bốn** nơi
đã tìm.

### 13 file bắt buộc

| File | Thành gì |
|---|---|
| `Topology/Nodes/ip_nodes.csv` | `ip_nodes`, `ip_to_optical`, **`transceivers`** |
| `Topology/Nodes/optical_nodes.csv` | `optical_nodes` |
| `Topology/Links/initial_ip_links.csv` | **70 arc chính tắc** `ip_arcs` |
| `Topology/Links/optical_physical_links.csv` | **29 cạnh quang** + `length_km` |
| `Topology/Mapping/ip_optical_collocation.csv` | đối chiếu chéo với `ip_nodes` |
| `Topology/Mapping/cdn_ip_peering.csv` | `peerings` + dung lượng → greedy |
| `Topology/Mapping/end_user_ip_mapping.csv` | `user_routers` |
| `Topology/Candidate_Paths/candidate_ip_paths.csv` | **10 đường IP/khoá** → `demand_paths` |
| `Topology/Candidate_Paths/candidate_optical_paths.csv` | đường quang hạng 0 |
| `Topology/Lightpaths/baseline_optical_lightpaths.csv` | đối chiếu chặng + cờ `local` |
| `Traffict/Initial_All_Traffict/all_initial_ip_lightpath_loads.csv` | **y⁰ thật = 175** |
| `Traffict/all_dynamic_requests.csv` | **2036 request** → demand |
| `Traffict/Snapshots/snapshot_windows.csv` | *chỉ test* — đối chiếu `alg1_feasible` |

⚠️ **Bẫy:** `baseline_ip_lightpaths.csv` trông như y⁰ nhưng nó là *topo IP khởi
tạo* (1 lightpath/link = 70). y⁰ thật là **175**, ở
`all_initial_ip_lightpath_loads.csv` cột `num_lightpaths`.

**Không dùng:** `Snapshots/*_snapshot_demands.csv` (ma trận gộp 2 giờ, xoá mất
danh tính request — xem §3), `*_dynamic_traffic_matrix.csv`,
`*_initial_routing.csv`, `optical_fiber_slots.csv`.

## 2. Topology tĩnh — đọc một lần, dùng chung 12 slot

```python
from dynamic.paths import load_dataset_paths
from dynamic.topology import load_static_topology

paths = load_dataset_paths()                 # hoặc load_dataset_paths("đường/dẫn")
topo  = load_static_topology(paths, optical_k=3, optical_stretch_max=2.0)
```

| Trường `StaticTopology` | Giá trị trên dataset thật |
|---|---|
| `ip_arcs` | 70 arc **chính tắc** `(min, max)` |
| `optical_edges` | 29 cạnh **vô hướng** |
| `local_arcs` | **11** arc nội bộ PoP |
| `transceivers` | `{node: 100}` |
| `optical_paths[arc]` | index 0 = đường của bộ sinh, 1..k tự sinh |
| `candidate_ip_paths[(scope, src, dst)]` | 10 đường, 1280 khoá |
| `y0_lightpaths` | tổng = 175 |

**Ánh xạ id:** `ip_13 → 13` theo hậu tố. Id sai dạng thì **`raise`**, không rơi
về thứ tự liệt kê — rơi về thứ tự sẽ làm mọi kết quả đã lưu thành rác khi sinh
lại dữ liệu mà không có lỗi nào.

**Mô hình vô hướng:** bộ sinh giữ `num_lightpaths` mỗi IP link vô hướng và cộng
gộp tải hai chiều. Nên `ip_arcs` là 70 chứ không phải 140, và
`topo.arc_of(u, v) == topo.arc_of(v, u)`.

**Đường quang:** bộ sinh chỉ cấp **1** đường ứng viên mỗi link (vì "mọi đường
ngắn nhất bằng nhau" trên khoảng cách Euclid liên tục hầu như không bao giờ
hoà), làm gene chọn đường quang của GA thoái hoá. Ta tự sinh k-shortest, giữ
đường của bộ sinh ở index 0 ⇒ `--optical-k 1` tái lập chính xác dữ liệu gốc.

## 3. Demand — đây là lựa chọn thiết kế then chốt

Bộ sinh cung cấp **hai** dạng traffic. Bộ giải dùng dạng thứ hai:

| | Ma trận snapshot | **Tập request đang sống** ← dùng cái này |
|---|---|---|
| File | `Snapshots/*_snapshot_demands.csv` | `all_dynamic_requests.csv` |
| Số demand | ~185 cặp | **374–412 request** |
| "7 cũ + 3 mới" | ngầm, ở mức *cặp* | **tường minh** (78–86 % sống sót) |
| Single-path routing | một cặp 830 Gbps buộc đi **một** đường | mỗi request ~14 Gbps, rải được |

Ma trận snapshot gộp theo cặp (src, dst) và lấy max của 2 trung bình giờ, nên
nó **xoá mất danh tính request** — mà bài toán cuốn chiếu cần phân biệt demand
còn sống với demand mới. Nó còn tạo ra một ràng buộc giả: gộp 60 request giữa
cùng một cặp thành một demand 830 Gbps rồi ép single-path.

```python
from dynamic.requests import load_requests
from dynamic.timeline import Timeline

tl     = Timeline()                      # warm-up 126, horizon 222, 12 slot × 8 đơn vị
stream = load_requests(paths["dynamic_requests"], topo.idmap)

active = stream.active_at(tl.reopt_time(0))   # arrival <= t < end  → 374 request
events = stream.events_in(*tl.window_bounds(0))
```

`events_in` xếp **departure trước arrival** ở cùng mốc thời gian, và biên được
suy ra từ `active_at` nên không request nào bị cài hai lần hay bị mất.

## 4. Năm bước của một slot

```
① stream.active_at(tₙ)                         374 request đang sống
          │
② peering.assign_batch(...)                    TẦNG USER–CDN: tham lam chọn peering
          │                                     (ghi đè cdn_node_id của bộ sinh)
③ instance.build_slot_instance(...)            → StrictInstance
          │
④ StrictGAEngine.run()                         HAI TẦNG DƯỚI: định tuyến IP + lightpath + slot
          │
⑤ simulator.run_window(Cₙ, [tₙ, tₙ+8))         ĐÓNG BĂNG 2 giờ, đo blocking
          │
          └──► Cₙ trở thành z⁰ của slot n+1
```

### ② Tầng user–CDN (tham lam, ngoài GA)

```python
from dynamic.peering import OpticalDistanceCache, assign_batch

cache = OpticalDistanceCache(topo)       # Dijkstra (km, hops), dựng MỘT LẦN
assignment, unassignable, allocator = assign_batch(topo, cache, hypergiant_requests)
```

Điều kiện nhận **nguyên văn** của bộ sinh:
`total ≤ peering_capacity` **và** `ceil(total/50) ≤ transceivers // 2`.
Demand xếp `(-gbps, id)`, peering xếp `(khoảng_cách_km, cdn_id)`.

Request H trong CSV có sẵn `cdn_node_id` — **đó là lựa chọn của bộ sinh và bị
ghi đè**, vì chọn peering chính là việc của thuật toán.

### ③ Lắp instance

```python
from dynamic.instance import materialize_y0, build_slot_demands, build_slot_instance

y0      = materialize_y0(topo)                       # 175 gene + tự gán slot
demands = build_slot_demands(topo, cache, active)    # gồm cả bước ② ở trên
inst    = build_slot_instance(topo, demands, y0, rho=rho, slot_index=n, timeline=tl)
```

Hai chỗ dễ sai:

- **y⁰ chưa có phổ.** `baseline_optical_lightpaths.csv` để trống **toàn bộ
  154 dòng `slot_index`**. `materialize_y0` gán bằng first-fit; fiber đông nhất
  của y⁰ chỉ dùng 29/100 bước sóng nên luôn thành công (slot cao nhất thực tế
  là 28). 21 lightpath nội bộ PoP nhận `LOCAL_SLOT = -1`.
- **Dung lượng là 50 Gbps, không phải 100.** Validator so tải với
  `instance.capacity` mà **không có** hệ số utilization nào; nạp 100 sẽ
  under-provision đúng gấp đôi. Có một test riêng chỉ để khoá con số này.

### ⑤ Mô phỏng đóng băng

```python
from dynamic.simulator import AdmissionSimulator, config_from_counts

sim    = AdmissionSimulator(topo, usable_per_lp=50.0)
config = config_from_counts(n, tl.window_bounds(n), lp_count, 50.0)
state, dropped = sim.seed_window(config, demands, routing_genes)
tally  = sim.run_window(config, state, stream)
```

Luật chặn: nhận ở đường ứng viên **hạng thấp nhất** mà **mọi** arc thoả
`load + b ≤ lp_count[arc]·50 − 1e-9`. `lp_count` **đóng băng** nên dung lượng
không thể tăng trong cửa sổ. Hết 10 đường → blocked, departure của nó là no-op.

## 5. Chạy thuật toán

### Cách 1 — CLI (khuyến nghị)

```bash
python run_dynamic_study.py --slots 3 --eval-budget 800 --study-dir figures/dynamic_study/smoke
```

```bash
python run_dynamic_study.py --rho-ratios 0.05,0.10,0.15,0.20,0.30 --safety-margins 0.10 --seeds 42,43,44 --resume --study-dir figures/dynamic_study/rho_sweep
```

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/rho_sweep
```

Cờ chính: `--methods ga,greedy,y0`, `--rho-ratios`, `--safety-margins`,
`--seeds`, `--slots N`, `--eval-budget`, `--population`, `--optical-k`,
`--infeasible-policy hold|relax|abort`, `--no-warm-start`, `--resume`.

### Cách 2 — API

```python
from dynamic.study import StudyInputs, run_method

inputs = StudyInputs(topology=topo, cache=cache, stream=stream, timeline=tl,
                     dataset_hash=paths.hash())
run = run_method(inputs, "ga", rho_ratio=0.15, safety_margin=0.10,
                 seed=42, eval_budget=3000)
print(run.summary["blocking_rate_volume"], run.summary["lightpath_hours"])
```

### Kết quả

```
<study-dir>/
  manifest/dynamic_manifest.json     hash dataset, digest id map, fingerprint
  z0/{id_map.csv, z0_spectrum.csv}
  raw_results/{slots,blocks,runs}.csv
  raw_results/tasks/<run_id>.json    cho --resume
  raw_results/validation_failures.jsonl
  dynamic_*.png                      8 hình
```

## 6. Tạo input động MỚI

### 6a. Đổi mức tải / seed của bộ sinh

Trong `Data_Generation/Config.py`:

| Tham số | Mặc định | Tác dụng |
|---|---|---|
| `DYNAMIC_LOAD_FACTOR` | `0.5` | Hệ số tải ∈ [0,1]; 1.0 ≈ 10.5 Tbps |
| `MEAN_CONNECTION_BANDWIDTH_GBPS` | `14.0` | Băng thông trung bình |
| `MEAN_CONNECTION_DURATION` | `42.0` | Thời gian sống (đơn vị 15 phút) |
| `DYNAMIC_H_TRAFFIC_SHARE` | `0.70` | Tỉ lệ traffic hypergiant |
| `RANDOM_SEED` | `42` | Đổi ⇒ **mạng mới + traffic mới** |

```bash
cd ../Cross-Layer-Optimization_Data_Gen/Data_Generation
python generate_dynamic_traffic.py        # giữ topology, chỉ sinh lại traffic
python generate_snapshots.py              # bộ giải không cần, nhưng test đối chiếu thì cần
```

Giữ nguyên topology và chỉ sinh lại traffic động sẽ cho **cùng mạng, traffic
khác** — đúng cách tạo các mức tải 0.5 / 0.75 / 1.0 để so sánh.

```bash
python run_dynamic_study.py --dataset-root ../Cross-Layer-Optimization_Data_Gen/Data_Generation/Output --study-dir figures/dynamic_study/load075
```

### 6b. Đổi trục thời gian mà không đụng bộ sinh

`--timeline my_timeline.json`:

```json
{"warmup": 126.0, "horizon": 222.0, "window": 4.0, "minutes_per_unit": 15.0}
```

`window: 4` cho **24 slot × 1 giờ** thay vì 12 × 2 giờ. Ràng buộc duy nhất:
`(horizon − warmup)` phải chia hết cho `window`.

### 6c. Tự viết dataset từ đầu

Chép đúng cây thư mục và header của 13 file ở §1. Mẫu tham chiếu đầy đủ, chạy
được, nằm sẵn trong repo:

```
tests/fixtures/dynamic_mini/          # 5 node quang, 6 router, 40 request, 4 slot
tests/fixtures/make_dynamic_mini.py   # script sinh ra nó, có seed
```

```bash
python tests/fixtures/make_dynamic_mini.py --write
python run_dynamic_study.py --dataset-root tests/fixtures/dynamic_mini --timeline tests/fixtures/dynamic_mini/timeline.json --study-dir /tmp/mystudy
```

Bốn bất biến loader sẽ kiểm, vi phạm thì `raise` chứ không chạy tiếp:

1. Id khớp `^(ip|opt)_\d+$` và song ánh.
2. Mọi arc có ≥1 đường quang hợp lệ nối đúng hai đầu.
3. `ip_path` và `ip_link_path` **khớp nhau từng hop** (hai cột độc lập; lệch
   nhau thì mọi con số tải phía sau trượt theo).
4. Mọi cặp `(scope, src, dst)` mà request cần đều có đường ứng viên.

## 7. Phần nào ta tự làm vì bộ sinh không có

| # | Thứ | Vì sao |
|---|---|---|
| 1 | Gán slot phổ cho y⁰ | `slot_index` trống toàn bộ 154 dòng |
| 2 | `active_at(t)` | Bộ sinh chỉ gộp theo cửa sổ 2h, không có hàm tức thời |
| 3 | Algorithm 1 **trả về assignment** | `generate_h_demands` tự sinh demand riêng; `_greedy_feasible` chỉ trả `bool` và vứt mất assignment |
| 4 | **Giải phóng** khi request rời | `_apply_link_load` chỉ cộng, không bao giờ trừ |
| 5 | k-shortest đường quang | Bộ sinh chỉ cho 1 đường/link |
| 6 | Admission control trên cấu hình đóng băng | Khái niệm này không tồn tại trong bộ sinh |

Bản fork Algorithm 1 được đối chiếu với cột `alg1_feasible` của chính bộ sinh
trên **cả 12 cửa sổ** — đó là bằng chứng nó trung thành.
