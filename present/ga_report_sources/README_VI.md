# Báo cáo GA — mã LaTeX trong DOCX

## File để sử dụng

- `../paper_GA.docx`: báo cáo đầy đủ dưới dạng mã LaTeX thuần, giống cách lưu của `paper_SA.docx`.
- `paper_GA.tex`: cùng nội dung với DOCX, tránh lỗi khi copy từ Word.
- `section_v_ga.tex`: riêng phần V, để thay phần thuật toán trong project Overleaf hiện có.
- `section_vi_vii_ga.tex`: nguồn phần VI–VII; bảng có marker được builder điền trực tiếp từ CSV vào `paper_GA.tex` và DOCX.
- `figures/`: ảnh lightpath và running time bằng tiếng Anh, có cả PNG và PDF vector.
- `abstract_GA_optional.tex`: abstract GA gợi ý, chưa áp dụng vào báo cáo chính.
- `report_checks.json`: kiểm tra bảo toàn nguồn, hash dữ liệu/mã, kết quả kiểm tra lại nghiệm và giới hạn kiểm chứng LaTeX.
- `../paper_GA_overleaf.zip`: bộ mã và ảnh để dùng trong project Overleaf của bạn; không chứa thư mục bibliography gốc.
- `../paper_GA_VI.docx`: bản giữ nội dung Phần I--IV và dịch toàn bộ từ Phần V sang tiếng Việt.
- `paper_GA_VI.tex` và `../paper_GA_VI_overleaf.zip`: mã/ảnh Overleaf của bản dịch tiếng Việt.

## Cách đưa lên Overleaf

1. Trong project Overleaf đang có của paper SA, giữ thư mục `Biblio/` và các thiết lập IEEEtran hiện có.
2. Dùng nội dung `paper_GA.tex` thay nội dung file chính; hoặc mở `paper_GA.docx`, chọn toàn bộ nội dung rồi copy dưới dạng văn bản thuần. DOCX chứa mã nguồn, không phải bản paper đã dàn trang.
3. Upload bốn ảnh `figures/ga_comparison_lightpaths.png`, `figures/ga_comparison_runtime.png`, `figures/ga_comparison_full_evaluations.png` và `figures/ga_comparison_gap_to_bound.png` đúng thư mục `figures/`. Bản PDF vector tương ứng cũng được cung cấp nếu muốn thay đuôi file trong `includegraphics`. Với bản tiếng Việt, dùng các file có hậu tố `_vi`.
4. Nếu chỉ muốn phần V, copy toàn bộ `section_v_ga.tex` thay section SA/RL trong project; phần này sử dụng các label và package sẵn có của `paper_SA.docx`.
5. Biên dịch bằng pdfLaTeX trong project IEEEtran. Chỉ đổi abstract sang nội dung gợi ý nếu bạn muốn đồng bộ phần đầu thành bài GA.

Không có LaTeX engine trên máy làm việc để thực hiện biên dịch PDF. Đã kiểm tra cân bằng môi trường, dấu ngoặc, label, ref/eqref, thứ tự section và sự trùng khớp nội dung DOCX–TEX. Đây không thay thế kiểm tra biên dịch thực tế. DOCX nguồn không nhúng các entry BibTeX; những file `.bib` lịch sử trong workspace không có 16 citation key của nguồn. Vì vậy cần dùng thư mục `Biblio` của project Overleaf gốc; package không giả lập tài liệu tham khảo hoặc tự thay các entry này.

## Phạm vi giữ nguyên và cập nhật

- Giữ nguyên 765 paragraph từ đầu `paper_SA.docx` đến ngay trước section V: cả nội dung chữ và XML paragraph sau chuẩn hóa namespace. Các phần I–IV, biến, mô hình, phương trình, ràng buộc, title, tác giả và abstract nguồn được giữ nguyên.
- Do yêu cầu giữ nguyên phần đầu, abstract chính vẫn nhắc simulated annealing. File abstract GA gợi ý được tách riêng để tránh âm thầm thay phần bạn yêu cầu bảo toàn. Đây là điểm biên tập cần chọn trước khi nộp bài.
- Section V được thay bằng mô tả profile `lightpath_beam` hiện tại; không lấy GA legacy hoặc mặc định `reference` làm thuật toán chính.
- Section VI được cập nhật bằng pilot đã lưu, gồm số lightpath, runtime, hai baseline và hai traffic profile. Section VII được viết lại theo GA và mức bằng chứng thực tế. Acknowledgment và lệnh bibliography cuối tài liệu lấy nguyên từ nguồn.
- Văn bản mới bằng tiếng Anh, đồng bộ với paper SA. Báo cáo đầy đủ dài hơn section SA ban đầu do có diễn giải, công thức và giả mã; chưa rút gọn theo giới hạn trang hội nghị.

## Các góp ý PDF đã được xử lý trong phần V

| Góp ý tham khảo | Cách xử lý cho GA |
|---|---|
| Biến x, y, z biểu diễn cụ thể thế nào? | Công thức ánh xạ route gene sang x, allocation sang z, tổng slot sang y; q+/q-/z-bar được suy ra từ baseline. |
| Tại sao có những hằng số cấu hình? | Phân biệt C/W/rho là input; population, beam width/depth, tỷ lệ mutation và ngưỡng stagnation là lựa chọn tính toán. Không coi 80 Gbps là hằng số của thuật toán. |
| Candidate IP/optical paths có cố định? | Sinh trước, đóng băng trong instance; baseline paths thiếu được nối thêm. Slot khả dụng được tính lại theo candidate và baseline. |
| Repair thất bại thì làm gì? | Ghi decode/constraint violation; candidate có thể tồn tại trong population nhưng không thay incumbent feasible. Không bảo đảm mọi child feasible. |
| Khám phá/khai thác thay đổi ra sao? | Hai diversity distance; ngưỡng 0.45; lịch 20/60/120 stagnant generations; immigrants thực sự chỉ xuất hiện từ 20; restart theo 100. |
| Ngân sách tái cấu hình nào? | Một ngân sách tổng A+R <= rho, đúng phần IV; không thêm ba ngân sách riêng. |
| Thứ tự các bước và giới hạn vòng lặp? | Giả mã đầy đủ, evaluation khác generation, dừng bound kiểm tra tại ranh giới scoring batch, cập nhật incumbent mỗi full evaluation. |

## Những điểm chính xác theo code cần lưu ý khi thuyết trình

1. `_repair` so sánh gene triples, không biết slot đã decode. Chỉ `StrictValidator` mới tính A/R từ allocation thật. Vì vậy không gọi gene repair là chứng nhận feasibility.
2. Population bắt đầu bằng baseline đã repair; baseline nguyên gốc được evaluate và giữ làm incumbent trước đó. Mục tiêu 5+4 guided seeds có thể không đủ vì trùng hoặc hết budget.
3. `slot_hint` có thể khác slot allocation. `least_fragmentation` đếm slot kề đã dùng trên chính optical path và tie-break bằng index nhỏ nhất; không phải một bộ tối ưu fragmentation toàn cục.
4. Beam có thể trả endpoint chưa giảm surrogate để khám phá. Giảm surrogate không chứng minh giảm lightpath feasible sau repair.
5. Rank dùng lightpath rồi distance rồi bandwidth-weighted IP hop count. Trường `delay_cost` không phải độ trễ lan truyền đo được.
6. Infeasible violation score của code có chuẩn hóa capacity excess bằng 80. Đây là chi tiết rank trong nhóm infeasible, không thay capacity của mô hình.
7. Population elitism và incumbent là hai cơ chế riêng. Incumbent được giữ độc lập và cập nhật ngay; không khẳng định mọi cá thể hoặc mọi generation đều cải thiện.
8. `stop_on_bound` có thể hoàn thành scoring batch đang chạy trước khi dừng. `evaluations_to_bound` vì vậy có thể nhỏ hơn tổng `full_evaluations` cuối run.

## Dữ liệu thực nghiệm sử dụng

Nguồn: `figures/ga_lightpath_study/raw_results/pilot_runs.csv`, 144 run pilot, trong đó 36 GA mới và 36 SA tạo 36 cặp chính. Builder kiểm tra lại tất cả 144 allocation cuối bằng strict validator và 12 baseline trước khi ghi bảng.

Instance thực tế: C=80 Gbps, W=70, rho=35; 10 optical nodes/28 directed optical arcs; 6 IP nodes/16 directed IP arcs. Metadata study có chỗ ghi 100/120/50 không khớp, nên báo cáo chỉ công bố giá trị từ instance và chỉ gọi đây là pilot đã hoàn tất. Không tái chạy solver trong công việc biên soạn báo cáo.

GA thắng SA ở 36 cặp pilot nhưng ngân sách thực dùng khác nhau. Ở 18 cặp random-k-shortest, GA mới hòa profile `complete` về lightpath; `complete` là GA đối chứng đã qua cải tiến, không phải GA đầu tiên. Không suy rộng thành bằng chứng beam mới tốt hơn GA trước trên mọi bộ số liệu.

## Tái tạo

Từ root workspace:

```powershell
python ga-eon-optimization/present/ga_report_sources/build_report.py
```

Lệnh này tạo lại DOCX, TEX đầy đủ, hai biểu đồ, file kiểm tra và ZIP từ nguồn đã lưu; không sửa thuật toán hoặc chạy lại GA/SA. Cần Python có `python-docx`, `lxml`, `matplotlib` và các dependency của `strict_eon`/`strict_decoder`.
