# Báo cáo GA refinement

GA được chạy lại; SA được nhập từ kết quả lịch sử đã hash và strict-validate.

| Demand | LB | GA@33177 | GA@33409 | SA | Eval GA đạt LB | Runtime GA (s) | Runtime SA lịch sử (s) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 219 | 219 | 219 | 221 | 231 | 195.905 | 779.532 |
| 120 | 292 | 292 | 292 | 294 | 192 | 258.200 | 1132.636 |
| 140 | 343 | 343 | 343 | 343 | 206 | 275.475 | 1437.946 |
| 160 | 396 | 396 | 396 | 398 | 201 | 313.243 | 1821.586 |
| 180 | 456 | 456 | 456 | 456 | 161 | 356.313 | 1672.010 |
| 200 | 509 | 509 | 509 | 511 | 186 | 370.218 | 2004.369 |

## Diễn giải

Với rho=50, cận dưới là L(z0)-50. Khi GA feasible và đạt cận này, số lightpath đã tối ưu theo constraint hiện tại; operator mới được đánh giá thêm bằng evaluations cần để đạt cận.

SA lịch sử ghi 33.409 evaluations theo công thức cũ. Lịch nhiệt thực tế tương ứng 33.176 neighbor evaluations và 33.177 candidate evaluations nếu tính thêm trạng thái khởi tạo.

Runtime SA và GA được đo ở hai đợt chạy khác nhau. Biểu đồ runtime trình bày số đo thực tế, không được dùng như benchmark tốc độ trên tải máy đồng nhất.

## Kết quả ablation (3 instance × 3 seed; tối đa 10.000 full evaluations)

| Profile | Đạt cận | Mean full evaluations đến cận |
|---|---:|---:|
| reference | 8/9 | 894.1 |
| budget_repair | 9/9 | 809.2 |
| guided | 9/9 | 326.0 |
| grouped | 9/9 | 240.3 |
| resource_crossover | 9/9 | 186.6 |
| complete | 9/9 | 207.8 |

Repair theo ngân sách nâng tỷ lệ đạt cận từ 8/9 lên 9/9. Guided và grouped giảm mạnh evaluations đến cận. Resource crossover có trung bình thấp nhất (186,6), còn profile complete đạt cận 9/9 với 207,8 evaluations trung bình. Vì vậy kết quả này chứng minh lợi ích theo bộ thử giới hạn, nhưng không chứng minh complete nhanh hơn resource_crossover trên mọi instance.
