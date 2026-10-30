# Kết quả — tái tối ưu cuốn chiếu 24 giờ

Bộ dữ liệu động của `Cross-Layer-Optimization_Data_Gen`: 19 PoP, 29 router IP,
70 IP link, 2036 connection request trên 24 giờ quan sát chia thành 12 slot ×
2 giờ. Tại mỗi slot có **374–412 request đang sống**, trong đó 78–86 % sống sót
từ slot trước.

Mọi tổng hợp **loại slot 0** (cửa sổ đưa mạng từ y⁰ lên mức tải quan sát) với
cả ba phương pháp, nên cả ba thấy **cùng một lượng lưu lượng chào**.

Cấu hình: `s = 0`, `policy = hold`, `--no-mbb-transceivers` (mô hình paper),
ngân sách 3000 evaluation mỗi slot, `population = 20`, profile `complete`.

## Bảng 1 — Ba phương pháp (r = 0.15, 3 seed)

| Phương pháp | Lightpath TB | Blocking | Lightpath-giờ | Tái cấu hình |
|---|---|---|---|---|
| **y⁰ đóng băng** (không tối ưu) | 175.0 | **54.84 %** | 3850 | 0 |
| Tham lam tăng dần | 302.9 | 6.93 % | 6664 | 0 |
| **GA** | **274.8** | **4.15 %** | 6045 | 317 |

**GA tốt hơn tham lam trên cả hai trục cùng lúc: ít hơn 9.3 % lightpath
(274.8 vs 302.9) và chặn ít hơn 40 % lưu lượng (4.15 % vs 6.93 %).**

Không tái tối ưu thì mạng chặn hơn **một nửa** lưu lượng được chào. Đó là
thước đo giá trị của bài toán.

## Bảng 2 — Quét ngân sách tái cấu hình ρ (3 seed mỗi điểm)

`ρ = ⌈r · |L_{n−1}|⌉`

| r | ρ ≈ | Lightpath TB | Blocking TB | Khoảng min–max | Slot `held` TB |
|---|---|---|---|---|---|
| 0.05 | 14 | 251.3 | 18.37 % | 18.21 – 18.56 % | **11.0** |
| 0.10 | 28 | 262.3 | 10.94 % | **3.91 – 14.88 %** | 6.0 |
| **0.15** | 41 | 274.8 | **4.15 %** | 4.10 – 4.17 % | **0** |
| 0.20 | 55 | 276.8 | 4.20 % | 4.18 – 4.21 % | 0 |
| 0.30 | 82 | 276.8 | 4.20 % | 4.18 – 4.21 % | 0 |

Ba vùng rõ rệt:

**Dưới ngưỡng (`r = 0.05`).** ρ=14 quá chặt. Toàn bộ 11 slot `held`, GA không
tái cấu hình nổi lần nào (`reconf = 0`), blocking 18.4 %. Nhất quán qua cả ba
seed.

**Vùng chuyển tiếp (`r = 0.10`).** Biên độ **3.91 %–14.88 %** trên cùng một
cấu hình: seed 42 chạy trơn (0 held), seed 43 và 44 sụp (9 held). Ngưỡng không
sắc — có một vùng mà thành bại phụ thuộc vào chuỗi. **Chạy một seed ở đây sẽ
cho kết luận sai.**

**Bão hoà (`r ≥ 0.15`).** `r = 0.20` và `r = 0.30` cho kết quả **giống hệt
nhau tới từng con số** (6096/6088/6082 lightpath-giờ, 324/333/327 tái cấu
hình). Khi ρ đã vượt mức GA thực sự dùng (~25–35), nới thêm **không thay đổi
gì**.

⇒ **`r = 0.15` là điểm chọn.** Đây là hình mà paper để trống (chú thích
`\Huy{@Hung, @Duc: Show how increasing rho impact the improvement.}`).

## Bảng 3 — Quét biên an toàn s (r = 0.15, seed 42)

`required = ⌈load·(1+s) / B⌉`

| s | Lightpath TB | Blocking | Δ lightpath | Δ blocking | `held` |
|---|---|---|---|---|---|
| 0.00 | 274.5 | 4.17 % | — | — | 0 |
| **0.05** | 293.7 | **1.95 %** | **+7.0 %** | **−53 %** | 0 |
| 0.10 | 310.6 | 0.94 % | +13.1 % | −77 % | 0 |
| 0.15 | 328.4 | 0.45 % | +19.6 % | −89 % | 0 |
| 0.20 | 175.0 | 55.15 % | — | — | **12 — sụp đổ** |
| 0.30 | 175.0 | 55.15 % | — | — | **12 — sụp đổ** |

**Thêm 7 % lightpath giảm được hơn một nửa blocking.** Mặt Pareto trơn trên
đoạn `s ∈ [0, 0.15]`, rồi **sụp đổ hoàn toàn** từ `s ≥ 0.20`: biên quá lớn làm
số lightpath cần thiết vượt quá giới hạn transceiver/bước sóng, không cấu hình
nào dựng nổi, mạng rơi về y⁰.

Hai điểm sụp **không phải** một đánh đổi và được vẽ tách khỏi mặt Pareto bằng
marker riêng.

### Đính chính

Trong một báo cáo trung gian tôi kết luận "biên an toàn hầu như không mua được
gì" dựa trên phép so `s=0.10` vs `s=0` **khi ràng buộc MBB-transceiver còn
bật**. Ở đó biên an toàn làm tăng số lightpath nên làm chặt chính ràng buộc đó
và gây thêm slot `held` — hai hiệu ứng triệt tiêu nhau. Với mô hình paper, số
liệu ngược lại: biên an toàn là một đòn bẩy **rất mạnh**.

## Cái giá của một lựa chọn mô hình

Kiểm transceiver trong trạng thái transient MBB là phần **chúng tôi tự thêm**;
paper chỉ ràng buộc phổ ở đó (*"the temporary configuration must satisfy
spectrum feasibility before any old lightpath is removed"*). Bật/tắt bằng
`--no-mbb-transceivers`. Giới hạn transceiver ở trạng thái ổn định giữ nguyên
trong cả hai chế độ.

| Chế độ | r | Lightpath-giờ | Blocking | `held` |
|---|---|---|---|---|
| Bật (nghiêm ngặt hơn paper) | 0.10 | 6188 | 4.5 % | 2 |
| Bật | 0.20 | 6026 | 7.7 % | 6 |
| Tắt (mô hình paper) | 0.10 | 6028 | **3.9 %** | **0** |
| Tắt | 0.20 | 6096 | 4.2 % | **0** |

Một ràng buộc duy nhất này quyết định toàn bộ việc chuỗi có chạy được hay
không. Chẩn đoán tại slot 4: với ρ = 55, 110, 300 **và 100 000 (vô hạn)**, GA
hội tụ về kết quả giống hệt nhau — 276 lightpath, 0 vi phạm capacity, 0 vi
phạm transceiver ổn định, và **đúng một router thiếu đúng 2 transceiver trong
lúc chuyển đổi**. ρ hoàn toàn không liên quan.

## Tái lập

```bash
python run_dynamic_study.py --study-dir figures/dynamic_study/rho_sweep --rho-ratios 0.05,0.10,0.15,0.20,0.30 --safety-margins 0.0 --seeds 42,43,44 --eval-budget 3000 --no-mbb-transceivers --resume
```

```bash
python run_dynamic_study.py --study-dir figures/dynamic_study/safety_sweep --rho-ratios 0.15 --safety-margins 0.0,0.05,0.10,0.15,0.20,0.30 --seeds 42 --eval-budget 3000 --methods ga --no-mbb-transceivers --resume
```

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/rho_sweep
python plot_dynamic_study.py --study-dir figures/dynamic_study/safety_sweep
```

Mỗi run lưu task file có fingerprint (hash dataset, digest id-map, mọi núm GA,
hash implementation), nên `--resume` dùng lại được và fingerprint lệch thì báo
lỗi chứ không âm thầm tính lại.

## Hình

| File | Nội dung |
|---|---|
| `dynamic_timeline_ga.png` | Offered vs throughput, bậc thang lightpath sụt tại mỗi mốc tái tối ưu |
| `dynamic_timeline_methods.png` | Ba phương pháp trên cùng một trục |
| `dynamic_method_comparison.png` | Lightpath / blocking / transceiver / bước sóng theo slot |
| `dynamic_rho_sweep.png` | Bảng 2, có nhãn số slot `held` |
| `dynamic_safety_pareto.png` | Bảng 3, điểm sụp tách riêng |
| `dynamic_gain_vs_initial.png` | Chuẩn hoá về y⁰ đóng băng = 100 % |
| `dynamic_blocking_breakdown.png` | Lý do chặn theo slot |
| `dynamic_reconfiguration.png` | q⁺ / q⁻ / reroute so với ngân sách ρ |

## Kiểm chứng

- `offered = carried + blocked` đúng tới 1e-6 ở **mọi slot, mọi phương pháp**;
  `validation_failures.jsonl` rỗng.
- Cả ba phương pháp thấy **cùng một lượng lưu lượng chào**.
- Không slot nào được báo `solved` trong khi `feasible = False`.
- 302 test, xanh cả khi không có repo bộ sinh.
