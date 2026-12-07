# `results/instances/` — 114 instance tĩnh đã đóng băng

Thư mục này **không phải** kết quả của bài toán demand động. Nó là **kho bằng
chứng** cho một bài test, và đó là lý do duy nhất nó còn ở đây sau khi dọn repo.

## Nó là gì

114 file JSON, mỗi file là một `StrictInstance` schema-v2 của bài toán
**một-thời-điểm** (20–200 demand), sinh ra trong giai đoạn nghiên cứu trước.
Mỗi file mang sẵn `instance_hash` và `initial_state_hash` đã tính tại thời điểm
tạo ra nó.

## Vì sao phải giữ

Phần rolling thêm một loạt trường mới vào `StrictInstance`:

```
transceivers · previous_routes · local_arcs · slot_index · objective_weights
```

Nếu những trường đó lọt vào payload dùng để băm, **mọi hash đã lưu trong dữ liệu
cũ sẽ lệch** — và mọi checkpoint, mọi fingerprint `--resume`, mọi dòng kết quả đã
commit đều trở thành rác mà không có lỗi nào được ném ra.

Giải pháp trong `strict_eon.instance_to_dict` là: **chỉ phát khoá mới khi nó khác
giá trị mặc định**. 114 file này là bằng chứng rằng mẹo đó đúng.

## Ai đọc nó

[`tests/test_strict_instance_schema.py`](../../tests/test_strict_instance_schema.py)

Với **từng** file, test nạp lại instance, tính lại hash, và yêu cầu:

- `assign_hashes` tái tạo **đúng** hash đã lưu trong file;
- `instance_to_dict` tái tạo **đúng** payload, từng khoá một.

Test tự bỏ qua nếu thư mục trống, nên xoá nó sẽ **không làm test đỏ** — nó chỉ
âm thầm mất gần hết sức mạnh, tụt từ 116 xuống 2 instance. Đó chính là kiểu hỏng
mà bộ test này sinh ra để ngăn, nên đừng xoá.

## Có cần khi chạy thuật toán không

Không. Luồng rolling (`run_dynamic_study.py`) không đọc thư mục này. Chỉ `pytest`
đọc nó.
