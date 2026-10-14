# Cải tiến GA, kiểm thử và so sánh lại với kết quả SA đã lưu

## 1. Mục tiêu và nguyên tắc thực hiện

Triển khai repair có xét ngân sách tái cấu hình, mutation hướng dẫn theo tải, mutation nhóm demand, crossover theo nhóm tài nguyên và khởi tạo quần thể có hướng dẫn. Kiểm chứng từng thay đổi bằng test và ablation trước khi chạy bộ so sánh chính.

Giữ nguyên topology, demand, candidate paths, capacity, spectrum, baseline \(z^0\), strict-MBB và \(\rho=50\) của sáu instance hiện có:

| Demand | Seed của lượt chính | Lightpath tối ưu đã chứng nhận | SA đã lưu |
|---:|---:|---:|---:|
| 100 | 100042 | 219 | 221 |
| 120 | 120042 | 292 | 294 |
| 140 | 140042 | 343 | 343 |
| 160 | 160042 | 396 | 398 |
| 180 | 180042 | 456 | 456 |
| 200 | 200042 | 509 | 511 |

Cận dưới được sử dụng là:

\[
LB=\max(0,L(z^0)-\rho).
\]

GA hiện tại đã đạt cận trên cả sáu instance. Vì vậy, tiêu chí cải tiến trên bộ này là giữ nghiệm tối ưu, đạt cận ổn định hơn hoặc cần ít evaluations hơn. Không đặt tiêu chí giảm lightpath xuống dưới các giá trị trong bảng.

Chỉ chạy GA. SA được nhập từ `results/equal_budget/`; không gọi lại solver SA, không thay baseline riêng cho GA.

Các lựa chọn đã chốt:

- GA chạy đủ **33.409 full evaluations**, lưu thêm checkpoint tại **33.177**.
- Thực hiện ablation có giới hạn: **3 instance × 3 seed cho mỗi biến thể**.
- Toàn bộ kết quả mới nằm trong **`ga-eon-optimization/figures/ga_refinement/`**.
- Biểu đồ chính chỉ dùng nhãn `GA` và `SA`, dạng đường; GA xanh/marker tròn, SA đỏ/marker vuông.

## 2. Thay đổi thuật toán và accounting

### 2.1. Chứng nhận tối ưu và quản lý incumbent

Bổ sung vào kết quả và history:

- `lightpath_lower_bound`, `gap_to_lower_bound`.
- `optimality_certified`: chỉ đúng khi nghiệm feasible và số lightpath bằng cận.
- `evaluations_to_bound`, `runtime_to_bound_s`: ghi nhận lần đầu đạt cận; để trống nếu chưa đạt.
- `stop_reason`, `budget_completed`.

Cập nhật nghiệm tốt nhất ngay sau mỗi evaluation, kể cả evaluation trong khởi tạo, mutation có hướng dẫn và local search. Tránh bỏ sót nghiệm tốt khi hết ngân sách giữa thế hệ.

Trong lượt benchmark chính, đạt cận không kích hoạt dừng sớm. GA tiếp tục đến ngân sách yêu cầu; thời điểm đạt cận được lưu riêng. Elitism bảo vệ incumbent theo thứ tự rank hiện tại: feasibility → lightpath → reconfiguration → delay.

### 2.2. Repair xét capacity và ngân sách tái cấu hình

Thay repair chỉ chuẩn hóa về số lightpath tối thiểu bằng quy trình:

1. Tính tải trên từng IP arc từ routing.
2. Xác định số lightpath tối thiểu bằng \(\lceil load_e/C\rceil\).
3. Ưu tiên tái sử dụng lightpath baseline có signature chính xác.
4. Bổ sung tài nguyên thiếu và decode trong khi spectrum baseline vẫn được giữ.
5. Tính \(A,R\) theo allocation thực tế.
6. Nếu xóa quá nhiều khiến \(A+R>\rho\), khôi phục đủ lightpath baseline đã xóa để đưa distance về ngân sách, khi khả thi.
7. Chạy strict validator và trả về chromosome/allocations thống nhất với trạng thái đã repair.

Không xem mọi chromosome là repair được. Nếu vẫn thiếu spectrum, thiếu capacity hoặc không thể đưa distance về giới hạn, trả về report infeasible đúng nguyên nhân.

Việc giữ lại lightpath baseline dư là hợp lệ: constraint capacity là bất đẳng thức, không yêu cầu số lightpath luôn bằng mức tối thiểu cho routing.

Tính toán tải sơ bộ được ghi riêng với evaluation đầy đủ. Mọi lần thực hiện decode/validate candidate phải được tính trong ngân sách.

### 2.3. Mutation có hướng dẫn

Bổ sung hai operator:

**Chuyển tải qua ngưỡng capacity**

- Xếp ưu tiên các arc cần chuyển ít tải để giảm được một lightpath.
- Tìm demand đi qua arc và route thay thế trong tập candidate hiện có.
- Tính \(\Delta N\) trên toàn bộ arc bị ảnh hưởng, không chỉ arc được chọn.
- Ưu tiên candidate giảm nhu cầu lightpath và ít cần thêm lightpath mới.
- Xét tối đa 12 đề xuất sơ bộ cho mỗi lần gọi; đưa đề xuất tốt nhất qua repair/evaluator.
- Không có đề xuất phù hợp thì dùng mutation reroute ngẫu nhiên hiện có.

**Chuyển nhóm demand**

- Chọn nhóm 2–4 demand cùng ảnh hưởng đến một arc mục tiêu.
- Xét tối đa 12 tổ hợp đề xuất mỗi lần gọi.
- Chấm điểm bằng thay đổi tổng nhu cầu lightpath và ước lượng reconfiguration.
- Áp dụng nhóm thay đổi đồng thời rồi repair/validate.

Phân bố operator trong profile cải tiến:

| Operator | Xác suất khi mutation được kích hoạt |
|---|---:|
| Chuyển tải có hướng dẫn | 50% |
| Chuyển nhóm demand | 25% |
| Reroute ngẫu nhiên | 15% |
| Optical mutation hiện có | 5% |
| Kéo lightpath về baseline | 5% |

Đây là cấu hình cố định cho đợt đánh giá, không tự chọn lại theo kết quả sáu lượt chính.

Bảo đảm toán học chỉ áp dụng cho candidate đã được xác nhận: khi feasible và số lightpath giảm thì đó là bước cải thiện hợp lệ. Không coi điểm \(\Delta N\) sơ bộ là chứng minh feasibility hay ưu thế toàn cục của operator.

### 2.4. Crossover, diversity và khởi tạo

**Crossover theo tài nguyên**

- Giữ lại lựa chọn crossover hiện tại để làm đối chứng.
- Với profile cải tiến, chọn một IP arc đang được routing của bố hoặc mẹ sử dụng.
- Tạo nhóm tối đa 8 demand dùng chung arc đó; chọn bằng RNG đã seed khi nhóm lớn hơn giới hạn.
- Trao đổi routing của cả nhóm, giữ routing còn lại từ bố/mẹ tương ứng.
- Tạo tập lightpath ưu tiên phù hợp với routing kế thừa, sau đó repair toàn bộ con.
- Không sao chép hoặc sửa dữ liệu của bố mẹ tại chỗ.

**Diversity**

Ghi riêng:

- Tỷ lệ chromosome khác nhau.
- Khoảng cách Hamming routing trung bình giữa các cặp.
- Khoảng cách multiset signature lightpath trung bình giữa các cặp.

Dùng:

\[
D=0{,}7D_{\text{routing}}+0{,}3D_{\text{lightpath}}
\]

để điều chỉnh mutation/immigrants; giữ ngưỡng `0.45` và lịch tăng theo stagnation hiện tại. Tỷ lệ chromosome khác nhau chỉ là metric chẩn đoán, không được tự che khuất hiện tượng routing đồng nhất.

**Quần thể 20 cá thể**

Profile đầy đủ khởi tạo:

- 1 baseline nguyên gốc.
- 5 seed từ chuyển tải có hướng dẫn.
- 4 seed từ chuyển nhóm demand.
- 10 seed từ perturbation ngẫu nhiên quanh baseline.

Giới hạn tìm seed có hướng dẫn ở 40 full evaluations cho cả quá trình khởi tạo. Thiếu seed thì điền bằng perturbation hiện có. Tất cả chi phí này nằm trong ngân sách run.

Giữ nguyên \(z^0\) tham chiếu trong mọi bước. Không nhập nghiệm GA đã lưu làm warm start cho lượt chính.

### 2.5. Ngân sách và hai checkpoint

GA đếm trực tiếp:

- `evaluation_requests`.
- `full_evaluations`: lần decode/validate không lấy từ cache.
- `cache_hits`.
- `surrogate_proposals`: số đề xuất chỉ tính tải/điểm sơ bộ.

Khởi tạo, local search và mọi operator sử dụng chung một bộ đếm và một cơ chế kiểm tra ngân sách. Cache hit không làm tăng full evaluations.

Sau evaluation thứ **33.177** và **33.409**, cập nhật incumbent rồi chụp ngay:

- Nghiệm tốt nhất và report.
- Runtime tích lũy của thuật toán.
- Generation, counters và chứng nhận cận.

Runtime checkpoint được lấy trước thao tác ghi file; thời gian ghi/checkpoint được thống kê riêng để tránh cộng chi phí xuất artifact vào thời gian tối ưu.

Đối với SA lịch sử:

- Giữ nguyên `reported_evaluations = 33409`.
- Ghi `neighbor_evaluations = 33176`.
- Ghi `candidate_evaluations = 33177`, theo quy ước một nghiệm khởi tạo cộng các neighbor.
- Ghi `accounting_basis = reconstructed_from_schedule`.
- Không suy diễn số lời gọi validator thực tế hoặc thời điểm SA đạt cận nếu dữ liệu không lưu.

So sánh tại 33.177 được mô tả là ngân sách theo quy ước candidate đã hiệu chỉnh; GA dùng cache và SA có thể đánh giá lại trạng thái trùng. Không gọi hai đơn vị này là chi phí tính toán hoàn toàn tương đương.

## 3. Runner, quy trình thí nghiệm và lưu kết quả

### Giao diện chạy

Mở rộng `run_ga_experiment.py` với:

- `--algorithms GA`: chỉ chạy GA.
- `--reuse-sa-results <directory>`: nhập kết quả SA; thiếu hoặc sai hash thì báo lỗi, tuyệt đối không fallback sang chạy SA.
- `--ga-profile reference|budget_repair|guided|grouped|resource_crossover|complete`.
- `--checkpoint-evaluations 33177,33409`.
- `--stop-on-bound` và `--no-stop-on-bound`.
- Tách `instance_seed` và `algorithm_seed`; mặc định lượt chính giữ cùng giá trị như bảng.
- `--resume`: bỏ qua run đã hoàn tất và khôi phục run đang dở khi checkpoint hợp lệ.

Các cấu hình cũ tiếp tục dùng profile `reference` nếu không chỉ định profile. Không tự thay đổi kết quả/thư mục của các lệnh cũ.

### Ablation trước lượt chính

Chạy các profile tích lũy:

| Profile | Nội dung |
|---|---|
| reference | GA hiện tại |
| budget_repair | Thêm repair theo ngân sách |
| guided | Thêm mutation chuyển tải |
| grouped | Thêm mutation nhóm |
| resource_crossover | Thêm crossover theo tài nguyên |
| complete | Thêm khởi tạo có hướng dẫn và diversity tách riêng |

Cấu hình ablation:

- Instance: 100, 120, 200 demand, giữ file instance hiện có.
- Algorithm seed: seed chính, seed chính + 1, seed chính + 2.
- Mỗi run: population 20, tối đa 10.000 full evaluations.
- Cho phép dừng khi đạt cận; đánh dấu các run chưa đạt khi hết budget là chưa đạt, không gán thời gian giả.
- Tổng cộng 54 run GA.
- Dùng cùng các cải tiến accounting/telemetry cho mọi profile, giữ operator profile `reference` như hiện tại.

Báo cáo tỷ lệ đạt cận, evaluations tới cận, lightpath cuối, feasibility, tỷ lệ candidate hữu ích và chi phí operator. Kết quả trên ba seed là kiểm chứng giới hạn; không diễn giải thành ưu thế thống kê rộng.

Không tự chọn cấu hình thắng theo từng instance. Nếu profile đầy đủ kém hơn, báo cáo đúng và phân biệt lỗi implementation với chiến thuật không mang lại lợi ích.

### Sáu lượt chính

Sau khi test đạt:

- Chạy profile `complete` trên sáu instance trong bảng.
- Population 20, crossover rate `0.85`, elite ratio `0.10`, tournament size `3`.
- Mutation ban đầu `0.25`, immigrant fraction `0.08`, stagnation window `20`, restart interval `100`.
- Random local search hiện có đặt `0`; tìm kiếm hướng dẫn hoạt động qua operator đã mô tả.
- Budget 33.409, không dừng khi đạt cận.
- Giới hạn bảo vệ 10.000 generations; nếu chưa dùng hết budget thì đánh dấu run chưa hoàn thành ngân sách, không ghi giả đủ evaluations.
- Chạy tuần tự để hạn chế tranh chấp CPU giữa các lượt GA.

SA runtime được giữ nguyên từ lần chạy lịch sử. Báo cáo ghi rõ đây là runtime đo ở hai đợt thực thi khác nhau; không khẳng định benchmark tốc độ trong điều kiện tải máy đồng nhất.

### An toàn dữ liệu và phục hồi

Trước khi chạy:

- Hash các instance, CSV SA, manifest và nghiệm SA được nhập.
- Kiểm tra đúng một nghiệm SA cho mỗi cặp instance/seed.
- Chạy lại strict validator trên allocation SA đã lưu.

Lưu checkpoint nguyên tử sau mỗi 50 generations, tại hai mốc evaluation và khi kết thúc. Checkpoint chứa population, incumbent, RNG state, counters, history, cache và fingerprint cấu hình/code cần cho resume.

Resume từ chối checkpoint khác instance, baseline, profile hoặc cấu hình. Run đã hoàn tất được nhập trực tiếp; run dở khôi phục đầy đủ trạng thái, không chỉ lấy best solution rồi gọi là tiếp tục cùng run.

## 4. Test và tiêu chí chấp nhận

### Unit và kiểm chứng toán học

- Kiểm tra \(L=L_0+A-R\), \(A+R\leq\rho\) và \(L\geq LB\) trên fixture feasible.
- Không cấp chứng nhận tối ưu cho nghiệm infeasible dù số allocation thấp.
- Repair giữ capacity và signature baseline; khôi phục lightpath dư khi xóa vượt \(\rho\).
- Trường hợp thêm tài nguyên vượt ngân sách không thể sửa phải trả infeasible.
- Biên tải: đúng bội số capacity, tải 0 và sai số số thực.
- Mutation đơn: fixture 81 → 79 Gbps giảm một lightpath khi tuyến nhận còn capacity.
- Mutation nhóm: fixture 85 → 79 Gbps cần hai thay đổi phối hợp.
- Candidate giảm lightpath sơ bộ nhưng vi phạm spectrum/MBB phải bị loại.
- Crossover giữ gene hợp lệ, không sửa bố mẹ và tạo kết quả lặp lại được theo seed.
- Diversity nhận biết routing gần nhau dù optical genes khác nhau.
- Elitism không làm tăng lightpath của incumbent feasible.
- Enumerate nghiệm trên fixture nhỏ có số candidate hữu hạn để đối chiếu nghiệm tốt nhất và cận; không suy rộng kết quả fixture thành bảo đảm toàn cục.

### Accounting và runner

- Cache hit không tiêu budget; seed search và mọi full evaluation trong operator đều tiêu budget.
- Dừng đúng budget khi hết giữa thế hệ hoặc giữa tìm kiếm.
- Checkpoint tại từng evaluation lấy incumbent vừa cập nhật.
- Runtime tại 33.177 không lớn hơn runtime tại 33.409.
- Source SA không đổi byte/hash sau import.
- Mock `run_sa` để phát sinh lỗi nếu bị gọi trong chế độ tái sử dụng SA.
- Từ chối source sai hash, sai seed, thiếu nghiệm hoặc infeasible.
- Resume cho cùng kết quả, counters và RNG progression như chạy liền mạch; runtime không cần giống tuyệt đối.
- Checkpoint không tương thích hoặc bị hỏng phải báo lỗi rõ ràng.

### Kiểm tra kết quả và ảnh

- Mỗi mốc có đúng 12 hàng: 6 GA chạy lại và 6 SA nhập.
- Từng cặp khớp instance hash, baseline hash và seed của lượt chính.
- Cả sáu nghiệm GA cuối đều được validator xác nhận feasible.
- Mốc 33.409 phải đạt 219/292/343/396/456/509 lightpath; không đạt thì ghi nhận regression, không tuyên bố cải tiến thành công.
- Không bắt buộc mốc 33.177 đạt cận; biểu đồ dùng đúng kết quả thực đo.
- Giá trị trên ảnh khớp CSV, legend chỉ có GA/SA ở biểu đồ chính, mọi metric là line plot.
- Mở kiểm tra trực quan lightpath, runtime, convergence và gap.
- Chạy toàn bộ pytest; giữ ít nhất mức hiện tại `47 passed + 40 subtests`, cộng các test mới, không bỏ qua test lỗi.

## 5. Artifact và cách sử dụng

Thư mục đích:

```text
figures/ga_refinement/
├── implementation_plan.md
├── report.md
├── comparison_lightpaths.png
├── comparison_runtime.png
├── ga_convergence.png
├── ga_gap_to_bound.png
├── ga_diversity.png
├── operator_effectiveness.png
├── budget_33177/
│   ├── comparison_lightpaths.png
│   └── comparison_runtime.png
├── raw_results/
│   ├── benchmark_manifest.json
│   ├── source_hashes.json
│   ├── convergence.csv
│   ├── operator_stats.csv
│   ├── validation_failures.jsonl
│   ├── budget_33409/
│   │   ├── runs.csv
│   │   └── best_solutions/
│   ├── budget_33177/
│   │   ├── runs.csv
│   │   └── best_solutions/
│   ├── checkpoints/
│   └── logs/
└── ablation/
    ├── runs.csv
    ├── summary.csv
    ├── report.md
    ├── evaluations_to_bound.png
    └── bound_hit_rate.png
```

Hai ảnh cấp ngoài dùng GA tại 33.409 và SA lịch sử; phụ đề ghi rõ ngân sách candidate SA đã hiệu chỉnh là 33.177. Hai ảnh trong `budget_33177/` dùng checkpoint GA tại 33.177.

Biểu đồ runtime dùng giây và trục Y log, có chú thích SA là kết quả lịch sử. Lightpath dùng nhãn GA phía dưới và SA phía trên để tránh chồng số. Không vẽ baseline \(z^0\) trên biểu đồ so sánh chính.

Báo cáo bằng tiếng Việt phải giải thích:

- Vì sao lightpath có thể giữ nguyên sau cải tiến.
- Chứng nhận cận và tình trạng đạt cận của từng run.
- Operator nào có bằng chứng mang lại lợi ích trong ablation.
- Giới hạn của so sánh runtime và accounting SA lịch sử.
- Các run lỗi, thiếu budget hoặc regression nếu có.

Lệnh chạy chính dự kiến, từ thư mục repo:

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

README bổ sung lệnh test, lệnh ablation, lệnh chạy chính và cách resume. Khi triển khai, lưu bản plan này trước khi sửa thuật toán; hoàn tất bàn giao bằng raw results, ảnh và báo cáo thực tế, kể cả khi thí nghiệm không cho thấy operator mới tốt hơn.
