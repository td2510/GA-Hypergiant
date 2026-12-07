# GA tái tối ưu cuốn chiếu cho IP-over-EON dưới demand động

Giải thuật di truyền tối ưu đồng thời **định tuyến tầng IP** và **cấp phát tài
nguyên tầng quang** (đường quang + bước sóng) trong mạng quang đàn hồi, với ràng
buộc **make-before-break** và ngân sách tái cấu hình.

Khác với bản một-thời-điểm, repo này giải bài toán **động**: request đến và rời
liên tục, mạng chỉ được tái cấu hình tại **12 mốc cách nhau 2 giờ** trên 24 giờ
quan sát, và **nghiệm của mốc trước là trạng thái ban đầu của mốc sau**. Giữa hai
mốc cấu hình bị đóng băng; phần lưu lượng không chở được bị **chặn và đo**.

```
   t₀       t₁       t₂                t₁₁
   │        │        │        ...       │
───┼────────┼────────┼──────────────────┼──►  thời gian
   │◄─ 2h ─►│
  GA       GA       GA                 GA
   │        ▲        ▲                  ▲
   └─ z⁽⁰⁾ ─┘        │                  │
            └─ z⁽¹⁾ ─┘                  │
                     └────── ... ───────┘
```

---

## 1. Cài đặt

```bash
pip install -r requirements.txt
```

Cần Python ≥ 3.10. Ba thư viện: `matplotlib`, `networkx`, và `python-docx` (chỉ
dùng cho `make_report.py`).

Chạy bộ kiểm thử để xác nhận môi trường — **không cần dataset**, bộ test tự dùng
một fixture tí hon:

```bash
pytest -q
```

Kết quả mong đợi: `247 passed, 516 subtests passed` trong khoảng 30 giây.

---

## 2. Dataset

Thuật toán đọc dữ liệu do repo sinh dữ liệu tạo ra:
`Cross-Layer-Optimization_Data_Gen/Data_Generation/Output`.

### Vị trí dataset được tìm theo thứ tự

```
--dataset-root  →  $GA_EON_DATASET_ROOT  →  configs/dynamic_study.json
                →  ../Cross-Layer-Optimization_Data_Gen/Data_Generation/Output
```

**Nguồn nào được chỉ định thì nguồn đó có thẩm quyền.** Nếu `--dataset-root` trỏ
sai chỗ, chương trình **báo lỗi và liệt kê đủ mọi file thiếu cùng cả bốn nơi đã
tìm** — nó không âm thầm rơi về dataset mặc định. Chỉ vị trí mặc định cuối cùng
mới là fallback thật.

Để cố định dataset mà không phải gõ cờ mỗi lần, tạo `configs/dynamic_study.json`:

```json
{ "dataset_root": "D:/duong/dan/toi/Data_Generation/Output" }
```

### 12 file bắt buộc

| Thư mục | File |
|---|---|
| `Topology/Nodes/` | `ip_nodes.csv`, `optical_nodes.csv` |
| `Topology/Links/` | `initial_ip_links.csv`, `optical_physical_links.csv` |
| `Topology/Mapping/` | `ip_optical_collocation.csv`, `cdn_ip_peering.csv`, `end_user_ip_mapping.csv` |
| `Topology/Candidate_Paths/` | `candidate_ip_paths.csv`, `candidate_optical_paths.csv` |
| `Topology/Lightpaths/` | `baseline_optical_lightpaths.csv` |
| `Traffict/Initial_All_Traffict/` | `all_initial_ip_lightpath_loads.csv` |
| `Traffict/` | `all_dynamic_requests.csv` |

Ba file tuỳ chọn (`Traffict/Snapshots/snapshot_windows.csv`,
`h_snapshot_demands.csv`, `all_initial_routing.csv`) **chỉ dùng trong test đối
chiếu**; pipeline chính không đọc.

**Chỉ `all_dynamic_requests.csv` mang chiều thời gian.** Mọi file còn lại là
tĩnh, đọc một lần, dùng chung cho cả 12 mốc.

### Đổi dataset thì cần làm gì

Không cần sửa code. Trỏ `--dataset-root` sang thư mục mới và chạy lại. Loader tự
suy ra số node / link / arc, tự chéo kiểm `ip_path` với `ip_link_path`, tự gán
bước sóng cho cấu hình gốc `y⁰`, và **ném lỗi nếu dữ liệu không nhất quán** thay
vì chạy tiếp với con số sai. Nhớ dùng `--study-dir` mới, vì `--resume` sẽ từ chối
tiếp tục một chuỗi có dataset khác (xem §6).

---

## 3. Chạy nghiên cứu

### Kết quả chính — so bốn phương pháp

```bash
python run_dynamic_study.py --methods ga,greedy,y0 --seeds 42,43,44 --rho-ratios 0.15 --safety-margins 0.0 --no-mbb-transceivers --study-dir figures/dynamic_study/ga_vs_sa
```

### Quét ngân sách tái cấu hình ρ

```bash
python run_dynamic_study.py --resume --rho-ratios 0.05,0.10,0.15,0.20,0.30 --seeds 42,43,44 --no-mbb-transceivers --study-dir figures/dynamic_study/rho_sweep
```

### Quét biên an toàn s

```bash
python run_dynamic_study.py --resume --rho-ratios 0.15 --safety-margins 0.0,0.05,0.10,0.15,0.20,0.30 --seeds 42,43,44 --no-mbb-transceivers --study-dir figures/dynamic_study/safety_sweep
```

### Sinh hình

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/ga_vs_sa
```

### Dựng báo cáo .docx

```bash
python make_report.py --output BaoCao_GA_RollingReoptimization.docx
```

Mọi con số trong báo cáo đọc thẳng từ `raw_results/runs.csv`; không có số nào gõ
tay, nên báo cáo không thể lệch khỏi dữ liệu nó mô tả. Lệnh này cần cả ba thư mục
`ga_vs_sa`, `rho_sweep`, `safety_sweep` đã chạy xong.

### Chạy thử nhanh

Toàn bộ lưới mất hàng giờ. Lệnh dưới đây kiểm tra đường ống đầu-cuối trên dữ liệu
thật trong **khoảng một phút**:

```bash
python run_dynamic_study.py --methods ga,y0 --slots 2 --eval-budget 3000 --no-mbb-transceivers --study-dir figures/dynamic_study/smoke
```

Kết quả mong đợi — cả hai mốc `solved`, và GA đã tách hẳn khỏi đối chứng:

```
  ga_r015_s000_seed42 slot  0: solved rho=1000000000 LP=253 feasible=True q+q-=142
  ga_r015_s000_seed42 slot  1: solved rho=38         LP=259 feasible=True q+q-=24

                       run      LP-h  blocked%  meanLP  reconf  held
       ga_r015_s000_seed42     518.0     3.9%   259.0      24     0
       y0_r015_s000_seed42     350.0    52.5%   175.0       0     0
```

Nếu thấy `held` ở mọi mốc thì gần như chắc chắn là ngân sách đánh giá quá nhỏ,
hoặc bạn quên `--no-mbb-transceivers` (xem §5). Vẽ hình cho chính thư mục đó:

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/smoke
```

---

## 4. Tham số

| Cờ | Mặc định | Ý nghĩa |
|---|---|---|
| `--dataset-root` | tự dò | thư mục `Output` của bộ sinh dữ liệu |
| `--study-dir` | `figures/dynamic_study` | nơi ghi CSV và hình |
| `--methods` | `ga,greedy,y0` | tập phương pháp; thêm `sa` cần `--sa-repo` |
| `--rho-ratios` | `0.15` | danh sách `r`, với `ρ = ⌈r·|L|⌉` |
| `--safety-margins` | `0.0` | danh sách `s`, biên an toàn dung lượng |
| `--seeds` | `42` | hạt giống GA — **nên dùng ≥ 3**, xem §7 |
| `--slots` | tất cả | chỉ chạy N mốc đầu |
| `--population` | `20` | kích thước quần thể |
| `--eval-budget` | `8000` | ngân sách đánh giá **mỗi mốc** |
| `--generations` | `2000` | trần số thế hệ |
| `--profile` | `complete` | hỗn hợp toán tử đột biến |
| `--reroute-delta` | `0.0` | trọng số `δ` phạt đổi đường flow đang chạy |
| `--reconfiguration-gamma` | `0.0` | trọng số `γ` phạt `q⁺ + q⁻` |
| `--optical-k` | `3` | số đường quang ứng viên; `1` tái lập chính xác dữ liệu gốc |
| `--optical-stretch-max` | `2.0` | chặn độ giãn so với đường quang ngắn nhất |
| `--infeasible-policy` | `hold` | `hold` / `relax` / `abort` khi một mốc bất khả thi |
| `--no-warm-start` | tắt | bỏ việc chiếu nghiệm mốc trước sang mốc sau |
| `--no-mbb-transceivers` | tắt | **dùng mô hình của paper**, xem §5 |
| `--sa-repo` | — | đường dẫn `Cross-Layer-Optimization_Hung_HUST` |
| `--resume` | tắt | bỏ qua tổ hợp đã chạy xong |
| `--timeline` | — | `timeline.json` ghi đè warm-up / cửa sổ |

---

## 5. Hai lựa chọn làm đổi kết quả nhiều nhất

### `--no-mbb-transceivers`

Paper chỉ ràng buộc **phổ** trong trạng thái chuyển tiếp make-before-break.
Mặc định của repo này **nghiêm hơn paper**: nó kiểm cả transceiver trong trạng
thái đó, vì lightpath cũ và mới cùng tồn tại nên cùng chiếm bộ thu phát.

Ràng buộc thêm đó **một mình nó quyết định chuỗi có chạy được hay không**: với nó
bật, nhiều mốc rơi về `held`; với nó tắt, cả 12 mốc giải được. Chẩn đoán cho thấy
đúng **một router thiếu đúng 2 transceiver** trong lúc chuyển đổi.

**Dùng `--no-mbb-transceivers` cho mọi kết quả đem so với paper.** Giới hạn
transceiver ở trạng thái ổn định vẫn được áp trong cả hai chế độ.

### `--safety-margins`

Repair cấp đúng số lightpath mà tải *hiện tại* cần:

```
cần[a] = ⌈ tải[a] / (B · (1 − s)) ⌉        B = 50 Gbps
```

Với `s = 0` thì không chừa chỗ nào — mà cấu hình bị đóng băng 2 giờ trong khi
request mới liên tục đến. `s` làm **giảm dung lượng dùng được** của một lightpath
(không phóng to tải), nên nó cấp dư và để lại chỗ trống cho request chưa tồn tại.

Đánh đổi trơn trên `s ∈ [0 ; 0,15]`, rồi **sụp đổ** từ `s ≥ 0,20`: biên quá lớn
làm số lightpath cần vượt mức `ρ` cho phép cấu hình dịch chuyển tới, GA không
chạm tới được và chuỗi rơi về `hold`.

---

## 6. Đầu ra

Dưới `<study-dir>/raw_results/`:

| File | Một dòng = | Cột đáng chú ý |
|---|---|---|
| `runs.csv` | một tổ hợp `(method, r, s, seed)` | `blocking_rate_volume`, `mean_lightpaths`, `slots_held`, `chain_fingerprint` |
| `slots.csv` | một mốc của một lần chạy | `reported` (mốc 0 = `False`), `status`, `rho`, `lightpaths`, `q_plus`, `q_minus` |
| `blocks.csv` | một request bị chặn | `reason` ∈ {capacity, peering, transceiver, wavelength, unroutable, drop_at_reopt} |
| `validation_failures.jsonl` | một vi phạm bảo toàn | **phải rỗng** |

Dưới `<study-dir>/`, bảy hình: `dynamic_paper_timeline`, `dynamic_timeline_ga`,
`dynamic_timeline_methods`, `dynamic_method_comparison`,
`dynamic_gain_vs_initial`, `dynamic_blocking_breakdown`,
`dynamic_reconfiguration`. Quét `r` thêm `dynamic_rho_sweep`, quét `s` thêm
`dynamic_safety_pareto`.

**`--resume` và dấu vân tay.** Mỗi tổ hợp lưu một task file mang SHA-256 gộp:
hash nội dung dataset, digest ánh xạ id, 23 tham số cấu hình, và hash của 5 file
`.py` cốt lõi. Nếu đổi một dòng trong `strict_ga.py` hay đổi dataset, vân tay
đổi, và `--resume` **từ chối** tiếp tục chuỗi cũ thay vì âm thầm ghép kết quả từ
hai phiên bản khác nhau.

---

## 7. Đọc kết quả cho đúng

**Luôn đọc cột `slots_held`.** Một chuỗi có mốc `held` là chuỗi mà GA **không tìm
được nghiệm khả thi** và bộ điều khiển giữ nguyên cấu hình cũ. Số lightpath của
nó nhìn có vẻ đẹp đơn giản vì **không có gì thay đổi** — không phải vì thuật toán
tối ưu giỏi hơn. Một bảng có mốc `held` không phát biểu được điều gì sạch sẽ về
`ρ`.

**Luôn chạy ≥ 3 hạt giống.** GA là thuật toán ngẫu nhiên, và có một vùng tham số
mà kết quả phụ thuộc mạnh vào chuỗi ngẫu nhiên: tại `r = 0,10`, ba hạt cho
`3,91 %`, `14,88 %` và ở giữa. **Một hạt duy nhất sẽ cho kết luận sai**, và trên
thực tế đã từng cho.

**Mốc 0 bị loại khỏi mọi tổng hợp**, vì nó chạy với `ρ` không giới hạn để đưa
mạng từ `y⁰` lên mức tải quan sát. Nó bị loại cho **cả bốn** phương pháp, nên cả
bốn thấy đúng cùng một lượng lưu lượng chào. Cột `reported` trong `slots.csv`
đánh dấu điều này; phần tổng hợp lọc **theo cột** chứ không theo chỉ số cứng.

---

## 8. Bản đồ mã nguồn

### Tầng dữ liệu động — `dynamic/`

| Module | Vai trò |
|---|---|
| `paths.py` | tìm và xác thực vị trí dataset, hash nội dung |
| `ids.py` | `ip_13 → 13` theo hậu tố số, có digest để đối chiếu |
| `timeline.py` | số học warm-up / cửa sổ / mốc |
| `topology.py` | CSV → topology tĩnh, 70 arc vô hướng chính tắc, k-shortest đường quang |
| `requests.py` | `active_at(t)`, `events_in(t₀,t₁)` |
| `peering.py` | tầng user–CDN (tham lam, ngoài GA), có `release()` |
| `instance.py` | lắp `StrictInstance` mỗi mốc, vật chất hoá `y⁰` |
| `simulator.py` | mô phỏng chấp nhận trên cấu hình đóng băng |
| `baselines.py` | hai đối chứng: `y0-frozen` và `greedy-incremental` |
| `metrics.py` | kiểm bảo toàn, ghi CSV nguyên tử |
| `study.py` | điều phối: 4 phương pháp × lưới tham số |
| `plots.py` | 9 hàm vẽ hình |

### Vòng ngoài và lõi GA

| File | Vai trò |
|---|---|
| `strict_rolling.py` | vòng ngoài: nối chuỗi `z⁰`, chính sách `ρ`, bootstrap, fallback, vân tay |
| `strict_warm_start.py` | chiếu nhiễm sắc thể từ mốc này sang mốc sau |
| `strict_eon.py` | mô hình: `StrictInstance`, nhiễm sắc thể, hàm mục tiêu có trọng số, cận dưới |
| `strict_decoder.py` | giải mã genotype → cấu hình vật lý, và bộ kiểm 11 nhóm ràng buộc |
| `strict_ga.py` | engine GA: repair, toán tử, thích ứng, biên an toàn |
| `sa_adapter.py` | cầu nối sang SA; **chỉ nạp khi dùng `--methods sa`** |

### Điểm vào

| File | Vai trò |
|---|---|
| `run_dynamic_study.py` | chạy nghiên cứu |
| `plot_dynamic_study.py` | vẽ hình từ CSV |
| `make_report.py` | dựng báo cáo `.docx` từ CSV + hình |

---

## 9. Dữ liệu còn lại trong repo

| Thư mục | Nội dung |
|---|---|
| `figures/dynamic_study/` | kết quả đã chạy: 3 thư mục nghiên cứu chính + 5 thư mục chẩn đoán |
| `datasets/` | 2 instance smoke, dùng trong test |
| `results/instances/` | 114 instance tĩnh — **kho bằng chứng cho test ổn định hash**, xem `results/instances/README.md` |
| `tests/fixtures/dynamic_mini/` | fixture tí hon, gánh toàn bộ pipeline trong ~2 giây |
| `tests/snapshots/` | ảnh chụp vàng hành vi tìm kiếm của GA |

`sa_adapter.py` và `results/instances/` là hai thứ duy nhất còn sót lại từ nhánh
một-thời-điểm. Cả hai đều có lý do ở lại: cái thứ nhất là bắt buộc để chạy
`--methods sa`, cái thứ hai là dữ liệu đầu vào của một test bảo vệ chính phần
rolling.

---

## 10. Kiểm thử

```bash
pytest -q
```

**247 test**, chạy xanh **kể cả khi không có dataset thật** — một fixture tổng hợp
(5 PoP / 6 router / 7 IP link, trong đó 2 router cùng PoP để phủ trường hợp nội
bộ, 40 request, 4 mốc) gánh toàn bộ pipeline trong khoảng 2 giây. Những test cần
dataset thật tự bỏ qua khi không tìm thấy.

| Nhóm | Khẳng định quan trọng nhất |
|---|---|
| Ảnh chụp vàng | digest trạng thái RNG không đổi sau toàn bộ refactor |
| Ổn định hash | `assign_hashes` tái tạo đúng hash đã lưu của 116 instance |
| Nối chuỗi | số lightpath trong `z⁰` mốc sau = số mốc trước báo cáo, **kể cả khi nghiệm chứa gene `slot_hint=None`** |
| Bảo toàn lưu lượng | `offered == carried + blocked` tới `10⁻⁶` ở mọi cửa sổ |
| Tất định | hai lần chạy cùng hạt giống → CSV giống hệt từng byte |

Sinh lại ảnh chụp vàng — **chỉ khi cố ý đổi hành vi tìm kiếm**:

```bash
python tests/generate_snapshots.py --write
```

Rồi diff và xác nhận **đúng** những trường bạn dự kiến đã đổi. Nếu
`rng_state_sha256` đổi ngoài ý muốn thì refactor đã làm lệch quỹ đạo tìm kiếm.

Sinh lại fixture tí hon:

```bash
python tests/fixtures/make_dynamic_mini.py --write
```

---

## 11. Tài liệu

| File | Nội dung |
|---|---|
| `DYNAMIC_DATA_FLOW.md` | luồng dữ liệu chi tiết và cách tạo input mới |
| `BaoCao_GA_RollingReoptimization.docx` | báo cáo ngắn, sinh bằng `make_report.py` |
| `results/instances/README.md` | vì sao 114 instance tĩnh vẫn còn trong repo |
