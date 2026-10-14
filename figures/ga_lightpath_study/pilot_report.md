# Báo cáo pilot: GA hướng trực tiếp vào giảm lightpath

Mỗi dòng so sánh dùng cùng instance hash, baseline hash và algorithm seed. Baseline được tạo và strict-validate trước khi gọi GA hoặc SA.

- Run feasible hoàn tất: **144**; lỗi hoặc bị loại: **0**.
- Nghiệm chạm cận `L(z0) - rho`: **36/144**.
- GA có cache; SA có thể đánh giá lại trạng thái trùng. Cùng số evaluation không đồng nghĩa chi phí CPU hoàn toàn tương đương.
- Runtime được đo trong hai process có thể chạy song song; bảng/ảnh tách `optimization_runtime_s`, `checkpoint_io_s` và `wall_clock_s`.

## So sánh ghép cặp

| Đối chiếu GA mới trừ đối chiếu | Số cặp | Thắng | Hòa | Thua | Chênh lệch LP trung bình |
|---|---:|---:|---:|---:|---:|
| GA đối chứng | 36 | 0 | 34 | 2 | 0.056 |
| GA + move | 36 | 4 | 31 | 1 | -0.083 |
| SA | 36 | 36 | 0 | 0 | -14.500 |
