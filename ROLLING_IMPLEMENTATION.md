# Rolling re-optimization 24h — tiến độ triển khai

Mục tiêu: cho GA chạy lặp theo thời gian trên bộ dữ liệu động của
`Cross-Layer-Optimization_Data_Gen/Data_Generation`. Cứ 2 giờ tối ưu một lần,
lấy cấu hình vừa tối ưu làm z⁰ cho lần sau; giữa hai lần mạng đứng yên trong
khi request đến/rời tự nhiên (blocking được đo).

File này là điểm resume nếu phiên làm việc bị ngắt giữa chừng.

## ✅ HOÀN TẤT — kết quả ở [RESULTS.md](RESULTS.md)

Toàn bộ M0–M8 đã xong. Lưới đầy đủ đã chạy: quét ρ (5 giá trị × 3 seed) và
quét biên an toàn (6 giá trị). Bảng kết quả, hình và phần tái lập nằm trong
[RESULTS.md](RESULTS.md); luồng dữ liệu và cách tạo input nằm trong
[DYNAMIC_DATA_FLOW.md](DYNAMIC_DATA_FLOW.md).

Ba kết quả chính:

1. **GA tốt hơn tham lam trên cả hai trục**: ít hơn 9.3 % lightpath và chặn ít
   hơn 40 % lưu lượng. Không tái tối ưu thì chặn **54.8 %**.
2. **ρ bão hoà tại `r = 0.15`**; `r = 0.20` và `0.30` cho kết quả giống hệt
   nhau tới từng con số. Dưới `r = 0.10` có một vùng chuyển tiếp mà kết quả
   phụ thuộc seed (3.91 %–14.88 %), nên **một seed sẽ cho kết luận sai**.
3. **Biên an toàn là đòn bẩy mạnh**: `+7 %` lightpath giảm `−53 %` blocking,
   nhưng **sụp đổ hoàn toàn** từ `s ≥ 0.20`.

### Đính chính một kết luận trung gian

Báo cáo giữa chừng kết luận "biên an toàn hầu như không mua được gì". Sai —
phép so đó chạy **khi ràng buộc MBB-transceiver còn bật**, ở đó biên an toàn
làm tăng lightpath nên làm chặt chính ràng buộc đó, hai hiệu ứng triệt tiêu
nhau. Với mô hình paper, biên an toàn rất hiệu quả (Bảng 3 trong RESULTS.md).

## ⏸ Điểm dừng cũ (đã vượt qua)

Tạm dừng ngày 2026-10-30. **Toàn bộ code đã xong và commit (14 commit), 298
test xanh, cây git sạch.** Pipeline chạy được đầu-cuối trên dữ liệu thật và đã
sinh ra một bộ kết quả pilot đầy đủ.

### Đang dang dở

**Duy nhất một việc: xử lý 4–6 slot `held` rồi chạy lưới đầy đủ.** Chưa chạy
lưới vì một bảng kết quả có 4–6 slot held không phát biểu được gì sạch về ρ.

Một chẩn đoán đã bị **huỷ giữa chừng** khi tạm dừng: so ngân sách evaluation
3000 / 8000 / 20000 trên cả 12 slot (`/tmp/budget.txt`, không có kết quả). Nếu
chạy lại thì nó mất ~50 phút.

### Thứ tự nên làm khi quay lại

Ba giả thuyết về nguyên nhân slot `held`, xếp theo **chi phí kiểm tăng dần** —
nên làm 2 và 3 trước vì rẻ hơn nhiều:

1. **Biên an toàn đối kháng transceiver** (rẻ nhất). `margin = 0.10` cấp thêm
   10 % lightpath, mỗi lightpath tốn 2 transceiver, nên nó tự làm chặt ràng
   buộc MBB-transceiver. Chạy lại pilot với `--safety-margins 0.0` và đếm
   `slots_held`. ~10 phút.
2. **Chính sách `hold` tự khoá**. Chạy `--infeasible-policy relax`. Về vận
   hành `relax` có lẽ đúng hơn: nới ρ tạm thời ở một slot còn hơn để mạng
   đứng yên và kẹt vĩnh viễn. ~10 phút.
3. **Ngân sách evaluation quá nhỏ** (đắt nhất). Chỉ kiểm nếu 1 và 2 không giải
   thích được.

Lệnh cho giả thuyết 1 và 2:

```bash
python run_dynamic_study.py --study-dir figures/dynamic_study/diag_margin0 --rho-ratios 0.10,0.20 --safety-margins 0.0 --seeds 42 --eval-budget 3000 --methods ga
```

```bash
python run_dynamic_study.py --study-dir figures/dynamic_study/diag_relax --rho-ratios 0.10,0.20 --safety-margins 0.10 --seeds 42 --eval-budget 3000 --methods ga --infeasible-policy relax
```

Sau khi `slots_held` về 0 (hoặc hiểu rõ vì sao không thể), chạy hai phép quét
1 chiều của plan:

```bash
python run_dynamic_study.py --rho-ratios 0.05,0.10,0.15,0.20,0.30 --safety-margins 0.10 --seeds 42,43,44 --resume --study-dir figures/dynamic_study/rho_sweep
```

```bash
python run_dynamic_study.py --rho-ratios 0.15 --safety-margins 0.0,0.05,0.10,0.15,0.20,0.30 --seeds 42,43,44 --resume --study-dir figures/dynamic_study/safety_sweep
```

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/rho_sweep
```

⚠️ **Trước khi chạy lưới đầy đủ, nới `.gitignore`.** Pattern hiện tại là
`figures/dynamic_study/raw_results/`, không khớp thư mục con như
`figures/dynamic_study/rho_sweep/raw_results/`. Pilot (3.5 MB) được commit có
chủ đích làm kết quả tham chiếu, nhưng lưới đầy đủ (5 ρ × 6 s × 3 seed) sẽ
phình rất nhanh — đổi thành `figures/dynamic_study/**/raw_results/tasks/`.

### Những gì KHÔNG cần làm lại

- Golden snapshot của hành vi GA đã chốt và đã được dùng để chứng minh mọi
  refactor không đổi hành vi. Chỉ sinh lại khi **cố ý** đổi hành vi tìm kiếm,
  và khi đó phải diff để xác nhận đúng những trường dự kiến mới đổi.
- Pilot đã commit cả task file, nên `--resume` trên
  `figures/dynamic_study/pilot` dùng lại được ngay, không phải chạy lại.

## Quyết định đã chốt

| # | Quyết định |
|---|---|
| D1 | Demand = **tập request đang sống tại t** (`arrival ≤ t < end`), không dùng ma trận snapshot gộp 2h |
| D2 | Tầng user–CDN (chọn peering) = **tham lam** (Algorithm 1), ngoài GA |
| D3 | Hai tầng dưới (định tuyến IP + lightpath/RSA) = **GA** nhánh `strict_*` |
| D4 | Giữa hai lần tối ưu: **không mở lightpath**, hết chỗ thì **blocked** và được đếm |
| D5 | Slot 0 bootstrap `ρ = RHO_UNLIMITED` (loại khỏi kết quả); slot 1–11 `ρ = ⌈r·\|L_{n-1}\|⌉`, quét `r ∈ {0.05, 0.10, 0.15, 0.20, 0.30}` |
| D6 | Phạt đổi đường flow đang chạy: tham số `δ`, **mặc định 0** |
| D7 | Baseline: **cả hai** — `y0-frozen` và `greedy-incremental` |
| D8 | Đường quang ứng viên: **tự sinh k-shortest**, `k=3`, chặn giãn `≤ 2.0×` |
| D9 | Chưa chạy SA đợt này |
| D10 | **Mô hình lightpath vô hướng**, trung thành bộ sinh: 1 lightpath trên `{u,v}` = 50 Gbps dùng chung hai chiều |
| D11 | Pilot trước (1 seed × 2 ρ), rồi lưới đầy đủ |

Hai quyết định phụ: request bị chặn **được cứu** ở lần tối ưu kế tiếp (nên bảo
toàn phát biểu bằng Gbps·đơn-vị-thời-gian, không phải số request);
`RHO_UNLIMITED = 10**9` chứ không `float("inf")` vì `StrictInstance.rho` làm `int(...)`.

## Số liệu nền (đã đo trên bộ data thật)

- Request đang sống tại 12 mốc: **374–412**, giữ lại **78–86 %** mỗi slot, tải 5.35–5.87 Tbps.
- y⁰ = **175 lightpath**; slot 0 cần ~239–291 ⇒ **bắt buộc bootstrap `ρ=∞`**.
- Shortest-path ngây thơ: 239–259 LP nhưng **113/100 transceiver** ở `ip_14` ⇒ **INFEASIBLE**.
  Tham lam có ý thức transceiver: 267–286 LP, 46–50/100 ⇒ khả thi.
  **Tiêu chí thành công: GA đạt feasible với `|L| < 267–286`.**
- `q⁺+q⁻` thực tế giữa hai slot: 54–64 ⇒ `r` cần ≈ 0.19–0.22 (cận trên).
- Blocking cửa sổ đầu: y⁰-frozen **58.1 %**, tham lam **25.7 %**.
- Biên an toàn `s`: `s=0.05` → +4.8 % lightpath nhưng blocking **25.7 % → 12.2 %**.
- `decode+validate` ở quy mô mới: **1.33 ms/evaluation** ⇒ ngân sách không phải nút thắt.
- Đồ thị quang: 11/70 IP link **nội bộ PoP**, 57/59 link liên-PoP có ≥5 đường.

## Mốc

| Mốc | Nội dung | Trạng thái |
|---|---|---|
| **M0** | Golden snapshot hành vi GA + test ổn định hash dataset | ✅ **xong** |
| **M1** | `dynamic/{paths,ids,timeline,topology,requests}.py` + fixture tí hon | ✅ **xong** |
| **M2** | `strict_eon`/`strict_decoder`: transceiver, local_collocation, reroute, rank có trọng số, linkModel vô hướng | ✅ **xong** |
| **M3** | `dynamic/peering.py` + test đối chiếu `alg1_feasible` | ✅ **xong** |
| **M4** | `dynamic/instance.py` (vật chất hoá z⁰) | ✅ **xong** |
| **M5** | `dynamic/simulator.py` + test bảo toàn | ✅ **xong** |
| **M6** | `strict_rolling.py` + `strict_warm_start.py` + baselines + metrics + runner | ✅ **xong** |
| **M7** | `strict_ga.py`: lower bound, biên an toàn, warm-start, churn hook | ✅ **xong** (gộp vào M6a vì M6 phụ thuộc) |
| **M8** | Biểu đồ + quét `r`/`s` + lưới đầy đủ | ✅ **xong** — xem [RESULTS.md](RESULTS.md) |

## M0 — đã làm gì

Nhánh strict trước đây **không có một golden test nào**: trong 7 file test chỉ 2
file chạm `strict_*`, và không snapshot nào trong `tests/snapshots/` phủ nó. Các
phép sửa sắp tới ở `strict_ga.py` (tách công thức capacity dùng chung cho repair
và surrogate, tái cấu trúc `_adaptive_parameters`, hook `_initial_population`)
được lập luận là "đồng nhất theo cấu trúc" — nhưng lập luận bằng mắt không phải
bằng chứng.

Đã thêm (thuần bổ sung, không sửa file nguồn nào):

- `tests/strict_golden.py` — 4 case GA tất định (`tiny_reference`,
  `threshold_guided`, `grouped_complete`, `grouped_beam`), ghi lại quỹ đạo tìm
  kiếm đầy đủ **và digest trạng thái RNG của engine**. Digest RNG là công cụ sắc
  nhất: nó gãy khi có bất kỳ lần rút ngẫu nhiên thừa hoặc thiếu.
- `tests/snapshots/strict_ga_golden.json` — sinh trên code **chưa sửa**.
- `tests/test_strict_ga_golden.py` — khoá snapshot, cộng thêm: capture lặp lại
  trong cùng tiến trình phải trùng, và capture không được chạm `random` toàn cục.
- `tests/test_strict_instance_schema.py` — với **116 instance đã commit** trong
  `datasets/` và `results/instances/`: `assign_hashes` tái tạo đúng hash đã lưu,
  **và `instance_to_dict` tái tạo đúng payload từng khoá**. Đây là bằng chứng cho
  mẹo ổn định hash sắp dùng ở M2 (chỉ phát khoá mới khi khác mặc định).
- `tests/generate_snapshots.py` — thêm cờ `--only` để sinh lại một snapshot mà
  không ghi đè 15 snapshot legacy.

Giá trị chốt được (để đối chiếu sau M2/M7):

| case | LP | feasible | evaluations | generations | lower bound |
|---|---|---|---|---|---|
| `tiny_reference` | 1 | True | 6 | 40 | 0 |
| `threshold_guided` | 3 | True | 43 | 40 | 3 |
| `grouped_complete` | 3 | True | 71 | 40 | 3 |
| `grouped_beam` | 3 | True | 62 | 40 | 3 |

⚠️ **Lưu ý cho M7.** Sửa cận dưới (G3) là thay đổi hành vi **có chủ đích**, nên
nó *sẽ* làm đổi golden ở các trường `lightpath_lower_bound`,
`gap_to_lower_bound`, `optimality_certified`, `evaluations_to_bound`. Dự kiến
`tiny_reference` đổi `0 → 1` (cận dòng chảy `⌈80/80⌉ = 1`), ba case còn lại giữ
`3`. Khi sinh lại golden ở M7 **phải diff và xác nhận chỉ đúng những trường đó
đổi**, còn `rng_state_sha256` và toàn bộ `history_*` phải y nguyên. Nếu digest
RNG đổi thì refactor đã làm hỏng quỹ đạo tìm kiếm.

## M1 — đã làm gì

Package `dynamic/` nạp bộ dữ liệu động. **Chỉ đọc CSV, không import code bộ
sinh** — module của nó là tên phẳng (`Config`, `topology_common`, …) và trên
Windows việc nhét thư mục đó vào `sys.path` làm `import config` của bất kỳ thư
viện nào cũng có thể bắt nhầm.

| Module | Vai trò |
|---|---|
| `dynamic/paths.py` | Phân giải vị trí dataset, 13 file bắt buộc + 3 tuỳ chọn, hash nội dung |
| `dynamic/timeline.py` | Số học cửa sổ: warm-up 126, horizon 222, 12 slot × 8 đơn vị |
| `dynamic/ids.py` | `ip_13 → 13` theo hậu tố, song ánh, có lưu + digest |
| `dynamic/topology.py` | 70 arc chính tắc, 29 cạnh quang, k-shortest đường quang, 11 local arc |
| `dynamic/requests.py` | `active_at(t)`, `events_in(t0,t1)` |

Quyết định đáng ghi lại:

- **Nguồn nào được cấu hình thì nguồn đó có thẩm quyền.** Ban đầu tôi để
  `resolve_dataset_root` dò lần lượt rồi rơi về mặc định; test phát hiện điều
  đó nghĩa là `--dataset-root sai/đường/dẫn` sẽ âm thầm chạy trên dataset khác
  và gán kết quả cho đầu vào sai. Giờ chỉ vị trí sibling-repo mặc định mới là
  fallback thật.
- **Ánh xạ id lấy hậu tố số, id sai dạng thì `raise`.** Rơi về thứ tự liệt kê
  sẽ làm mọi kết quả đã lưu thành rác mà không có lỗi nào.
- **Chéo kiểm `ip_path` vs `ip_link_path`.** Hai cột độc lập trong dataset; nếu
  một lần sinh lại làm chúng lệch nhau thì mọi con số tải phía sau trượt theo.
  Loader đối chiếu từng hop và `raise` khi lệch (có test với CSV bị bóp méo).
- **Đường quang:** index 0 luôn là đường của bộ sinh ⇒ `optical_k=1` tái lập
  chính xác dữ liệu gốc. Trên dataset thật, `k=3` + chặn giãn `2.0×` cho
  `{1 đường: 20 arc, 2: 5, 3: 45}` — 20 arc một đường gồm 11 local và 9 link
  một-hop mà mọi đường vòng đều vượt ngân sách giãn.

Fixture tí hon `tests/fixtures/dynamic_mini/` (sinh bởi `make_dynamic_mini.py`,
CSV được commit): 5 node quang / 6 fiber, 6 router / 7 IP link **trong đó
ip_4–ip_5 cùng PoP** để phủ `local_collocation`, 10 transceiver, 2 HG × 2
peering, 40 request, 4 slot, **y⁰ = 9 lightpath cố ý thiếu** để blocking thật
sự xảy ra.

Kiểm chứng trên dataset thật, khớp từng con số đã đo trước đó: 70 arc, 29 cạnh
quang, 11 local arc, y⁰ = 175, 12 user router, mọi khoá đường ứng viên đều có
đúng 10 đường, **0 lỗ hổng** cho mọi cặp (peering, user router), và tập request
đang sống tái lập đúng 374/371/…/412 với tải 5353/5403/…/5810 Gbps.

Suite: **120 passed** khi có dataset, **110 passed + 10 skipped** khi không —
tức CI vẫn xanh mà không cần repo bộ sinh.

## M2 — đã làm gì

Mở rộng mô hình lõi. **Mọi tính năng mới mặc định tắt, và khi tắt thì hành vi
giống hệt tới từng bit** — chứng minh bằng golden của M0.

| Thay đổi | Chi tiết |
|---|---|
| 🐛 **local_collocation** | `_assign_new` trả `LOCAL_SLOT = -1` cho arc nội bộ PoP thay vì `None`. Trước đó 11/70 link sinh `decode_failure` nên **không nghiệm nào có thể feasible**. Lightpath nội bộ không chiếm bước sóng nhưng vẫn tiêu 2 transceiver và vẫn vào `q⁺/q⁻`. |
| **Transceiver** | `_transceivers` + `_mbb_transceivers` (peak trên `z⁰ ∪ q⁺`). Ràng buộc **cứng**. `transceivers` rỗng = không áp ⇒ instance cũ không đổi. |
| **Reroute** | `_reroutes` đếm demand có trong `previous_routes` mà đổi đường. **Mềm** — chỉ vào objective, không vào `feasible` hay `violation_score`. |
| **Objective có trọng số** | `objective_cost = α·LP + γ·dist + δ·reroute`. Với mặc định `α=1, γ=δ=0` thì `1.0*n` chính xác và `+0.0` không đổi gì ⇒ `rank()` ra **đúng tuple cũ**, không cần rẽ nhánh. |
| **linkModel vô hướng** | `arc_lookup()` nhận hop cả hai chiều, dùng chung bởi validator **và** engine nên không thể lệch nhau. |
| **Cache** | `baseline_signatures()` được cache (trước bị gọi 3 lần/evaluation). |
| **Cận dưới** | `flow_lightpath_lower_bound` + `lightpath_lower_bound(mode)` đặt trong `strict_eon` để engine, `sa_row` và controller không báo số khác nhau. Chưa nối vào engine (M7). |
| **Schema** | `instance_to_dict` chỉ phát khoá mới khi khác mặc định ⇒ v2 giữ nguyên; v3 chỉ khi có extras. |

### Bằng chứng không đổi hành vi

Diff golden sau toàn bộ M2: **40 khác biệt, 100 % là khoá MỚI trong
`report`, 0 trường bị đổi giá trị.** `rng_state_sha256`, toàn bộ `history_*`
và số evaluation giống hệt ở cả 4 case. Hash của **116 instance đã commit**
không đổi.

### Hai lỗi mô hình vô hướng mà chỉ chạy thật mới lộ ra

Chạy validator trên y⁰ thật cho **147 mapping violation**. Nguyên nhân: dataset
liệt kê mỗi fiber một lần (dạng chính tắc) nhưng lightpath đi qua nó theo cả
hai chiều.

1. `optical_edges_for` trả hop thô ⇒ hop `(15,4)` không khớp cạnh `(4,15)`.
2. Nghiêm trọng hơn: hai lightpath đi **ngược chiều** trên cùng sợi cáp rơi vào
   hai khoá khác nhau trong bản đồ chiếm dụng ⇒ **đụng độ bước sóng không bị
   phát hiện**.

Sửa: `optical_edges_for` chuẩn hoá cạnh khi `linkModel="undirected"`, và
`_mapping` dùng chính hàm đó thay vì tự `zip` lại. Có test khoá cả hai.

### Kiểm chứng trên dữ liệu thật (y⁰, 374 demand tại t=126)

```
decode_failures 0 | mapping 0 | spectrum 0 | mbb_spectrum 0 | transceiver 0
capacity_violations 26, excess 5165 Gbps   <- đúng: y⁰ 175 LP không chở nổi 5.3 Tbps
reconfiguration_distance 0                 <- z⁰ decode về chính nó
local_lightpaths 21
lower bound 226 (flow)                     <- công thức cũ cho 0
```

Suite: **153 passed**.

## M3 — đã làm gì

`dynamic/peering.py`: fork Algorithm 1 cho tầng user–CDN. Request H chỉ nêu HG
và router người dùng; **chọn peering nào là một quyết định**, và module này ra
quyết định đó bằng tham lam, bên ngoài GA. Chỉ sau bước này request mới trở
thành demand có nguồn cụ thể để GA định tuyến.

Fork chứ không gọi, vì cả hai bản gốc đều không dùng được:
`generate_h_demands` tự sinh demand riêng và không nhận tham số;
`_greedy_feasible` chỉ trả `bool`, **vứt mất assignment**, và dựng lại cache
Dijkstra mỗi lần gọi. Bản fork thêm hai thứ cả hai đều thiếu: **trả về
assignment** và **giải phóng được** khi kết nối kết thúc.

- Điều kiện nhận **nguyên văn**: `total ≤ capacity` và
  `ceil(total/50) ≤ transceivers // 2`.
- Thứ tự theo `generate_h_demands` (tất định): demand `(-gbps, id)`, peering
  `(khoảng_cách, cdn_id)`. `_greedy_feasible` xếp peering chỉ theo khoảng cách
  nên phụ thuộc thứ tự dòng CSV khi hoà.
- `OpticalDistanceCache` dựng **một lần cho cả study** thay vì mỗi lần gọi.
- `PeeringAllocator.release` kẹp về 0 thay vì tin vào số học dấu phẩy động —
  cộng/trừ lặp lại sẽ trôi vĩnh viễn.

**Không viết `genbridge.py`.** Cột `alg1_feasible` trong `snapshot_windows.csv`
*chính là* đầu ra Algorithm 1 của bộ sinh, nên đối chiếu với nó kiểm chứng bản
fork đầy đủ mà không cần bộ máy import nào. Test khớp **cả 12 cửa sổ**, và
thêm một test nữa cho thứ pipeline thật sự dùng: tập request đang sống ở cả 12
slot đều gán được, max peering utilization < 1.0.

Suite: **170 passed**.

## M4 — đã làm gì

`dynamic/instance.py` lắp `StrictInstance` cho một slot. Chỉ `demands`,
`demand_paths`, `baseline` và `rhoLimit` đổi giữa các slot.

- **`materialize_y0`** — bộ sinh để **trống toàn bộ 154 dòng `slot_index`**, nên
  175 lightpath phải được gán slot trước khi dùng làm z⁰. First-fit tất định là
  đủ: fiber đông nhất của y⁰ chỉ dùng 29/100 bước sóng, và thực tế slot cao
  nhất là **28**. 21 lightpath nội bộ PoP nhận `LOCAL_SLOT`.
- **`build_slot_demands`** — gán peering tham lam trước, rồi mới thành
  `DemandSpec`. Đường ứng viên lấy theo `scope` của chính request (BG hay HG),
  vì luật trung chuyển khác nhau. `cdn_node_id` ghi trong CSV là lựa chọn của
  bộ sinh và **bị ghi đè**.
- **`build_slot_instance`** — nạp `lightpathCapacityGbps = 50.0` chứ không phải
  100. Đây là **G4**: validator so tải với `instance.capacity` mà không có hệ số
  utilization nào, nên nạp 100 sẽ under-provision đúng gấp đôi **và không test
  nào hiện có bắt được** — vì thế có một test riêng chỉ để khoá con số này.
- Persistence z⁰ ra CSV + đọc lại.

Kiểm chứng trên dữ liệu thật, **cả 12 slot**: 374–412 demand, 0 request bị rớt,
z⁰ decode với 0 vi phạm decode/mapping/spectrum/transceiver và
`reconfiguration_distance = 0`, chỉ còn vi phạm capacity — đúng lý do slot 0
phải là bootstrap. `schemaVersion` của instance động là **3**, hash round-trip
qua `save_instance`/`load_instance` khớp.

Suite: **190 passed**.

## M5 — đã làm gì

`dynamic/simulator.py`: admission control trên cấu hình **đóng băng**. Giữa hai
lần tối ưu không lightpath nào được mở hay gỡ; request mới không tìm được
đường còn chỗ thì bị **chặn và đếm**. Đây chính là thứ tạo ra khoảng cách giữa
offered load và throughput.

**Một bộ mô phỏng dùng chung cho cả ba phương pháp** — mỗi phương pháp chỉ có
một việc là sinh ra `FrozenConfig` + route cho demand đang sống. Dùng chung là
điều kiện để ba đường trên cùng một trục so sánh được.

Luật chính xác: nhận ở đường ứng viên **hạng thấp nhất** mà **mọi** arc thoả
`load + b ≤ lp_count[arc]·50 − 1e-9`. Hết 10 đường thì blocked, **không thử lại
trước lần tối ưu kế tiếp**, và departure của nó là no-op.

Ba chi tiết dễ sai đã được khoá bằng test:

1. **Departure của request bị chặn phải là no-op.** Nếu trả lại băng thông nó
   chưa bao giờ chiếm thì sẽ giải phóng dung lượng không tồn tại và cho request
   kế tiếp vào bằng chỗ ảo.
2. **Request H bị chặn phải hoàn lại chỗ peering đã đặt tạm**, nếu không
   allocator trôi dần.
3. **Bảo toàn tính bằng Gbps·đơn-vị-thời-gian**, không phải số request, vì một
   request bị chặn vẫn là traffic được chào. `offered_records` giữ cả những
   request không ai định tuyến được.

Kiểm chứng trên dữ liệu thật, cửa sổ đầu với y⁰-frozen: **182/374 demand không
cài đặt nổi ngay tại thời điểm tối ưu**, blocking **52 %** theo tải, và
`offered == carried + blocked` đúng tới 1e-6 ở cả 12 cửa sổ.

Suite: **205 passed**.

## M6 + M7 — đã làm gì

Ba commit: `M6a` (hỗ trợ engine), `M6b` (chuỗi slot), `M6c` (chạy đầu-cuối).

### Sửa cận dưới — thay đổi hành vi **có chủ đích** duy nhất

`max(0, |z⁰| − ρ)` giả định nghiệm tối ưu ít lightpath hơn trạng thái ban đầu.
Đúng với bài toán một thời điểm (z⁰ được over-provision), **sai hẳn khi tải
tăng**: trên bộ data động công thức cũ cho **0** còn cận dòng chảy cho **226**.
Giờ lấy max của hai cái, và `ga_refinement.sa_row` dùng chung hàm thay vì tính
lại — trước đó GA và SA trong cùng `runs.csv` mang bound khác nhau cho cùng
instance. Chạm cận dưới chỉ là tối ưu khi không có gì khác được tính vào hàm
mục tiêu, nên `stop_on_bound` / `evaluations_to_bound` / `objective_certified`
đều bị gate theo trọng số.

Diff golden sau toàn bộ: **4 khác biệt, đều thuộc nhóm cận dưới trên
`tiny_reference`, 0 trường khác đổi**; RNG digest, history rank, mutation rate,
immigrant count, số evaluation giống hệt ở cả 4 case. Đây là bằng chứng rằng
việc tách `_required_from_loads` (nằm trên hot path của surrogate) và tái cấu
trúc `_adaptive_parameters` không đổi hành vi.

### Điểm đúng-sai quan trọng nhất của chuỗi

**z⁰ của slot n phải dựng từ `previous_decoded.allocations`, không phải
`chromosome.lightpaths`.** `baseline_signatures()` chỉ giữ gene có slot, mà
`_repair` tự do tạo gene `slot_hint=None` để decoder gán. Chain từ gene thô sẽ
làm mọi lightpath như vậy biến mất khỏi z⁰ ⇒ q⁻ đếm thiếu, ρ tiêu thiếu, và
|L| truyền sang slot sau bị sai. Có test dựng đúng tình huống đó.

### Ba lỗi chỉ lộ ra khi chạy thật — GA mù transceiver

Chạy chuỗi trên dữ liệu thật thì **mọi slot đều `held`**: GA không tìm nổi
nghiệm feasible. Chẩn đoán cho thấy `repair` ra nghiệm **260 lightpath, 0 vi
phạm capacity, nhưng thừa 9 transceiver ở đúng một hub** — và không bộ phận
nào của tìm kiếm nhìn thấy điều đó.

1. **Surrogate mù transceiver** ⇒ không toán tử nào có gradient để định tuyến
   vòng qua hub. Đã đưa độ vượt vào số hạng dẫn đầu. Phải **gộp vào** số hạng
   đó chứ không đặt trước nó: sáu chỗ gate bằng `score[0] < current[0]` với
   nghĩa "rẻ hơn hẳn", nên một trường dẫn đầu riêng biến phép so thành `0 < 0`
   và **âm thầm từ chối mọi đề xuất** — golden bắt được đúng lỗi này.
2. **`_target_arcs` mù transceiver** ⇒ đã ưu tiên arc chạm router quá tải.
3. **`violation_score` chỉ đếm SỐ NÚT vi phạm, không đếm ĐỘ LỚN** ⇒ `rank()`
   không phân biệt excess 23 với excess 15, quần thể mất sạch áp lực chọn lọc
   và trôi ngẫu nhiên. Đã thêm số hạng độ lớn, đúng vai trò `capacity_excess`
   vốn đã có.

Sau đó vẫn `held` ở slot ≥1, và quét ρ cho thấy kết quả **giống hệt nhau với
mọi ρ từ 38 đến 200** với `q⁺+q⁻ = 28` — tức **ρ không phải ràng buộc chặn**.
Thủ phạm là **transceiver ở trạng thái transient MBB**: trong lúc `z⁰ ∪ q⁺`
cùng tồn tại, một router thiếu 2 transceiver. Surrogate chỉ nhìn trạng thái ổn
định. Đã thêm ước lượng transient `max(z⁰_arc, required_arc)`.

Cả ba đều **bằng 0 khi không cấu hình giới hạn transceiver**, nên golden không
đổi và mọi instance một-thời-điểm vẫn chấm điểm y như cũ.

### Kết quả trên dữ liệu thật

Slot 0, so với tiêu chí nghiệm thu §3.3:

| | lightpath | feasible |
|---|---|---|
| Shortest-path ngây thơ | 239 | ❌ (113/100 transceiver) |
| Tham lam có ý thức transceiver | 267 | ✅ |
| **GA** | **250** | ✅ |

Chuỗi 6 slot, `r = 0.15`, margin 0:

| slot | ρ | LP | q⁺+q⁻ | gap | churn |
|---|---|---|---|---|---|
| 0 (bootstrap) | ∞ | 251 | 136 | 17 | – |
| 1 | 38 | 261 | **38** (chạm trần) | 25 | 0.31 |
| 2 | 40 | 254 | 37 | 21 | 0.31 |
| 3 | 39 | 273 | 35 | 24 | 0.33 |
| 4 | 41 | 272 | 17 | 24 | 0.31 |
| 5 | 41 | 278 | 20 | 25 | 0.27 |

~23 giây mỗi slot ở ngân sách 3000 evaluation.

### Công bằng khi so sánh

Lần chạy đầu-cuối đầu tiên lộ ra GA loại slot 0 khỏi tổng hợp còn baseline thì
không ⇒ `offered` khác nhau (461 vs 375 Gbps·giờ) và **không so sánh được**.
Slot 0 giờ bị loại với mọi phương pháp: đó là cửa sổ đưa mạng từ y⁰ lên mức
tải quan sát. Ngoài ra chỉ GA phản ứng với ρ / biên an toàn / seed, nên
baseline chạy một lần thay vì một lần mỗi ô của lưới quét.

## Chẩn đoán slot `held` — kết quả

Ba giả thuyết đã nêu, kiểm theo thứ tự chi phí tăng dần.

### GT2 — biên an toàn đối kháng transceiver: **đúng một phần**

| cấu hình | LP-giờ | blocking | meanLP | held |
|---|---|---|---|---|
| r=0.10, s=0.10 | 6806 | 4.2 % | 309.4 | **4** |
| r=0.10, **s=0** | 6188 | 4.5 % | 281.3 | **2** |
| r=0.20, s=0.10 | 6658 | 5.4 % | 302.6 | 6 |
| r=0.20, **s=0** | 6026 | 7.7 % | 273.9 | 6 |

Bỏ biên an toàn giảm held 4→2 ở `r=0.10` (đúng cơ chế: mỗi lightpath thêm vào
tốn 2 transceiver nên biên an toàn tự làm chặt MBB-transceiver), nhưng không
đổi gì ở `r=0.20`.

**Kết quả ngoài dự kiến, và nó bác bỏ chính ước lượng trong plan.** Ở `r=0.10`,
bỏ biên an toàn cho **ít lightpath hơn hẳn (281 vs 309) mà blocking gần như
không đổi (4.5 % vs 4.2 %)**. Ước lượng ở §3.5 (s=0.05 giảm blocking 25.7 %→
12.2 %) được đo trên một *heuristic tham lam*; khi bộ tối ưu đã rải tải tốt thì
nó **tự có headroom**, và biên an toàn chỉ còn là chi phí thuần. Biên an toàn
trước đây đang bù cho một baseline kém chứ không giải quyết vấn đề thật.
⇒ **`s = 0` là mặc định đúng**, và phép quét `s` mất phần lớn ý nghĩa như một
đóng góp; vẫn chạy để có số liệu nhưng phải trình bày đúng điều nó cho thấy.

### GT3 — chính sách `relax`: **cải thiện nhỏ, và nó tìm ra một bug**

| cấu hình | LP-giờ | blocking | meanLP | held |
|---|---|---|---|---|
| r=0.10, s=0, hold | 6188 | 4.5 % | 281.3 | 2 |
| r=0.10, s=0, **relax** | 6166 | **4.2 %** | 280.3 | **1** |
| r=0.20, s=0, hold | 6026 | 7.7 % | 273.9 | 6 |
| r=0.20, s=0, **relax** | 6026 | 7.7 % | 273.9 | 6 (relax không cứu được slot nào) |

**Bug được phát hiện nhờ chẩn đoán này** (đã sửa, commit `505e904`): với
`policy="relax"`, khi mọi lần nới ρ đều thất bại thì cả nhánh `abort` lẫn
`hold` đều không kích hoạt — cả hai đều kiểm tên policy — nên nó rơi xuống
return bình thường với `status=solved` nhưng `feasible=False`, và slot sau
chained từ một cấu hình **chưa bao giờ hiện thực hoá được**. Pilot và chẩn
đoán GT2 dùng `policy=hold` nên không bị ảnh hưởng.

### GT1 — ngân sách evaluation: **bác bỏ**

Chạy GA trên slot 4 (`r=0.20`) với **bốn giá trị ρ trên cùng một z⁰**:

| ρ | LP | feasible | q⁺+q⁻ | capV | txV | **mbbTX** | **mbbEx** |
|---|---|---|---|---|---|---|---|
| 55 | 276 | ❌ | 31 | 0 | 0 | **1** | **2** |
| 110 | 276 | ❌ | 31 | 0 | 0 | **1** | **2** |
| 300 | 276 | ❌ | 31 | 0 | 0 | **1** | **2** |
| 100 000 (vô hạn) | 276 | ❌ | 31 | 0 | 0 | **1** | **2** |

Giống hệt nhau tới từng con số. ρ **hoàn toàn không liên quan**, và giả thuyết
"ρ lớn làm tìm kiếm đi xa z⁰ nên MBB transient phình" nêu ở trên là **sai** —
GA hội tụ về đúng một điểm bất kể ρ. Thủ phạm duy nhất: **MBB-transceiver,
đúng một router thiếu đúng 2 transceiver trong lúc chuyển đổi.**

### Nguyên nhân thật: một lựa chọn mô hình của chính tôi

Paper chỉ ràng buộc **phổ** trong transient (*"the temporary configuration must
satisfy spectrum feasibility before any old lightpath is removed"*). Kiểm
transceiver trong transient là **tôi tự thêm** theo phép loại suy — đúng về vật
lý (lightpath mới cần transceiver trước khi gỡ cái cũ) nhưng vượt ngoài mô hình
paper, và nó **đang định đoạt toàn bộ kết quả**.

Đã biến thành công tắc tường minh (`--no-mbb-transceivers`, commit `92b27c5`).
Giới hạn transceiver ở trạng thái ổn định vẫn giữ trong cả hai chế độ.

**Hiệu ứng (r ∈ {0.10, 0.20}, s=0, policy=hold, 12 slot):**

| chế độ | LP-giờ | blocking | meanLP | **held** |
|---|---|---|---|---|
| MBB-transceiver **bật** (của ta), r=0.10 | 6188 | 4.5 % | 281.3 | 2 |
| MBB-transceiver **bật**, r=0.20 | 6026 | 7.7 % | 273.9 | 6 |
| MBB-transceiver **tắt** (paper), r=0.10 | 6028 | **3.9 %** | 274.0 | **0** |
| MBB-transceiver **tắt** (paper), r=0.20 | 6096 | 4.2 % | 277.1 | **0** |

**Cả 24 slot giải được, 0 held**, và kết quả tốt hơn mọi cấu hình trước. Toàn
bộ vấn đề slot `held` quy về đúng một lựa chọn mô hình.

⇒ **Cấu hình chốt cho lưới đầy đủ:** `s = 0`, `policy = hold`,
`--no-mbb-transceivers` (mô hình paper). Biến thể nghiêm ngặt giữ lại làm một
dòng so sánh "cái giá của lựa chọn mô hình này".

## Pilot 12 slot trên dữ liệu thật — kết quả và vấn đề còn mở

`--rho-ratios 0.10,0.20 --safety-margins 0.10 --seeds 42 --eval-budget 3000`,
báo cáo slot 1–11 (slot 0 là bootstrap, loại khỏi mọi tổng hợp):

| run | LP-giờ | blocking | meanLP | tổng tái cấu hình | **held** |
|---|---|---|---|---|---|
| GA r=0.10 | 6806 | **4.2 %** | 309.4 | 195 | **4** |
| GA r=0.20 | 6658 | 5.4 % | 302.6 | 169 | **6** |
| Tham lam tăng dần | 6664 | 6.9 % | 302.9 | 0 | 0 |
| y⁰ đóng băng | 3850 | **54.8 %** | 175.0 | 0 | 0 |

**Điều đã chứng minh được:**

- y⁰ đóng băng chặn **54.8 %** lưu lượng — khớp dự đoán ~58 % ở §3.5, và là
  bằng chứng định lượng cho giá trị của việc tái tối ưu.
- Ở `r = 0.20`, GA dùng **cùng số lightpath** như tham lam (302.6 vs 302.9)
  nhưng chặn **ít hơn 22 %** (5.4 % vs 6.9 %).
- Bảo toàn `offered = carried + blocked` đúng tới 1e-6 ở mọi slot, mọi phương
  pháp; cả ba thấy **cùng một lượng lưu lượng chào**.

**Vấn đề còn mở — 4–6 slot `held`.** Hình chủ lực cho thấy rõ: từ giờ 16 đường
GA tụt **xuống dưới** tham lam, vì slot bị `held` không tái cấu hình được nên
cấu hình đứng yên trong khi demand đã đổi. Tệ hơn, nó **kẹt**: một khi tụt lại,
|L| không tăng nên ρ = r·|L| cũng không tăng, và slot sau càng khó.

Quan sát bổ trợ: GA liên tục **chạm sát trần ρ** (30/30, 29/31, 30/31, 57/58),
nên ρ là ràng buộc hoạt động thật. Nhưng `r = 0.20` lại cho *nhiều* slot held
hơn `r = 0.10`, nghĩa là kết quả phụ thuộc mạnh vào chuỗi chứ không đơn điệu
theo ρ. Ba giả thuyết đang kiểm:

1. **Ngân sách evaluation** (3000) quá nhỏ cho slot khó — đang chạy chẩn đoán
   3000 / 8000 / 20000.
2. **Biên an toàn đối kháng với transceiver**: `margin = 0.10` cấp thêm 10 %
   lightpath, mà mỗi lightpath tốn 2 transceiver, nên nó tự làm chặt ràng buộc
   MBB-transceiver.
3. **Chính sách `hold` tự khoá**: `relax` có thể là mặc định đúng hơn cho vận
   hành, và cần đo xem nó phá được vòng kẹt không.

Chưa chạy lưới đầy đủ cho tới khi xử lý xong điểm này — một bảng kết quả có
4–6 slot held không phát biểu được điều gì sạch sẽ về ρ.

## Chạy lại

```bash
pytest -q
```

```bash
python tests/fixtures/make_dynamic_mini.py --write
```

```bash
python tests/generate_snapshots.py --write --only strict_ga_golden
```
