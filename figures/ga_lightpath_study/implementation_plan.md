# Cải tiến GA hướng trực tiếp vào giảm lightpath

## Thiết kế đã khóa

- Topology hiện có; capacity 100 Gbps, spectrum 120 slots, `rho=50`, strict-MBB và tập 10 candidate paths.
- Mỗi phase dùng hai baseline strict-valid: `random-k-shortest` và `shortest-path`; traffic gồm `uniform` và `hotspot` (60% đích thuộc 20% IP node).
- Pilot: demand 20/60/100, 3 seed, GA đối chứng + GA move + GA beam + SA. Kiểm chứng: 20/40/60/80/90/100, 3 seed, GA đối chứng + GA beam + SA.
- `complete` là GA đối chứng đóng băng. `lightpath_move` thử tối đa 12 route thay thế để vượt ngưỡng capacity; `lightpath_beam` thêm beam width 4/depth 4, tối đa 8 demand và 12 mở rộng mỗi mức.
- Mọi ứng viên cuối đều repair, decode spectrum và strict-validate; surrogate chỉ chọn hướng, không chứng nhận feasibility.
- GA/SA dùng cùng instance và baseline hash. GA checkpoint theo ranh giới thế hệ mỗi 300 s; state, RNG, cache và hash cấu hình được giữ để resume.

## Accounting và tiêu chí

Ghi candidate request, full evaluation, cache hit, validator call, surrogate proposal, thời gian operator, optimisation, checkpoint và wall-clock. Dừng sớm chỉ khi nghiệm feasible chạm cận chứng minh `L(z0)-rho`; nếu cận không đạt, tiêu hết budget. Kết luận cải thiện lightpath chỉ khi chênh lệch ghép cặp trung bình âm, số thắng lớn hơn thua và feasibility không giảm.
