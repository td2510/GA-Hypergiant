# GA cho bài toán demand động — tài liệu triển khai chi tiết

Tài liệu này giải thích **toàn bộ** cách GA được triển khai cho bài toán demand động, từ con số đầu tiên trong file CSV đến bảng kết quả cuối cùng.

**Nó được viết cho người chưa biết gì về mạng quang và chưa biết gì về thuật toán di truyền.** Mọi thuật ngữ đều được định nghĩa ở lần xuất hiện đầu tiên. Mọi khái niệm trừu tượng đều đi kèm **một ví dụ bằng số thật lấy từ dataset đang dùng**, không phải số minh hoạ.

### Đọc tài liệu này thế nào

| Bạn là | Đọc |
|---|---|
| Chưa biết gì về mạng / GA | Đọc tuần tự từ §0. Phần §1–§3 là nền tảng, không bỏ được |
| Đã biết mạng quang, muốn hiểu GA | Lướt §1–§2, đọc kỹ §6–§8 |
| Đã biết GA, muốn hiểu bài toán | Đọc §1–§3, lướt §7 |
| Chỉ cần biết kết quả | §12 |
| Đang sửa code | §5 (bản đồ file) → §10 (khác biệt) → §13 (tra ký hiệu) |

**Ví dụ chạy suốt tài liệu.** Để không phải đổi ngữ cảnh liên tục, tài liệu dùng đi dùng lại một số đối tượng cụ thể:

| Đối tượng | Là gì |
|---|---|
| `arc[3]` | IP link giữa router `ip_1` và `ip_16` |
| `h_dyn_9` | một request thật của hypergiant `hg_2`, 12,203 Gbps |
| `arc[55]` | IP link bận nhất mạng (`ip_14` ↔ `ip_26`) |
| `t₀ … t₁₁` | 12 mốc tái tối ưu, cách nhau 2 giờ |

**Tài liệu liên quan:**

| File | Nội dung |
|---|---|
| `DYNAMIC_DATA_FLOW.md` | Bản ngắn về luồng dữ liệu + cách tạo input mới |
| `ROLLING_IMPLEMENTATION.md` | Nhật ký triển khai theo mốc, các giả thuyết đã bác bỏ |
| `RESULTS.md` | Bảng kết quả đầy đủ |
| `present/paper_GA_dynamic.docx` | Bản thảo paper |
| **tài liệu này** | **Giải thích kỹ thuật đầy đủ cho người mới** |

---

## Mục lục

**Phần A — Hiểu bài toán** (không cần biết gì trước)

0. [Từ điển thuật ngữ](#0-từ-điển-thuật-ngữ)
1. [Mạng này là gì — hai tầng chồng lên nhau](#1-mạng-này-là-gì--hai-tầng-chồng-lên-nhau)
2. [Bài toán: demand, đường đi, tải, dung lượng](#2-bài-toán-demand-đường-đi-tải-dung-lượng)
3. [Vì sao "động" khác "tĩnh"](#3-vì-sao-động-khác-tĩnh)

**Phần B — Dữ liệu**

4. [Dữ liệu đầu vào, đọc bằng số thật](#4-dữ-liệu-đầu-vào-đọc-bằng-số-thật)

**Phần C — Thuật toán**

5. [Kiến trúc: hai vòng lặp lồng nhau](#5-kiến-trúc-hai-vòng-lặp-lồng-nhau)
6. [Nhiễm sắc thể — GA mô tả một nghiệm thế nào](#6-nhiễm-sắc-thể--ga-mô-tả-một-nghiệm-thế-nào)
7. [Vòng trong — một thế hệ GA làm gì](#7-vòng-trong--một-thế-hệ-ga-làm-gì)
8. [Vòng ngoài — cuốn chiếu qua 12 mốc](#8-vòng-ngoài--cuốn-chiếu-qua-12-mốc)
9. [Giữa hai mốc — mô phỏng chấp nhận](#9-giữa-hai-mốc--mô-phỏng-chấp-nhận)

**Phần D — Thực hành**

10. [Khác biệt với GA cũ, chi tiết từng file](#10-khác-biệt-với-ga-cũ-chi-tiết-từng-file)
11. [Ba lỗi mô hình chỉ lộ ra khi chạy dữ liệu thật](#11-ba-lỗi-mô-hình-chỉ-lộ-ra-khi-chạy-dữ-liệu-thật)
12. [Cách chạy và kết quả](#12-cách-chạy-và-kết-quả)
13. [Phụ lục: tra nhanh ký hiệu ↔ code](#13-phụ-lục-tra-nhanh-ký-hiệu--code)

---

## 0. Từ điển thuật ngữ

Bảng này để **tra lại** khi quên. Đừng cố học thuộc — mỗi mục đều được giải thích kỹ ở phần tương ứng.

### Thuật ngữ mạng

| Thuật ngữ | Nghĩa trong một câu | Ví dụ thật | Giải thích ở |
|---|---|---|---|
| **PoP** (node quang) | Một toà nhà/trạm có thiết bị quang | `opt_15` | §1.1 |
| **Sợi quang** (fiber) | Cáp vật lý nối hai PoP | `opt_1 — opt_15` | §1.1 |
| **Bước sóng** (slot) | Một "làn đường" màu riêng trong sợi; mỗi sợi có 100 làn | làn số 7 | §1.1 |
| **Router** (node IP) | Thiết bị định tuyến gói tin, đặt **bên trong** một PoP | `ip_1` nằm ở `opt_1` | §1.2 |
| **IP link** / **arc** | Đường ống logic nối hai router | `arc[3]` = `ip_1`↔`ip_16` | §1.2 |
| **Đường quang** (optical path) | Dãy sợi mà một IP link đi qua | `opt_1→opt_15→opt_4→opt_16` | §1.2 |
| **Lightpath** | **Một** kênh 50 Gbps chạy trên **một** bước sóng dọc **một** đường quang | §1.3 | §1.3 |
| **Transceiver** | Bộ thu-phát; mỗi lightpath tiêu **2 cái** (một mỗi đầu) | mỗi router có 100 | §2.5 |
| **Demand** | Một yêu cầu "chuyển X Gbps từ router A tới router B" | `h_dyn_9`, 12,2 Gbps | §2.1 |
| **Hypergiant** | Nhà cung cấp nội dung lớn (CDN) cắm vào mạng ở nhiều điểm | `hg_2` | §4.4 |
| **Peering** | Điểm mà hypergiant bơm traffic vào mạng | `cdn_10` tại `ip_3` | §4.4 |
| **Blocking** | Lưu lượng bị từ chối vì không còn chỗ | 5,17 % | §9 |
| **MBB** (make-before-break) | Bật cái mới **trước** khi tắt cái cũ, để không đứt dịch vụ | §7.4 | §7.4 |

### Thuật ngữ thuật toán di truyền

| Thuật ngữ | Nghĩa trong một câu | Giải thích ở |
|---|---|---|
| **Nhiễm sắc thể** (chromosome) | Một nghiệm ứng viên, mã hoá thành danh sách số | §6 |
| **Genotype** | Bản mã hoá — cái GA thao tác | §6.1 |
| **Phenotype** | Cấu hình mạng thật — cái genotype *nở ra* sau khi giải mã | §6.1 |
| **Gene** | Một phần tử của nhiễm sắc thể | §6.2 |
| **Quần thể** (population) | Tập 20 nhiễm sắc thể đang được tiến hoá | §7.1 |
| **Thế hệ** (generation) | Một vòng lặp: đánh giá → chọn lọc → lai ghép → đột biến | §7.1 |
| **Chọn lọc** (selection) | Chọn cha mẹ, nghiêng về cá thể tốt | §7.7 |
| **Lai ghép** (crossover) | Trộn hai nhiễm sắc thể cha mẹ thành con | §7.7 |
| **Đột biến** (mutation) | Thay đổi ngẫu nhiên một phần nhiễm sắc thể | §7.7 |
| **Elite** | Cá thể tốt nhất, được giữ nguyên sang thế hệ sau | §7.7 |
| **Fitness / thứ hạng** | Độ tốt của một nghiệm; ở đây là một **bộ 4 số** | §7.6 |
| **Repair** | Sửa nhiễm sắc thể cho hợp lệ về mặt cấu trúc trước khi chấm | §7.2 |
| **Decode** | Biến genotype thành cấu hình vật lý | §7.4 |
| **Validate** | Kiểm 11 nhóm ràng buộc, **không sửa** | §7.5 |

### Ký hiệu toán

| Ký hiệu | Đọc là | Giá trị thật |
|---|---|---|
| `z⁰` | cấu hình lightpath **đang chạy** trước khi tối ưu | 175 lightpath ở mốc đầu |
| `z*` | cấu hình GA chọn | ~273 lightpath |
| `q⁺` | số lightpath **thêm vào** | |
| `q⁻` | số lightpath **tháo đi** | |
| `ρ` (rho) | ngân sách: `q⁺ + q⁻ ≤ ρ` | ≈ 42 |
| `r` | tỉ lệ sinh ra `ρ`: `ρ = ⌈r·|L|⌉` | 0,15 |
| `B` | dung lượng dùng được của **một** lightpath | 50 Gbps |
| `s` | biên an toàn (chừa chỗ trống) | 0 … 0,30 |
| `W` | số bước sóng trên một sợi | 100 |
| `tₙ` | mốc tái tối ưu thứ n | `126 + 8n` |

---

## 1. Mạng này là gì — hai tầng chồng lên nhau

Đây là phần nền. Nếu hiểu đúng ba hình dưới đây thì mọi thứ còn lại chỉ là chi tiết.

Mạng của nhà cung cấp dịch vụ Internet (ISP) trong bài toán này có **hai tầng**. Chúng tồn tại **đồng thời**, mô tả **cùng một mạng** ở hai mức độ trừu tượng khác nhau.

### 1.1 Tầng quang — phần vật lý có thật

Đây là cáp quang chôn dưới đất.

```
             opt_4 ─────────── opt_16
            ╱    ╲                │
       opt_15     opt_13          │
        │                         │
      opt_1 ────────────────── opt_6
```

Hai khái niệm:

**PoP** (*Point of Presence*, trong code là **node quang**, `opt_0` … `opt_18`) là một địa điểm vật lý — một toà nhà hoặc trạm viễn thông có đặt thiết bị quang. Mạng thật có **19 PoP**.

**Sợi quang** (*fiber*) là đoạn cáp nối hai PoP. Mạng thật có **29 sợi**. Sợi là **hai chiều**: ánh sáng chạy được cả hai hướng trên cùng một sợi cáp.

Điểm quan trọng nhất của tầng quang: **mỗi sợi chở được 100 "bước sóng" độc lập.**

Hãy hình dung sợi quang như một đường cao tốc có 100 làn, mỗi làn một màu ánh sáng khác nhau:

```
Sợi opt_1 ── opt_15, nhìn "bên trong":

  bước sóng:   0    1    2    3    4    5    6    7   ...   99
             ┌────┬────┬────┬────┬────┬────┬────┬────┬ ─── ┬────┐
             │    │ ██ │    │    │ ██ │    │    │    │     │    │
             └────┴────┴────┴────┴────┴────┴────┴────┴ ─── ┴────┘
                    ▲              ▲
                    │              └── làn 4 đang bị chiếm
                    └── làn 1 đang bị chiếm
```

Trong code, bước sóng được gọi là **slot** và đánh số `0..99`.

> ⚠️ **Cảnh báo về chữ "slot".** Trong repo này chữ *slot* mang **hai nghĩa hoàn toàn khác nhau**:
>
> | Ngữ cảnh | "slot" nghĩa là |
> |---|---|
> | `LightpathGene.slot`, `spectrum_violations`, `S_free` | **bước sóng** (làn ánh sáng) |
> | `slot_index`, `slots_held`, `SlotOutcome`, `SlotDemands` | **mốc thời gian** (1 trong 12 epoch 2 giờ) |
>
> Đây là nguồn nhầm lẫn lớn nhất khi đọc code. Tài liệu này luôn nói rõ **"bước sóng"** hoặc **"mốc"**.

### 1.2 Tầng IP — phần logic

Tầng IP là cái mà gói tin "nhìn thấy". Nó không biết gì về sợi cáp.

**Router** (trong code là **node IP**, `ip_0` … `ip_28`) là thiết bị chuyển tiếp gói tin. Mạng thật có **29 router**.

Mỗi router **nằm bên trong một PoP**. Quan hệ này gọi là *collocation*:

```
ip_1  ──đặt tại──►  opt_1
ip_16 ──đặt tại──►  opt_16
ip_23 ──đặt tại──►  opt_1     ← cùng PoP với ip_1!
ip_25 ──đặt tại──►  opt_1     ← cũng vậy
```

Nhiều router có thể ở chung một PoP. Chi tiết tưởng chừng vô hại này về sau gây ra một lỗi làm **mọi nghiệm đều bất khả thi** (§11.1).

**IP link** (trong code gọi là **arc**) là một đường ống logic nối hai router. Mạng thật có **70 IP link**.

### 1.3 Lightpath — cái nối hai tầng

Đây là khái niệm trung tâm của cả bài toán. Hãy đọc chậm phần này.

Một IP link là **logic** — nó không phải vật chất. Muốn nó thật sự chở được dữ liệu, phải có **ánh sáng chạy dọc các sợi quang** nối hai đầu.

Lấy `arc[3]` làm ví dụ, đây là số liệu thật trong dataset:

```
TẦNG IP
                    arc[3]
       ip_1  ●━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━●  ip_16
             ┆                               ┆
      đặt tại┆                               ┆đặt tại
─────────────┆───────────────────────────────┆──────────────
             ▼                               ▼
TẦNG QUANG
       opt_1 ○────── opt_15 ──────○ opt_4 ───○ opt_16
              sợi 1         sợi 2       sợi 3
```

Đường `opt_1 → opt_15 → opt_4 → opt_16` gọi là **đường quang** (*optical path*) của `arc[3]`. Nó gồm **3 sợi**.

**Một lightpath là: một bước sóng cụ thể, chiếm trên TOÀN BỘ các sợi của đường quang đó.**

```
Lightpath A = (arc[3], đường quang 0, bước sóng 7)

  sợi opt_1—opt_15 :  ...│ 7 │...   ██ bị chiếm
  sợi opt_15—opt_4 :  ...│ 7 │...   ██ bị chiếm
  sợi opt_4—opt_16 :  ...│ 7 │...   ██ bị chiếm
                          ▲
                          └── CÙNG một số, trên CẢ BA sợi
```

**Vì sao phải cùng một số trên cả ba sợi?** Vì ánh sáng đi xuyên suốt từ đầu đến cuối mà không bị chuyển đổi — đây là mạng *transparent*. Không có thiết bị đổi màu ở giữa. Nếu bước sóng 7 bận ở sợi thứ hai thì lightpath này **không đặt được**, dù bước sóng 7 còn trống ở hai sợi kia. Ràng buộc đó có tên riêng: **continuity bước sóng**.

Mỗi lightpath chở được **50 Gbps** (xem §2.4 — con số này có một cái bẫy).

Một IP link có thể có **nhiều lightpath** cùng lúc, mỗi cái một bước sóng khác nhau:

```
arc[3] có 3 lightpath  ⇒  dung lượng = 3 × 50 = 150 Gbps

  sợi opt_1—opt_15 :  │ 0 │ 1 │ 2 │ 3 │ 4 │ 5 │ 6 │ 7 │ 8 │ ...
                            █           █           █
                            ▲           ▲           ▲
                        lightpath   lightpath   lightpath
                            A           B           C
```

**Đây chính là biến quyết định quan trọng nhất của bài toán:** *mỗi IP link nên có bao nhiêu lightpath?*

- Quá ít → không chở nổi lưu lượng, phải từ chối khách.
- Quá nhiều → tốn bước sóng và tốn transceiver, mà vẫn chạy không tải.

### 1.4 Vì sao IP link được lưu dưới dạng `(min, max)`

Trong code, `arc[3]` được lưu là cặp số `(1, 16)` — tức `(min(1,16), max(1,16))`.

Lý do: một IP link nối hai router `u` và `v`, và cặp này viết được **hai cách**: `(1,16)` hoặc `(16,1)`. Nhưng đó là **một sợi cáp duy nhất**. Quy ước "số nhỏ đứng trước" bảo đảm mỗi link có **đúng một tên gọi**.

```python
def _canonical(u, v):
    return (u, v) if u <= v else (v, u)
```

Nhờ vậy, một demand đi `… → ip_1 → ip_16 → …` và một demand khác đi `… → ip_16 → ip_1 → …` **cộng tải vào cùng một ô**:

```
demand A:  … → ip_1  → ip_16 → …    hop (1,16)  ─┐
                                                  ├─► arc[3]   tải CỘNG DỒN
demand B:  … → ip_16 → ip_1  → …    hop (16,1)  ─┘
```

Điều này **bắt buộc**, vì một lightpath là thực thể **hai chiều**: 50 Gbps của nó dùng chung cho cả hai hướng. Nếu tách hai hướng thành hai thực thể riêng, ta sẽ cấp **gấp đôi** số lightpath cần thiết.

> Chữ **"arc"** (cung) là di sản từ bản GA cũ, nơi mô hình thật sự **có hướng**. Trong bản động nó chỉ còn nghĩa *"định danh của một IP link"*. Đọc `ip_arc=3` nên hiểu là **"link số 3"**, không phải "mũi tên số 3".
>
> Quy mô: mô hình có hướng cho **140** thực thể; mô hình vô hướng cho **70**. Giảm một nửa không gian tìm kiếm.

### 1.5 Con số của mạng thật

| Đại lượng | Giá trị |
|---|---|
| PoP (node quang) | **19** |
| Sợi quang | **29** |
| Bước sóng trên mỗi sợi | **100** |
| Router (node IP) | **29** |
| IP link (arc) | **70** |
| Trong đó **nội bộ PoP** | **11** (xem bên dưới) |
| Transceiver mỗi router | **100** |
| Lightpath của cấu hình gốc `y⁰` | **175** |

**11 IP link nội bộ PoP** là trường hợp đặc biệt: hai router ở **cùng một PoP**, nên IP link giữa chúng **không đi qua sợi quang nào cả** — chỉ là một sợi cáp ngắn trong cùng toà nhà.

```
arc[5] = ip_1 ↔ ip_23      cả hai đều đặt tại opt_1
arc[6] = ip_1 ↔ ip_25      cả hai đều đặt tại opt_1
```

Lightpath trên những link này:

| | Lightpath nội bộ PoP |
|---|---|
| Chiếm bước sóng? | ❌ Không — không đi qua sợi nào |
| Tiêu transceiver? | ✅ Có, 2 cái như mọi lightpath |
| Tính vào tổng số lightpath? | ✅ Có |
| Mã trong code | `slot = LOCAL_SLOT = -1` |

11 arc này, 21 lightpath trong `y⁰`, và việc quên xử lý chúng đã làm mọi nghiệm bất khả thi (§11.1).

---

## 2. Bài toán: demand, đường đi, tải, dung lượng

### 2.1 Demand là gì

Một **demand** là một yêu cầu: *"hãy chuyển X Gbps từ router A tới router B"*.

Đây là một demand thật, lấy nguyên từ dataset:

```
request  h_dyn_9
  loại           : H  (hypergiant — traffic của một CDN lớn)
  hypergiant     : hg_2
  nguồn          : ip_12
  đích           : ip_4
  băng thông     : 12,203 Gbps
  sống từ        : t = 1,044  đến  t = 174,795   (đơn vị 15 phút)
```

| Trường | Nghĩa |
|---|---|
| `request_id` | mã định danh, duy nhất |
| `traffic_type` | `H` = hypergiant (CDN), `BG` = background (traffic nền) |
| `hypergiant_id` | CDN nào; rỗng nếu là `BG` |
| `src_ip`, `dst_ip` | router nguồn và đích |
| `bandwidth_gbps` | lượng băng thông cần, **liên tục** trong suốt thời gian sống |
| `arrival_time`, `end_time` | mốc đến và mốc rời |

Dataset có **2 036 request**, trong đó 1 422 là `H` và 614 là `BG`. Băng thông từ 1,87 đến 26,59 Gbps, trung bình 14,1 Gbps.

**Lưu ý quan trọng:** một request **không** chọn bước sóng, **không** chọn lightpath, **không** chọn đường quang. Nó chỉ chọn **đường đi ở tầng IP**. Từ đó mới suy ra cần bao nhiêu lightpath.

### 2.2 Đường ứng viên

Demand không được tự do chọn đường tuỳ ý. Mỗi cặp (nguồn, đích) có sẵn một **danh sách 10 đường ứng viên** do bộ sinh dữ liệu tính trước.

Với `h_dyn_9` (sau khi tầng peering đổi nguồn — xem §4.4):

```
demand: ip_3 → ip_4,  12,203 Gbps

  đường[0] = ip_3 → ip_26 → ip_14 → ip_4                    đi qua arc 13, 55, 16
  đường[1] = ip_3 → ip_28 → ip_26 → ip_14 → ip_4            đi qua arc 14, 69, 55, 16
  đường[2] = ip_3 → ip_28 → ip_9 → ip_26 → ip_14 → ip_4     đi qua arc 14, 39, 38, 55, 16
  đường[3] = ip_3 → ip_26 → ip_14 → ip_16 → ip_4            đi qua arc 13, 55, 51, 17
  ...                                                        (tổng cộng 10 đường)
```

**GA chỉ cần chọn một số từ 0 đến 9.** Đó là toàn bộ quyết định định tuyến cho demand này.

Đây là lý do nhiễm sắc thể rất gọn (§6.2): nó lưu **chỉ số**, không lưu dãy router.

### 2.3 Tải cộng dồn trên IP link

Khi nhiều demand cùng đi qua một IP link, băng thông của chúng **cộng dồn**:

```
demand A  (30 Gbps)  ──┐
demand B  (45 Gbps)  ──┼──►  arc[3]   tải = 30 + 45 + 12 = 87 Gbps
demand C  (12 Gbps)  ──┘
```

Đại lượng này gọi là **tải** (*load*) của arc. Nó là **đại lượng dùng chung**: lightpath phục vụ dung lượng của **arc**, không thuộc riêng demand nào.

Đây là tải thật ở mốc `t₀`, nếu mọi demand đều dùng đường ứng viên số 0:

| Arc | Hai đầu | Tải (Gbps) |
|---|---|---|
| `arc[55]` | `ip_14` ↔ `ip_26` | **1 412,3** |
| `arc[48]` | `ip_13` ↔ `ip_18` | 1 060,2 |
| `arc[53]` | `ip_14` ↔ `ip_21` | 816,0 |
| `arc[32]` | `ip_7` ↔ `ip_26` | 661,1 |
| `arc[16]` | `ip_4` ↔ `ip_14` | 559,4 |

49 trong số 70 arc có tải; 21 arc còn lại không ai đi qua.

### 2.4 Từ tải ra số lightpath

Mỗi lightpath chở `B = 50` Gbps. Số lightpath tối thiểu cần cho một arc là:

```
      số lightpath cần  =  ⌈  tải  /  B  ⌉
```

Dấu `⌈ ⌉` là **làm tròn lên**. 87 Gbps cần `⌈87/50⌉ = ⌈1,74⌉ = 2` lightpath, vì một lightpath 50 Gbps không đủ.

Áp vào số thật:

| Arc | Tải | Phép tính | Cần | `y⁰` đang có |
|---|---|---|---|---|
| `arc[55]` | 1 412,3 | `⌈1412,3 / 50⌉` | **29** | 13 |
| `arc[48]` | 1 060,2 | `⌈1060,2 / 50⌉` | 22 | 6 |
| `arc[16]` | 559,4 | `⌈559,4 / 50⌉` | 12 | 4 |

Cộng trên toàn mạng: định tuyến ngây thơ này cần **265 lightpath**, trong khi cấu hình gốc `y⁰` chỉ có **175**. Mạng phải mở thêm — đây chính là việc của GA.

> ⚠️ **Cái bẫy của con số 50.** Bộ sinh dữ liệu định nghĩa một lightpath là **100 Gbps**, nhưng chỉ cho phép dùng tới **50 %** (tham số `maxIpLinkUtilization = 0.5`). Dung lượng **hiệu dụng** vì thế là:
>
> ```
> B = C × u_max = 100 × 0,5 = 50 Gbps
> ```
>
> Nếu nạp nhầm 100 vào code, mạng sẽ được cấp **đúng một nửa** số lightpath cần thiết — và **không một ràng buộc nào bị vi phạm**. Mạng chỉ đơn giản thiếu dung lượng một cách im lặng, rồi chặn khách. Có hẳn một test riêng chỉ để khẳng định con số này bằng 50.

### 2.5 Transceiver — tài nguyên bị quên

**Transceiver** (bộ thu-phát) là thiết bị biến tín hiệu điện thành ánh sáng và ngược lại. Mỗi lightpath cần **2 cái**: một ở router đầu này, một ở router đầu kia.

```
   ip_1 ●══════ lightpath ══════● ip_16
        ▲                       ▲
     transceiver            transceiver
     (tiêu 1 cái)           (tiêu 1 cái)
```

Mỗi router có **100 transceiver**. Đây là trần cứng.

Vì sao nó quan trọng: router `ip_14` là nút trung tâm, có **5 IP link** chạm vào. Với định tuyến đường-ngắn-nhất ngây thơ, nó cần **113 transceiver** — vượt trần. Một nghiệm "đẹp" theo tiêu chí số lightpath có thể **không tồn tại được trên phần cứng**.

Ràng buộc này **không có trong GA cũ**. Thêm nó vào là một trong những thay đổi lớn nhất (§11.3).

### 2.6 Vậy bài toán tối ưu là gì

Gom lại:

```
CHO TRƯỚC
  • topology: 19 PoP, 29 sợi × 100 bước sóng, 29 router, 70 IP link
  • một tập demand đang sống, mỗi demand có 10 đường ứng viên
  • cấu hình lightpath đang chạy z⁰
  • ngân sách thay đổi ρ

QUYẾT ĐỊNH
  ① mỗi demand đi đường ứng viên nào?          (chọn 1 trong 10)
  ② mỗi IP link có bao nhiêu lightpath?
  ③ mỗi lightpath đi đường quang nào, bước sóng nào?

CỰC TIỂU
  tổng số lightpath

THOẢ
  • tải mỗi arc ≤ số lightpath × 50 Gbps
  • không hai lightpath trùng (sợi, bước sóng)
  • mỗi router dùng ≤ 100 transceiver
  • số lightpath thêm + số tháo ≤ ρ
  • trong lúc chuyển đổi, cấu hình cũ và mới cùng tồn tại được (MBB)
```

Ba quyết định này **ràng buộc lẫn nhau**: đổi đường của một demand làm đổi tải của nhiều arc, làm đổi số lightpath cần, làm đổi nhu cầu bước sóng và transceiver. Đó là lý do dùng GA thay vì giải tuần tự từng tầng.

---

## 3. Vì sao "động" khác "tĩnh"

### 3.1 GA cũ giải cái gì

Một bài toán **tĩnh, một lần**: cho trước một tập demand **cố định** và một cấu hình `z⁰`, tìm cấu hình mới cực tiểu số lightpath.

```
   (topology, demands, z⁰, ρ)  ──►  GA  ──►  z*
```

Chạy một lần, xong. `z⁰` là **dữ liệu đầu vào**, đọc từ file JSON.

### 3.2 Bài toán động: dòng thời gian

Trong thực tế, request **đến và rời liên tục**. Nhưng không thể tái cấu hình mạng mỗi khi có một request mới — mỗi lần tái cấu hình là một thao tác trên thiết bị thật, có rủi ro và mất thời gian.

Nên ta chỉ tái cấu hình tại **12 mốc cố định**, cách nhau **2 giờ**, phủ một ngày 24 giờ:

```
   mốc:   t₀       t₁       t₂       t₃            t₁₁
          │        │        │        │       ...    │
   ───────┼────────┼────────┼────────┼──────────────┼────► thời gian
          │◄─ 2h ─►│◄─ 2h ─►│                       │
          │        │        │                       │
   chạy: GA       GA       GA       GA             GA
          │        ▲        ▲        ▲              ▲
          └─ z⁽⁰⁾ ─┘        │        │              │
                   └─ z⁽¹⁾ ─┘        │              │
                            └─ z⁽²⁾ ─┘              │
                                     └──── ... ─────┘
```

Mũi tên cong là điểm mấu chốt: **nghiệm của mốc này trở thành trạng thái ban đầu của mốc sau**.

Số thật: `tₙ = 126 + 8n` (đơn vị 15 phút). 126 đơn vị đầu là **warm-up** (31,5 giờ) để mạng đạt trạng thái ổn định rồi mới bắt đầu đo.

| Mốc | t | Giờ quan sát |
|---|---|---|
| `t₀` | 126 | 0 → 2 |
| `t₁` | 134 | 2 → 4 |
| `t₂` | 142 | 4 → 6 |
| … | | |
| `t₁₁` | 214 | 22 → 24 |

### 3.3 "Cấu hình đóng băng" nghĩa là gì

Giữa hai mốc, **số lightpath trên mỗi IP link không đổi** — dù sợi quang còn bước sóng trống, dù router còn transceiver rảnh.

Điều này **không** có nghĩa là mạng đã đầy. Phải phân biệt rất rõ:

| Đại lượng | Giữa hai mốc |
|---|---|
| số lightpath mỗi arc | **đóng băng** |
| dung lượng = số lightpath × 50 Gbps | **đóng băng** (hệ quả) |
| **tải đang chạy trên arc** | **thay đổi liên tục** |

Nên một demand mới đến vẫn có **hai bậc tự do**:

1. **Dung lượng dư trên lightpath đã bật.** Arc có 4 lightpath = 200 Gbps, đang tải 130 → còn 70 Gbps trống. Demand 40 Gbps vào được ngay.
2. **Chọn đường ứng viên khác.** Đường ngắn nhất tắc không có nghĩa bị chặn — thử tiếp 9 đường còn lại.

Chỉ khi **tất cả** đường ứng viên đều đầy thì mới bị chặn.

```
Request mới 40 Gbps đến, cấu hình đang đóng băng:

  thử đường[0]:  arc 13 còn  5 Gbps  ✗ không đủ
  thử đường[1]:  arc 14 còn 80 Gbps
                 arc 69 còn 62 Gbps
                 arc 55 còn 41 Gbps  ✓ MỌI chặng đều đủ  →  NHẬN
```

### 3.4 Blocking — thước đo mới

Nếu mọi đường đều đầy, request bị **từ chối**. Lưu lượng đó gọi là **blocking**.

Blocking là cái giá của một cấu hình đã cũ. Và nó là thứ **phân biệt hai cấu hình mà hàm mục tiêu tĩnh coi là ngang nhau**:

```
Cấu hình P: 270 lightpath, đặt đúng chỗ lưu lượng sắp tới   →  chặn  5 %
Cấu hình Q: 270 lightpath, đặt sai chỗ                      →  chặn 25 %

Hàm mục tiêu tĩnh (min số lightpath): P và Q BẰNG NHAU.
Thực tế vận hành: P tốt hơn Q rất nhiều.
```

Đây là lý do bài toán động cần một thước đo mới, và là lý do xuất hiện **biên an toàn `s`** (§7.3).

Blocking được đo bằng **Gbps · giờ**, không phải bằng số request — lý do ở §9.4.

### 3.5 Bảng đối chiếu tổng

| Khía cạnh | GA cũ (tĩnh) | GA mới (động) |
|---|---|---|
| Đầu vào | 1 file JSON | 12 file CSV → 12 bài toán |
| Demand | 100–200, bất biến | **374–412 đang sống tại `tₙ`**, ~30 % thay mới mỗi mốc |
| `z⁰` | cho sẵn trong file | **nghiệm mốc trước**, nối chuỗi |
| `ρ` | hằng số 50 | `⌈r·|L|⌉`, quét `r` |
| Mô hình link | 32 arc **có hướng** | 70 arc **vô hướng** `(min,max)` |
| Dung lượng | `C = 100` Gbps | `B = 100 × 0,5 = 50` Gbps hiệu dụng |
| Ràng buộc | flow, capacity, mapping, spectrum, MBB, ρ | **+ transceiver**, **+ MBB-transceiver**, **+ reroute** |
| Link nội bộ PoP | không có khái niệm | `LOCAL_SLOT = −1`, 11/70 link |
| Hàm mục tiêu | `min #LP` | `min(α·#LP + γ·(q⁺+q⁻) + δ·reroute)` |
| Khởi tạo quần thể | luôn từ `z⁰` | **+ warm start** từ nghiệm mốc trước |
| Repair | `⌈tải/C⌉` | `⌈tải/(B·(1−s))⌉` — có **biên an toàn** |
| Thước đo | #LP, `q⁺+q⁻`, runtime | **+ blocking (Gbps·giờ)**, LP-giờ, số mốc `held` |
| Đầu ra | 1 nghiệm | 12 cấu hình + 4 CSV + 8 hình |

---

## 4. Dữ liệu đầu vào, đọc bằng số thật

Phần này đi qua **từng nguồn dữ liệu** và cho thấy nó trông như thế nào bằng giá trị thật.

### 4.1 Topology — cố định cho cả 12 mốc

Topology được đọc **một lần** và dùng chung cho cả 12 mốc. Nó gồm bốn phần.

**① 19 PoP và 29 sợi quang.** Mỗi sợi có độ dài km và **100 bước sóng**.

**② 29 router, mỗi router đặt tại một PoP.**

```
ip_0  → opt_0        ip_1  → opt_1        ip_2  → opt_2
ip_4  → opt_4        ip_7  → opt_7        ip_8  → opt_8
ip_14 → opt_14       ip_16 → opt_16
ip_23 → opt_1    ◄── cùng PoP với ip_1
ip_25 → opt_1    ◄── cũng vậy
```

**③ 70 IP link.** Mỗi link được lưu dưới dạng cặp `(min, max)` (§1.4). Đây là 12 link đầu, nguyên văn từ dataset:

| Arc | Hai đầu | PoP ↔ PoP | `y⁰` |
|---|---|---|---|
| `arc[0]` | `ip_0` ↔ `ip_8` | 0 ↔ 8 | 2 |
| `arc[1]` | `ip_0` ↔ `ip_14` | 0 ↔ 14 | 3 |
| `arc[2]` | `ip_1` ↔ `ip_7` | 1 ↔ 7 | 1 |
| `arc[3]` | `ip_1` ↔ `ip_16` | 1 ↔ 16 | 1 |
| `arc[4]` | `ip_1` ↔ `ip_17` | 1 ↔ 17 | 1 |
| `arc[5]` | `ip_1` ↔ `ip_23` | **1 ↔ 1** ← nội bộ PoP | 1 |
| `arc[6]` | `ip_1` ↔ `ip_25` | **1 ↔ 1** ← nội bộ PoP | 5 |
| `arc[7]` | `ip_2` ↔ `ip_4` | 2 ↔ 4 | 3 |
| `arc[8]` | `ip_2` ↔ `ip_12` | 2 ↔ 12 | 1 |
| `arc[9]` | `ip_2` ↔ `ip_15` | 2 ↔ 15 | 1 |
| `arc[10]` | `ip_2` ↔ `ip_19` | 2 ↔ 12 | 2 |
| `arc[11]` | `ip_2` ↔ `ip_26` | 2 ↔ 9 | 1 |

Mười một arc nội bộ PoP là: `{5, 6, 22, 23, 38, 39, 45, 50, 64, 67, 69}`.

**④ Đường quang ứng viên của mỗi IP link.** Mỗi arc có tối đa 3 đường quang để chọn (tham số `--optical-k`):

```
arc[3] = ip_1 ↔ ip_16     (PoP 1 ↔ PoP 16)

  đường quang[0] = opt_1 → opt_15 → opt_4 → opt_16             ← của bộ sinh, GHIM
  đường quang[1] = opt_1 → opt_15 → opt_6 → opt_16
  đường quang[2] = opt_1 → opt_15 → opt_4 → opt_13 → opt_16
```

```
arc[7] = ip_2 ↔ ip_4

  đường quang[0] = opt_2 → opt_12 → opt_6 → opt_16 → opt_4
  đường quang[1] = opt_2 → opt_12 → opt_6 → opt_15 → opt_4
  đường quang[2] = opt_2 → opt_12 → opt_6 → opt_16 → opt_13 → opt_4
```

**Đường số 0 luôn là đúng đường của bộ sinh dữ liệu**, được ghim cố định. Các đường 1, 2 là đường ngắn kế tiếp, tính bằng thuật toán k-shortest-path, **lọc bỏ** đường dài hơn 2 lần đường ngắn nhất.

> **Vì sao `--optical-k 1` quan trọng:** nó khoá mỗi IP link về đúng một đường quang, **tái lập chính xác** dữ liệu gốc. Dùng để đối chiếu kết quả.

### 4.2 Request — nguồn duy nhất mang chiều thời gian

Trong 12 nhóm file CSV, **chỉ một file mang thời gian**: `all_dynamic_requests.csv` với **2 036 request**. Mọi file khác là tĩnh.

Năm request đầu tiên, nguyên văn:

```
h_dyn_0   H   hg_3   ip_24 → ip_1    13,307 Gbps   sống [  0,094 ,  22,064 )
h_dyn_1   H   hg_8   ip_21 → ip_16    8,955 Gbps   sống [  0,198 ,  15,588 )
h_dyn_2   H   hg_1   ip_21 → ip_16   17,034 Gbps   sống [  0,245 ,  64,214 )
bg_dyn_0  BG   —     ip_0  → ip_5    15,084 Gbps   sống [  0,271 ,  47,867 )
h_dyn_3   H   hg_4   ip_9  → ip_1    15,665 Gbps   sống [  0,373 ,  76,354 )
```

Hai phép toán dùng suốt chương trình:

**`active_at(t)` — ai đang sống tại thời điểm `t`?**

```
    arrival ≤ t < end          (đóng trái, mở phải)
```

Dấu `<` bên phải bảo đảm một request **không bao giờ bị đếm hai lần** ở hai cửa sổ liên tiếp. Request đến đúng tại `tₙ₊₁` thuộc cửa sổ sau.

**`events_in(t₀, t₁)` — những gì xảy ra trong khoảng?**

Trả về danh sách sự kiện đã sắp xếp, với một quy tắc quan trọng: **rời TRƯỚC đến** khi trùng thời điểm.

```
tại t = 150,0 có 2 sự kiện:
   • request X RỜI   (giải phóng 20 Gbps)
   • request Y ĐẾN   (cần 18 Gbps)

   thứ tự ĐÚNG : X rời → giải phóng chỗ → Y đến → NHẬN  ✓
   thứ tự SAI  : Y đến → chưa có chỗ → CHẶN OAN  ✗
```

Số request đang sống tại các mốc:

| Mốc | Request sống | Tổng băng thông |
|---|---|---|
| `t₀` | 374 | 5 353 Gbps |
| `t₁` | 371 | 5 403 Gbps |
| `t₅` | 398 | 5 694 Gbps |

**Tỉ lệ thay mới (churn)** giữa hai mốc liên tiếp:

| Chuyển mốc | Sống sót | Mới đến | Đã rời | Churn |
|---|---|---|---|---|
| `t₀` → `t₁` | 303 | 68 | 71 | 31,4 % |
| `t₁` → `t₂` | 303 | 68 | 68 | 31,0 % |
| `t₄` → `t₅` | 332 | 66 | 58 | 27,2 % |
| `t₈` → `t₉` | 349 | 57 | 61 | 25,3 % |

Khoảng **80 % demand sống sót** qua mỗi mốc. Đây là cơ sở để tái dùng nghiệm mốc trước (**warm start**, §8.4) — và cũng là lý do `churn` được dùng để điều chỉnh độ đa dạng của GA (§7.8).

### 4.3 Tầng peering — vì sao nguồn của một request có thể đổi

Đây là một bước xử lý dễ gây bất ngờ khi đọc code.

Một request của **hypergiant** (CDN lớn như Netflix, Google) **không có nguồn IP cố định**. CDN đó cắm vào mạng ISP ở **nhiều điểm** khác nhau, và chọn điểm nào là một **quyết định** phải giải.

```
   hg_2 có các điểm peering:

      cdn_7  ──► cắm vào ip_9
      cdn_10 ──► cắm vào ip_3     ← chọn cái này
      cdn_15 ──► cắm vào ip_21

   request h_dyn_9 ghi "src = ip_12"
        │
        │  tầng peering chạy
        ▼
   demand thật là:  ip_3 → ip_4,  12,203 Gbps
```

Quan sát ví dụ thật: request `h_dyn_9` ghi nguồn là `ip_12`, nhưng demand đưa vào GA có nguồn `ip_3`, qua điểm peering `cdn_10`. **Nguồn đã đổi.**

Điều kiện nhận một request tại một điểm peering (nguyên văn của bộ sinh, **cả hai vế đều cần**):

```
   ① băng thông:   b  ≤  dung lượng còn lại của điểm peering
   ② transceiver:  ⌈b / 50⌉  ≤  (số transceiver của điểm peering) / 2
```

> Chia đôi vì **mỗi lightpath tiêu một transceiver ở mỗi đầu**.

Tầng này giải bằng **thuật toán tham lam**, không bằng GA, vì hai lý do:

1. Nó phải chạy lại ở **mọi sự kiện đến/rời** — hàng trăm lần mỗi 2 giờ. GA không chạy nổi ở tần suất đó.
2. Giữ nó không đổi làm cho so sánh 4 phương pháp trở thành so sánh **hai tầng dưới**, không bị nhiễu.

Thứ tự tham lam: demand **băng thông lớn trước**; với mỗi demand, thử điểm peering **gần đích nhất trước**.

**Số đo thực tế:** điểm peering bận nhất dùng 77,6 % dung lượng; **0** cặp (nguồn, đích) thiếu đường ứng viên. Tầng này **không phải nút thắt**.

> Bản fork của ta thêm hai thứ mà bản gốc thiếu: **trả về phép gán** (bản gốc chỉ trả lời "có khả thi không"), và **có `release()`** — bắt buộc, vì bộ mô phỏng phải giải phóng peering khi request rời. Không có nó, peering rò rỉ dần theo thời gian.

### 4.4 Cấu hình gốc `y⁰`

`y⁰` là cấu hình lightpath **đang chạy** trước khi bất kỳ tối ưu nào diễn ra. Nó là điểm xuất phát của mốc đầu tiên, và là **đối chứng** để đo mức cải thiện.

Bộ sinh cho biết **lightpath nào tồn tại và đi đường quang nào**, nhưng **không cho biết chúng chiếm bước sóng nào** — 0 trong 154 bản ghi có số bước sóng.

Mà decoder **bắt buộc phải biết**, vì make-before-break yêu cầu giữ nguyên tài nguyên của cấu hình cũ. Nên ta phải **tự gán bước sóng** cho `y⁰`, bằng cách đơn giản nhất: *first-fit* — lấy bước sóng nhỏ nhất còn trống trên mọi sợi của đường.

Kết quả, 6 lightpath đầu tiên:

```
LightpathGene(ip_arc= 0, optical_path=0, slot=0)    ip_0 ↔ ip_8
LightpathGene(ip_arc= 0, optical_path=0, slot=1)    ip_0 ↔ ip_8
LightpathGene(ip_arc= 1, optical_path=0, slot=0)    ip_0 ↔ ip_14
LightpathGene(ip_arc= 1, optical_path=0, slot=1)    ip_0 ↔ ip_14
LightpathGene(ip_arc= 1, optical_path=0, slot=2)    ip_0 ↔ ip_14
LightpathGene(ip_arc= 2, optical_path=0, slot=0)    ip_1 ↔ ip_7
```

| | |
|---|---|
| Tổng số lightpath của `y⁰` | **175** |
| Trong đó nội bộ PoP (`slot = −1`) | **21** |
| Bước sóng dùng nhiều nhất trên một sợi | 29 / 100 |
| Trung bình | 12,6 / 100 |

First-fit **luôn thành công** ở đây vì mạng còn rất rộng chỗ.

### 4.5 Ba loại hạt giống ngẫu nhiên

Dễ nhầm lẫn, nên tách rõ:

| Loại hạt | Ảnh hưởng tới | Trong nghiên cứu này |
|---|---|---|
| Hạt sinh topology | mạng vật lý, cố định | cố định, không quét |
| Hạt sinh request | ai đến lúc nào, bao nhiêu Gbps | cố định — **cùng một dataset cho cả 4 phương pháp** |
| **Hạt của GA** | quần thể ban đầu, chọn lọc, lai ghép, đột biến | **quét 3 giá trị: 42, 43, 44** |

Vì GA là thuật toán ngẫu nhiên, một lần chạy **không đủ** để kết luận. Mọi bảng kết quả trong §12 đều là trung bình của 3 hạt — và chính điều này đã bác bỏ một kết luận sai (§12.4).

Mỗi **mốc** còn được cấp một hạt riêng:

```
   hạt_của_mốc_n  =  hạt_gốc  +  1000 × n
```

> Nếu mọi mốc dùng chung một hạt, mà quần thể ban đầu lại gần giống nhau giữa các mốc (do warm start), thì **12 quỹ đạo tìm kiếm sẽ tương quan** — và ta không còn biết kết quả đến từ thuật toán hay từ một dãy ngẫu nhiên may mắn.

### 4.6 Dữ liệu nào đi vào đâu

| File CSV | → | Dùng làm |
|---|---|---|
| `optical_nodes.csv` | → | 19 PoP |
| `optical_physical_links.csv` | → | 29 sợi, độ dài km |
| `ip_nodes.csv` | → | 29 router, **số transceiver** |
| `initial_ip_links.csv` | → | 70 arc (chính tắc hoá) |
| `ip_optical_collocation.csv` | → | router ↔ PoP, **suy ra 11 arc nội bộ** |
| `candidate_optical_paths.csv` | → | đường quang ứng viên |
| `candidate_ip_paths.csv` | → | 10 đường IP ứng viên mỗi cặp |
| `cdn_ip_peering.csv` | → | điểm peering của từng hypergiant |
| `all_dynamic_requests.csv` | → | 2 036 request |
| `all_initial_ip_lightpath_loads.csv` | → | `y⁰` = 175 lightpath |
| **nghiệm mốc n−1** | → | `z⁰` của mốc n ◄── **mấu chốt** |

> ⚠️ **Một lỗi đã sửa ở khâu tìm file.** Bản đầu, khi tham số `--dataset-root` trỏ sai chỗ, chương trình **im lặng** rơi về dataset mặc định — chạy nhầm dữ liệu mà không ai biết. Giờ chỉ nguồn mặc định tích hợp sẵn mới được phép là fallback; mọi nguồn do người dùng chỉ định mà thiếu file đều báo lỗi, **liệt kê đủ mọi file thiếu và cả bốn nơi đã tìm**.

---

## 5. Kiến trúc: hai vòng lặp lồng nhau

### 5.1 Bức tranh tổng

Đây là hình cần nhớ trước mọi chi tiết. Toàn bộ chương trình là **hai vòng lặp lồng nhau**.

```
┌─ VÒNG NGOÀI — cuốn chiếu qua 12 mốc ─────────────────────────────────┐
│                                                                      │
│  Với mỗi mốc n = 0, 1, …, 11:                                        │
│                                                                      │
│    ① Ai đang sống tại tₙ?              → ~390 request                │
│    ② Hypergiant cắm vào đâu?           → nguồn IP thật của mỗi req   │
│    ③ Lắp bài toán của mốc này          → demand + z⁰ + ρ             │
│                                                                      │
│    ④ ┌─ VÒNG TRONG — GA, tối đa 2000 thế hệ ──────────────────────┐  │
│      │                                                            │  │
│      │   repair → decode → validate → xếp hạng → sinh thế hệ mới  │  │
│      │   20 cá thể, ngân sách 8 000 lần đánh giá                  │  │
│      │                                                            │  │
│      └────────────────────────────────────────────────────────────┘  │
│                                                                      │
│    ⑤ Lấy cấu hình vừa chọn làm z⁰ cho mốc n+1   ◄── MẤU CHỐT         │
│    ⑥ Đóng băng cấu hình, chạy 2 giờ, đếm ai bị chặn                  │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

- **Vòng ngoài** quyết định *khi nào* tái cấu hình và *được đổi bao nhiêu*. Nó chạy 12 lần.
- **Vòng trong** là GA, giải *một* bài toán tối ưu. Nó chạy tới 2 000 thế hệ, 12 lần.
- **Bước ⑥** không tối ưu gì cả — nó chỉ **đo** xem cấu hình vừa chọn sống sót thế nào trong 2 giờ tiếp theo.

### 5.2 Ba nguyên tắc chi phối mọi thứ

**① Nhiễm sắc thể lưu *lựa chọn*, không lưu cấu hình vật lý.**
Mạng thật chỉ tồn tại sau khi **giải mã**. Đây là lý do bước ⑤ phải lấy từ kết quả giải mã, không lấy từ nhiễm sắc thể (§8.2) — và đó là lỗi dễ mắc nhất của cả dự án.

**② Bộ kiểm tra không bao giờ sửa.**
Nó tính lại mọi thứ từ đầu và báo cáo. Nhờ vậy một thứ hạng luôn **mô tả đúng** cái nhiễm sắc thể sinh ra nó.

**③ Nghiệm tốt nhất được giữ *ngoài* quần thể.**
Một nghiệm khả thi đã tìm được thì **không bao giờ mất**, kể cả khi quần thể trôi dạt đi hướng khác.

### 5.3 Bản đồ file

```
ga-eon-optimization/
├── dynamic/                 ◄── TẦNG ĐỘNG (toàn bộ là code mới)
│   ├── paths.py             tìm và xác thực vị trí dataset
│   ├── ids.py               'ip_13' → 13, có digest để đối chiếu
│   ├── timeline.py          số học warm-up / cửa sổ / mốc
│   ├── topology.py          CSV → topology tĩnh + đường quang ứng viên
│   ├── requests.py          active_at(t), events_in(t0,t1)
│   ├── peering.py           tầng user–CDN, có release
│   ├── instance.py          lắp bài toán mỗi mốc + vật chất hoá y⁰
│   ├── simulator.py         mô phỏng chấp nhận trên cấu hình đóng băng
│   ├── baselines.py         hai phương pháp đối chứng
│   ├── metrics.py           kiểm bảo toàn, ghi CSV nguyên tử
│   ├── study.py             điều phối: 4 phương pháp × lưới tham số
│   └── plots.py             9 hàm vẽ hình
│
├── strict_rolling.py        ◄── MỚI: vòng ngoài (nối chuỗi, ρ, fallback)
├── strict_warm_start.py     ◄── MỚI: chiếu nghiệm giữa hai mốc
├── strict_eon.py            ◄── SỬA: trường mới, counter mới, xếp hạng
├── strict_decoder.py        ◄── SỬA: nội bộ PoP, transceiver, vô hướng
├── strict_ga.py             ◄── SỬA: biên an toàn, warm start, churn
│
├── run_dynamic_study.py     CLI chạy nghiên cứu
└── plot_dynamic_study.py    CLI vẽ hình
```

---

## 6. Nhiễm sắc thể — GA mô tả một nghiệm thế nào

### 6.1 Genotype và phenotype

Trong sinh học, **genotype** là bộ gene, **phenotype** là cơ thể thật mà bộ gene đó tạo ra. Thuật toán di truyền mượn nguyên cặp khái niệm này.

```
    GENOTYPE                                    PHENOTYPE
    (cái GA thao tác)                           (cấu hình mạng thật)

    [3, 0, 7, 1, 2, ...]        ──decode──►     lightpath (arc 3, đường 0, bước sóng 7)
    danh sách các CHỈ SỐ                        lightpath (arc 3, đường 0, bước sóng 12)
                                                lightpath (arc 55, đường 1, bước sóng 4)
                                                ...
```

**GA lai ghép và đột biến genotype. Ràng buộc được kiểm trên phenotype.** Cây cầu giữa hai thứ là bước **decode** (§7.4).

Điều này có ba hệ quả thực tế rất quan trọng:

1. **Nhìn genotype không biết mạng trông như thế nào.** Phải decode mới biết.
2. **Phải decode mới biết nghiệm có khả thi không.** Decode có thể **thất bại** nếu không còn bước sóng.
3. **Hai genotype khác nhau có thể cho cùng một phenotype.**

### 6.2 Nửa thứ nhất: định tuyến IP

```
routing_genes = [3, 0, 7, 1, 2, 9, 0, 4, ...]
                 ▲
                 └── demand số 0 đi đường ứng viên số 3
```

- Độ dài **cố định** = số demand (~390).
- Mỗi phần tử là một số nguyên `0 ≤ gene < 10`.
- Nó **không lưu dãy router**. Muốn biết đường thật thì tra ngược:

```
   đường của demand d  =  danh_sách_đường_ứng_viên[d][ routing_genes[d] ]
```

Ví dụ với `h_dyn_9`: `routing_genes[d] = 1` nghĩa là demand đó đi

```
   ip_3 → ip_28 → ip_26 → ip_14 → ip_4
```

Nếu một gene nằm ngoài khoảng `0..9`, đó là **vi phạm flow**, không phải lỗi decode.

### 6.3 Nửa thứ hai: cấu hình quang

```
lightpaths = [ (arc= 0, đường quang=0, bước sóng=  0),
               (arc= 0, đường quang=0, bước sóng=  1),
               (arc= 1, đường quang=0, bước sóng=  0),
               (arc= 3, đường quang=1, bước sóng=None),   ← chưa gán
               (arc= 5, đường quang=0, bước sóng= -1),    ← nội bộ PoP
               ... ]
```

- Độ dài **thay đổi** — đây chính là biến "mở bao nhiêu lightpath".
- Mỗi phần tử là bộ ba `(ip_arc, optical_path, slot_hint)`.

| Trường | Khoảng | Nghĩa |
|---|---|---|
| `ip_arc` | `0..69` | lightpath này phục vụ IP link nào |
| `optical_path` | `0..2` | đi đường quang nào trong các đường ứng viên |
| `slot_hint` | `0..99` hoặc `None` hoặc `-1` | bước sóng |

Độ dài thay đổi là lý do **không thể dùng biểu diễn vector cố định** như GA sách giáo khoa: đột biến `add` / `remove` làm danh sách dài ra ngắn lại.

### 6.4 Ba giá trị của `slot_hint`

| Giá trị | Nghĩa |
|---|---|
| `0..99` | **bước sóng cụ thể** — gene này muốn đúng làn đó |
| `None` | **chưa có ưu tiên** — để decoder tự chọn |
| `-1` (`LOCAL_SLOT`) | **lightpath nội bộ PoP** — không đi qua sợi nào, nên không có bước sóng |

Giá trị `None` nghe có vẻ vô hại nhưng là **trung tâm của lỗi nghiêm trọng nhất dự án** (§8.2). Lý do: một gene mang `None` **vẫn trở thành lightpath thật** sau khi decode — nó có mặt trong cấu hình vật lý với một bước sóng cụ thể. Nhưng trong nhiễm sắc thể nó vẫn là `None`.

```
   TRƯỚC decode              SAU decode
   (genotype)                (phenotype)

   (arc 3, đường 1, None)  ──►  lightpath (arc 3, đường 1, bước sóng 12)
                                                              ▲
                                                 decoder đã chọn hộ
```

Nên **nhiễm sắc thể và cấu hình vật lý không khớp nhau** ở chỗ này. Lấy nhầm cái nào là lỗi.

### 6.5 Vì sao biểu diễn gọn như vậy

Nhiễm sắc thể chỉ lưu **chỉ số**, không lưu dãy router hay dãy sợi quang. Mọi thứ đều tra lại được từ dữ liệu tĩnh.

**Được:** nhiễm sắc thể rất gọn, lai ghép và đột biến rẻ, so sánh hai nghiệm chỉ là so hai danh sách số.

**Mất:** mọi thứ phải **decode** mới thành cấu hình vật lý — toàn bộ chi phí tính toán dồn vào bước đánh giá. Đó là lý do có bộ nhớ đệm theo chữ ký nhiễm sắc thể.

---

## 7. Vòng trong — một thế hệ GA làm gì

### 7.1 Vòng đời một thế hệ

GA giữ một **quần thể 20 nhiễm sắc thể** và lặp đi lặp lại năm bước.

```
   ┌──────────────────────────────────────────────────────────────┐
   │                                                              │
   │   QUẦN THỂ (20 nhiễm sắc thể)                                │
   │                                                              │
   └────────────────────────┬─────────────────────────────────────┘
                            │
             ┌──────────────▼──────────────┐
             │  ① REPAIR                   │  sửa cho hợp lệ cấu trúc:
             │     "đủ lightpath chưa?"    │  mỗi arc có đúng số lightpath
             └──────────────┬──────────────┘  mà tải của nó đòi hỏi
                            │
             ┌──────────────▼──────────────┐
             │  ② DECODE                   │  gán bước sóng thật
             │     genotype → phenotype    │  theo luật make-before-break
             └──────────────┬──────────────┘
                            │
             ┌──────────────▼──────────────┐
             │  ③ VALIDATE                 │  kiểm 11 nhóm ràng buộc
             │     KHÔNG BAO GIỜ SỬA       │  chỉ đếm vi phạm
             └──────────────┬──────────────┘
                            │
             ┌──────────────▼──────────────┐
             │  ④ XẾP HẠNG                 │  khả thi trước, rồi mới
             │     bộ 4 số                 │  tới số lightpath
             └──────────────┬──────────────┘
                            │
             ┌──────────────▼──────────────┐
             │  ⑤ SINH THẾ HỆ MỚI          │  elite + nhập cư +
             │     chọn lọc, lai, đột biến │  chọn lọc/lai ghép/đột biến
             └──────────────┬──────────────┘
                            │
                            └──────────► quay lại ①
```

Dừng khi một trong ba điều xảy ra: hết **2 000 thế hệ**, hết **8 000 lần đánh giá**, hoặc **chạm cận dưới** đã chứng minh được.

> **Một chi tiết quyết định chất lượng kết quả:** trước khi khởi tạo quần thể, GA **đánh giá chính `z⁰`** (cấu hình đang chạy) và coi nó là nghiệm đương nhiệm đầu tiên. Vì nghiệm đương nhiệm chỉ bị thay khi thứ hạng **cải thiện thực sự**, cấu hình trả về cuối mốc **không bao giờ tệ hơn `z⁰`**.
>
> Nói cách khác: **trả về chính `z⁰` là *cận dưới* của phương pháp, không phải kết quả của nó.** Khoảng cách thực tế so với cận đó chính là phần cải thiện đo được — `y⁰` chặn 54,84 %, GA chặn 5,17 %.

### 7.2 Repair — làm cho nhiễm sắc thể hợp lệ về cấu trúc

Sau lai ghép và đột biến, một nhiễm sắc thể thường **mâu thuẫn với chính nó**: định tuyến đòi 20 lightpath trên một arc mà danh sách chỉ có 12. Repair sửa chuyện đó.

Ba bước:

**Bước 1 — từ định tuyến ra tải.** Duyệt mọi demand, cộng băng thông vào từng arc trên đường của nó.

```
   demand 0 (30 Gbps) đi arc 13 → 55 → 16
   demand 1 (45 Gbps) đi arc        55 → 16
   demand 2 (12 Gbps) đi arc 13

   ⇒  tải[13] = 30 + 12 = 42
      tải[55] = 30 + 45 = 75
      tải[16] = 30 + 45 = 75
```

**Bước 2 — từ tải ra số lightpath bắt buộc.**

```
   cần[a]  =  ⌈  tải[a]  /  ( B × (1 − s) )  ⌉
```

với `B = 50` Gbps và `s` là **biên an toàn** (§7.3 — đọc kỹ, đây là tham số nghiên cứu hạng nhất).

Khi `s = 0` thì công thức rút về `⌈tải/50⌉` — đúng **từng ký tự** biểu thức của bản GA cũ.

**Bước 3 — chuẩn hoá danh sách lightpath.** Với mỗi arc, giữ đúng `cần[a]` lightpath, chọn theo **thứ tự ưu tiên** sau:

```
   ① gene TRÙNG HỆT một lightpath của z⁰ và đã có sẵn trong nhiễm sắc thể
   ② gene hiện có khác trong nhiễm sắc thể
   ③ TÁI CHÈN lightpath của z⁰ đã bị gỡ    ◄── trước khi tạo mới
   ④ tạo gene mới (75 % dùng lại đường quang của z⁰), bước sóng = None
   ⑤ cắt phần thừa
```

**Thứ tự này chính là cơ chế thân thiện với make-before-break.** Càng tái dùng được nhiều lightpath của `z⁰` thì càng ít phải thêm (`q⁺`) và tháo (`q⁻`), ngân sách `ρ` càng ít bị tiêu.

> **"Tái chèn lightpath của `z⁰` đã bị gỡ" nghĩa là gì:** một lightpath **tồn tại trong `z⁰`** nhưng nhiễm sắc thể hiện tại **không còn cần** nó. Gỡ nó đi tốn 1 đơn vị ngân sách. Chèn lại nó vừa **huỷ phép gỡ đó**, vừa **tránh một phép thêm mới** — tiết kiệm 2 đơn vị.

Còn một bước ⑥: nếu tổng thay đổi vẫn vượt `ρ`, repair **chèn lại** lightpath của `z⁰` cho tới khi lọt ngân sách. Bước này có thể làm một arc giữ **nhiều hơn** mức cần — được phép, vì ràng buộc dung lượng là **bất đẳng thức** (`≥` là đủ, không cần `=`).

> **Repair là heuristic, không phải chứng chỉ.** Ước lượng khoảng cách của nó **không chứng minh** ràng buộc `ρ`; `q⁺` và `q⁻` thật được tính lại sau khi decode.

### 7.3 Biên an toàn `s` — vì sao cực tiểu chính xác là sai

Đây là một trong những phát hiện quan trọng nhất của nghiên cứu, nên nó đáng được giải thích kỹ.

**Vấn đề.** Repair cấp **đúng** số lightpath mà tải *hiện tại* cần, không chừa chỗ nào:

```
   arc[55] tải 1412,3 Gbps  →  cần ⌈1412,3/50⌉ = 29 lightpath
                               dung lượng = 29 × 50 = 1450 Gbps
                               chỗ trống   = 1450 − 1412,3 = 37,7 Gbps
```

37,7 Gbps nghe có vẻ ổn. Nhưng cấu hình này bị **đóng băng 2 giờ**, trong đó có khoảng 68 request mới đến. Chỗ trống hết rất nhanh, và **mọi request sau đó bị chặn**.

**Giải pháp.** Ép mỗi lightpath chỉ được "tính" là `B × (1 − s)` Gbps, thay vì `B`:

```
   s = 0,20   ⇒  mỗi lightpath tính là 50 × 0,8 = 40 Gbps
              ⇒  arc[55] cần ⌈1412,3 / 40⌉ = 36 lightpath
              ⇒  dung lượng THẬT = 36 × 50 = 1800 Gbps
              ⇒  chỗ trống = 387,7 Gbps  ◄── cho request chưa tồn tại
```

> ⚠️ **Công thức đúng — chỗ này tôi từng ghi sai trong slide và bản thảo paper:**
>
> ```
>   cần[a] = ⌈ tải[a] / (B · (1 − s)) ⌉     ← ĐÚNG, theo code
>   cần[a] = ⌈ tải[a] · (1 + s) / B ⌉       ← SAI, tôi từng viết nhầm
> ```
>
> Hai cái **khác nhau**: với `s = 0,20`, `1/(1−0,2) = 1,25` còn `1+0,2 = 1,20`.
>
> Cách hiểu đúng: **biên an toàn làm GIẢM dung lượng dùng được của một lightpath**, chứ không phóng to tải lên. Test xác nhận: `80 / (80 × 0,8) = 1,25 → 2 lightpath`.

> **Đây là phát biểu nghiên cứu, không phải tham số kỹ thuật:** cực tiểu chính xác số lightpath — đúng hàm mục tiêu của paper tĩnh — là hàm mục tiêu **SAI** trong bối cảnh động.

Kết quả quét `s` ở §12.4 cho thấy `s = 0,05` thêm 7,1 % lightpath mà **cắt 51 % lưu lượng bị chặn**.

### 7.4 Decode — gán bước sóng theo make-before-break

**Make-before-break (MBB)** nghĩa là: khi chuyển từ cấu hình cũ sang mới, phải **bật lightpath mới TRƯỚC rồi mới tắt lightpath cũ**, để dịch vụ không bị đứt.

Hệ quả: có một khoảnh khắc mà **cả cũ lẫn mới cùng tồn tại**. Trạng thái đó phải khả thi về mặt vật lý.

```
   thời gian ──────────────────────────────────────────►

   trước:    z⁰                      (175 lightpath)
                 ┌──────────────┐
   chuyển:       │  z⁰  +  q⁺   │    ◄── TRẠNG THÁI CHUYỂN TIẾP
                 │  cũ còn, mới │        phải khả thi!
                 │  đã bật      │
                 └──────────────┘
   sau:                z⁰ + q⁺ − q⁻    (cấu hình mới)
```

Decoder thực thi điều này bằng một quy tắc rất đơn giản:

```
   ① ĐẶT CHỖ TRƯỚC toàn bộ bước sóng mà z⁰ đang dùng
      — kể cả những cái sẽ bị gỡ sau này

   ② Gene nào TRÙNG HỆT một lightpath của z⁰ → giữ nguyên
      (không sinh q⁺, không tốn ngân sách)

   ③ Gene còn lại → cấp bước sóng mới, trong phần CÒN LẠI
```

**Tài nguyên của `z⁰` không bao giờ được giải phóng để lấy chỗ cho lightpath mới.** Nhờ vậy bảng chiếm dụng luôn biểu diễn đúng `z⁰ + q⁺`.

**Cấp một bước sóng mới cho một gene** diễn ra thế nào:

```
   gene = (arc 3, đường quang 1, bước sóng = None)

   ① đường quang 1 của arc 3 = opt_1 → opt_15 → opt_6 → opt_16   (3 sợi)

   ② tìm bước sóng TRỐNG ĐỒNG THỜI trên CẢ BA sợi:

        sợi opt_1—opt_15 :  ██ ██ ·· ·· ██ ·· ·· ··
        sợi opt_15—opt_6 :  ██ ·· ·· ██ ██ ·· ·· ··
        sợi opt_6—opt_16 :  ·· ·· ·· ·· ██ ·· ██ ··
                            ─────────────────────────
        trống trên cả 3   :  ✗  ✗  ✓  ✗  ✗  ✓  ✗  ✓
                                   2        5     7

   ③ chọn một trong {2, 5, 7} theo chính sách
```

Chính sách mặc định là **`least_fragmentation`**: chọn bước sóng có **nhiều hàng xóm đã bị chiếm nhất**, để dồn các lightpath lại gần nhau và để lại những khoảng trống liền mạch lớn.

Nếu **không có** bước sóng nào trống trên cả ba sợi, decode **thất bại** cho gene đó. Decoder **không tự đổi sang đường quang khác** — vì nếu đổi, nghiệm đã decode sẽ **không còn mô tả đúng** nhiễm sắc thể sinh ra nó, và thứ hạng sẽ không phản ánh genotype. Việc đổi đường để dành cho đột biến.

**Vai trò thật của `slot_hint`** (chỗ này tôi từng mô tả sai):

| Giai đoạn | Hint có ảnh hưởng không? |
|---|---|
| **Tái dùng chính xác** (bước ②) | **CÓ** — đây là **chìa khoá** nhận ra một gene là lightpath cũ của `z⁰`. Nơi hint thật sự quan trọng |
| **Cấp mới**, chính sách `first_fit` | **CÓ** — hint được thử đầu tiên |
| **Cấp mới**, chính sách `least_fragmentation` (**mặc định**) | **KHÔNG** — quy tắc chọn là một thứ tự toàn phần, vị trí của hint không ảnh hưởng gì |

Nói gọn: với cấu hình mặc định, hint là **chìa khoá tái dùng**, không phải gợi ý đặt chỗ.

### 7.5 Validate — 11 nhóm ràng buộc

Bộ kiểm tra **độc lập hoàn toàn**: nó tính lại mọi thứ từ cấu hình vật lý đã decode, **không tin dữ liệu của repair**, và **không bao giờ sửa**.

| # | Nhóm | Kiểm gì | Mới? |
|---|---|---|---|
| 1 | flow | đường nối đúng nguồn–đích, mọi chặng là IP link hợp lệ | |
| 2 | capacity | `tải[a] ≤ số lightpath[a] × 50` | |
| 3 | mapping | đường quang nối đúng hai đầu của IP link | |
| 4 | spectrum | không hai lightpath trùng `(sợi, bước sóng)` | |
| 5 | MBB-spectrum | `z⁰ ∪ q⁺` cũng không chồng lấn | |
| 6 | MBB-capacity | trạng thái chuyển tiếp vẫn chở được | |
| 7 | reconfiguration | `q⁺ + q⁻ ≤ ρ` | |
| 8 | decode | không gene nào decode thất bại | |
| 9 | **transceiver** | mỗi router dùng `≤ 100` | **MỚI, cứng** |
| 10 | **MBB-transceiver** | `z⁰ ∪ q⁺` cũng thoả trần transceiver | **MỚI, tuỳ chọn** |
| 11 | **reroute** | demand đổi đường so với mốc trước | **MỚI, mềm** |

Nhóm 1–10 là **cứng**: vi phạm ⇒ nghiệm **không khả thi**. Nhóm 11 là **mềm**: chỉ tính vào giá, không ảnh hưởng tính khả thi.

**Điểm vi phạm** gộp mọi vi phạm lại thành một con số để xếp hạng các nghiệm **không khả thi** với nhau:

```
   điểm = (tổng số vi phạm của 10 nhóm cứng)
        + (lượng dung lượng vượt)    / 80
        + (lượng transceiver vượt)   / 10
        + (lượng MBB-transceiver vượt) / 10
```

> **Vì sao cần các số hạng chia:** đếm **số** ràng buộc bị vi phạm **không tạo ra độ dốc**. Một router vượt trần **9 transceiver** sẽ xếp hạng **y hệt** một router vượt **1 transceiver** — nên chọn lọc không phân biệt được nghiệm gần sửa được với nghiệm vô vọng, và quần thể trôi dạt.
>
> **Về hằng số 80:** đây là hằng số cố định trong code, bằng đúng `C` của bộ thử nghiệm cũ. Lựa chọn **có nguyên tắc** là chia cho `B` — khi đó phần vượt được biểu diễn bằng *đơn vị lightpath tương đương*. Các hằng số này **chỉ đổi thứ tự tương đối giữa các nghiệm không khả thi**; chúng không bao giờ cho một nghiệm không khả thi vượt một nghiệm khả thi.
> *(Reviewer đã chỉ ra điểm này — xem `PHAN_HOI_REVIEWER.md` mục 10.)*

### 7.6 Xếp hạng — khả thi trước, mục tiêu sau

GA cần so sánh hai nghiệm. Ở đây thứ hạng là một **bộ 4 số**, so sánh theo thứ tự từ điển (so số đầu trước; bằng nhau mới so số thứ hai; …).

```
   NGHIỆM KHẢ THI:       ( 0 ,  giá mục tiêu ,  q⁺+q⁻ ,  chi phí trễ )
   NGHIỆM KHÔNG KHẢ THI: ( 1 ,  điểm vi phạm ,  giá mục tiêu ,  q⁺+q⁻ )
                           ▲
                           └── số 0 luôn nhỏ hơn số 1
```

**Phần tử đầu là `0` cho MỌI nghiệm khả thi và `1` cho MỌI nghiệm không khả thi.** Hệ quả: **không một lợi thế nào về mục tiêu đủ để một nghiệm vi phạm vượt lên trên một nghiệm hợp lệ.** Đây là điểm khác biệt với cách tiếp cận "tổng có trọng số" thường gặp, nơi một hình phạt đủ nhỏ có thể làm nghiệm vi phạm thắng.

**Giá mục tiêu** là:

```
   giá  =  α × (số lightpath)  +  γ × (q⁺ + q⁻)  +  δ × (số demand bị đổi đường)
```

Mặc định `α = 1, γ = 0, δ = 0` — tức **chỉ đếm số lightpath**.

> **Vì sao để `γ = δ = 0`:** với bộ trọng số đó, `giá` **chính là** `số lightpath` — giống **tới từng bit** biểu thức của bản GA cũ (`1,0 × n` chính xác với mọi số nguyên `n < 2⁵³`, và cộng `0,0` hai lần không đổi gì). Nhờ vậy engine mới **tái lập chính xác** mô hình của paper tĩnh, và mọi so sánh đều hợp lệ.
>
> Hai số hạng kia vẫn **được đo và ghi ra** mọi báo cáo; chỉ là chưa tính tiền.

**Nghiệm không khả thi được giữ lại, nhưng không bao giờ được đề bạt.** Chúng ở lại quần thể vì một cấu hình không khả thi thường chỉ cách một nghiệm tốt **đúng một lần đổi đường** — loại bỏ chúng sẽ làm đứt không gian tìm kiếm. Cái chúng **không** làm được là trở thành nghiệm đương nhiệm.

### 7.7 Toán tử di truyền

**Chọn lọc** dùng **đấu loại kích thước 3**: bốc ngẫu nhiên 3 cá thể, lấy cá thể thứ hạng tốt nhất làm cha/mẹ. Cách này giữ áp lực chọn lọc vừa phải — cá thể kém vẫn có cơ hội.

**Lai ghép** không cắt ngẫu nhiên giữa chừng, mà cắt theo **cấu trúc bài toán**:

```
   ① chọn một arc mục tiêu (ví dụ arc[55])
   ② tìm mọi demand đang đi qua arc đó (tối đa 8 demand)
   ③ HOÁN ĐỔI gene định tuyến của nhóm demand đó giữa hai cha mẹ
   ④ con thừa hưởng lightpath của cha chính, CỘNG lightpath
      của cha kia TRÊN ARC ĐÓ
```

Ý tưởng: các quyết định liên quan tới **cùng một arc** là một khối có nghĩa, nên trao đổi cả khối thì con có nhiều khả năng tốt hơn là cắt bừa.

Sau lai ghép, định tuyến và danh sách lightpath có thể không khớp ⇒ **repair là bắt buộc**.

**Đột biến** chạy hai tầng: tầng 1 quyết định *có đột biến không* (tỉ lệ thích ứng, mặc định 0,25); tầng 2 chọn *toán tử nào*:

| Toán tử | Tỉ lệ | Làm gì |
|---|---|---|
| `guided` | 50 % | đổi đường **có tính toán** — xem dưới |
| `grouped` | 25 % | đổi cả **nhóm demand** đang dùng chung một arc |
| `reroute` | 15 % | đổi đường **một** demand, ngẫu nhiên |
| `optical` | 5 % | đổi đường quang của một lightpath |
| `baseline_pull` | 5 % | kéo một gene về giống `z⁰` |

> Đây là tỉ lệ **trong hỗn hợp**, không phải xác suất đột biến mỗi con. Xác suất thực tế của `guided` là `0,25 × 0,50 = 12,5 %`.

**`guided` là lý do GA đạt được tính khả thi.** Thay vì đổi đường ngẫu nhiên, nó:

```
   ① xếp thứ tự các arc theo mức độ "đáng gỡ tải":
        — arc chạm router VƯỢT TRẦN TRANSCEIVER đứng trước
          (ở đó một lần đổi đường GỠ ĐƯỢC MỘT VI PHẠM,
           không chỉ tiết kiệm chi phí)
        — rồi tới arc gần chạm ngưỡng giảm được 1 lightpath

   ② với arc đứng đầu, thử đổi đường cho từng demand đi qua nó
      sang các đường KHÔNG đi qua arc đó

   ③ ước lượng nhanh xem tổng số lightpath có giảm không
      → giữ lại tối đa 12 đề xuất tốt nhất
```

Hàm ước lượng nhanh dùng **chung đúng một hàm** `cần[a] = ⌈tải/(B(1−s))⌉` với repair, nên hai bên **không bao giờ lệch nhau**. Nhưng nó bỏ qua bước sóng và phần dư `z⁰`, nên **chỉ dùng để xếp thứ tự đề xuất** — một khoản tiết kiệm ước lượng **không bao giờ là chứng chỉ khả thi**.

### 7.8 Thích ứng theo độ đa dạng và theo churn

Nếu quần thể trở nên quá giống nhau, lai ghép không còn sinh ra cái mới và GA mắc kẹt. Nên GA **đo độ đa dạng** và **tự tăng mức đột biến** khi cần.

```
   độ đa dạng  =  0,65 × (tỉ lệ nhiễm sắc thể duy nhất)
               +  0,35 × (tỉ lệ khác biệt về đường đi)
```

| Tình trạng | Tỉ lệ đột biến | Tỉ lệ nhập cư |
|---|---|---|
| bình thường | 0,25 | 0,08 |
| đa dạng < 0,45 | ≥ 0,35 | ≥ 0,10 |
| trì trệ ≥ 20 thế hệ | ≥ 0,45 | ≥ 0,15 |
| trì trệ ≥ 60 thế hệ | ≥ 0,70 | ≥ 0,25 |
| trì trệ ≥ 120 thế hệ | ≥ 0,90 | tối đa |

**Nhập cư** (*immigrant*) là đưa cá thể mới vào quần thể. Nhưng chúng **không ngẫu nhiên hoàn toàn**: chúng là nhiễu quanh nghiệm đương nhiệm, rồi repair và khử trùng lặp. Đây là **khởi động lại có kiểm soát**, không phải vứt bỏ tiến bộ.

**Churn** là một tín hiệu mới của bài toán động:

```
   churn  =  (số demand mới + số demand đã rời)
             ─────────────────────────────────────
             (sống sót + mới + đã rời)
```

Với dữ liệu thật, churn dao động 25–33 % (§4.2). Ý tưởng: **mốc nào demand thay đổi nhiều thì nghiệm cũ kém liên quan hơn, cần thăm dò rộng hơn ngay từ đầu** — không chờ tới khi trì trệ.

Cơ chế churn chỉ **nâng sàn**, không bao giờ làm yếu phản ứng với trì trệ.

### 7.9 Cận dưới và điều kiện dừng

**Cận dưới** là con số mà ta chứng minh được rằng *không nghiệm nào có thể tốt hơn*. Nếu GA chạm tới nó, có thể dừng ngay — đã tối ưu.

Hai cận, lấy giá trị lớn hơn:

```
   cận theo LƯU LƯỢNG:
      mọi demand phải đi qua ít nhất (số hop ngắn nhất) IP link
      ⇒  cận = ⌈ Σ (băng thông × số hop tối thiểu) / B ⌉

   cận theo NGÂN SÁCH:
      N = N₀ + (thêm) − (gỡ),  thêm ≥ 0,  thêm + gỡ ≤ ρ
      ⇒  cận = max(0, N₀ − ρ)
```

> 🐛 **Lỗi đã sửa:** bản cũ **chỉ dùng cận thứ hai**, tức **giả định nghiệm tối ưu luôn có ÍT lightpath hơn `z⁰`**. Điều này đúng với bài toán tĩnh (tải cố định, chỉ việc dọn dẹp) nhưng **sai với bài toán động** — khi tải tăng thì phải mở thêm. Và hàm tính cận của SA là một bản sao độc lập **cùng công thức sai**, nên GA và SA trong cùng file kết quả mang cận khác nhau. Đã gộp cả hai về một hàm chung.

---

## 8. Vòng ngoài — cuốn chiếu qua 12 mốc

### 8.1 Một vòng lặp làm gì

```
   previous = (chưa có gì)

   với mỗi mốc n = 0 … 11:

      ┌─ nếu đây là mốc ĐẦU TIÊN ─────────────────────────────┐
      │    z⁰ = y⁰  (cấu hình gốc, 175 lightpath)             │
      │    ρ  = KHÔNG GIỚI HẠN                                │
      └───────────────────────────────────────────────────────┘
      ┌─ nếu KHÔNG ───────────────────────────────────────────┐
      │    z⁰ = cấu hình VẬT LÝ của mốc trước   ◄── §8.2      │
      │    ρ  = ⌈ r × (số lightpath mốc trước) ⌉              │
      │    hạt giống warm start = nghiệm mốc trước  ◄── §8.4  │
      │    churn = tỉ lệ thay mới demand                      │
      └───────────────────────────────────────────────────────┘

      chạy GA
      nếu GA không tìm được nghiệm khả thi → xử lý ở §8.5
      previous = kết quả
```

### 8.2 Nối chuỗi `z⁰` — điểm dễ sai nhất của cả dự án

Câu hỏi tự nhiên: *"GA giải xong mốc n, lấy gì làm trạng thái ban đầu cho mốc n+1?"*

Câu trả lời trực giác là *"lấy nghiệm tốt nhất"*, tức **nhiễm sắc thể**. **Và nó sai.**

```python
z0 = nhiễm_sắc_thể_tốt_nhất.lightpaths        # ✗ SAI
z0 = cấu_hình_đã_decode.allocations           # ✓ ĐÚNG
```

**Vì sao sai.** Nhớ lại §6.4: repair **tự do tạo gene với bước sóng `None`** để decoder tự đặt. Sau decode, những gene đó **vẫn trở thành lightpath thật** — có mặt trong cấu hình vật lý với một bước sóng cụ thể. Nhưng **trong nhiễm sắc thể chúng vẫn mang `None`**.

Mà hàm lấy chữ ký của `z⁰` **chỉ giữ gene có bước sóng**:

```python
if g.slot_hint is not None:     # ← lọc ở đây
```

Nên những lightpath đó **biến mất khỏi `z⁰`** của mốc sau:

```
   gene bước sóng = None biến mất khỏi z⁰
         │
         ▼
   q⁻ (số lightpath gỡ) đếm THIẾU
         │
         ▼
   ngân sách ρ tiêu THIẾU
         │
         ▼
   |L⁽ⁿ⁻¹⁾| SAI  →  ρ của mốc sau SAI
         │
         ▼
   lỗi lan dồn qua cả 11 mốc
```

Và **không có gì báo lỗi.** Chương trình chạy bình thường, chỉ ra con số khác.

Cấu hình đã decode là **cấu hình vật lý thực sự tồn tại** sau mốc n: mọi lightpath đều có bước sóng cụ thể (hoặc `−1` nếu nội bộ PoP). Đó chính là trạng thái mà mạng thật sẽ ở sau khi áp dụng cấu hình — nên nó là `z⁰` đúng.

> **Test giá trị nhất trong cả bộ test rolling:** dựng cố ý một nghiệm chứa gene `bước sóng = None`, rồi khẳng định rằng số lightpath trong `z⁰` của mốc sau **đúng bằng** số lightpath mà mốc trước báo cáo.

Ngoài lightpath, việc nối chuỗi còn mang theo **đường đang chạy của từng demand**, và điều này phải **khoá theo mã demand, không theo chỉ số**:

> Mốc sau **sắp xếp lại và đổi kích thước** danh sách demand. Chỉ số 7 ở mốc n **không phải** demand ở chỉ số 7 mốc n+1. Mã trùng nhau bị báo lỗi chứ không âm thầm gộp.

**Khẳng định ngay sau khi nối chuỗi:** chạy bộ kiểm tra trên chính `z⁰` mới và yêu cầu **khả thi, số thay đổi = 0, không lỗi decode**. Một khẳng định duy nhất này bắt được mọi lỗi nối chuỗi ở mọi ranh giới mốc — nếu không có nó, lỗi chỉ hiện ra ở bảng kết quả cuối dưới dạng vài con số hơi lạ.

### 8.3 Ngân sách `ρ` và mốc khởi động

`ρ` giới hạn **số lightpath được thêm cộng số lightpath được gỡ** trong một lần tái cấu hình. Nó mô hình hoá thực tế: mỗi thao tác trên thiết bị thật tốn thời gian và có rủi ro.

```
   ρ  =  ⌈ r × (số lightpath hiện có) ⌉

   với |L| ≈ 275 và r = 0,15  ⇒  ρ ≈ 42
```

Ba điểm:

**① `ρ` tỉ lệ với kích thước cấu hình**, không phải hằng số như bản cũ. Mạng càng lớn thì mỗi lần được đổi càng nhiều — hợp lý hơn một con số cứng.

**② `ρ` vô hạn được mã hoá bằng `10⁹`, không dùng `float("inf")`** — vì code ép kiểu về số nguyên, và vô cực gây tràn số.

**③ Mốc đầu tiên PHẢI không giới hạn.** Nó phải đi từ `y⁰` (175 lightpath, cấu hình gốc cho mức tải nhẹ hơn nhiều) lên cấu hình chở được ~5,4 Tbps. Khoảng cách đó lớn hơn mọi ngân sách hợp lý; một `ρ` hữu hạn sẽ làm mốc đầu **bất khả thi ngay từ đầu và đầu độc mọi mốc sau**.

> ⚠️ **Hệ quả về công bằng khi so sánh.** Vì mốc 0 được ưu đãi, nó **bị loại khỏi mọi bảng kết quả** — và phải loại cho **CẢ BỐN** phương pháp.
>
> Bản đầu tiên chỉ loại cho GA. Kết quả: GA chỉ phải chở **375** Gbps·giờ còn đối chứng phải chở **461**. Con số của GA đẹp hơn, nhưng vì nó được đo trên bài toán nhẹ hơn. Sau khi sửa, cả bốn cùng chào **125 150** Gbps·giờ.
>
> Đây là loại lỗi **không test nào bắt được** — chỉ đọc lại định nghĩa đại lượng mới thấy.

### 8.4 Warm start — tái dùng nghiệm mốc trước

Khoảng **80 % demand sống ở `tₙ₊₁` đã sống ở `tₙ`** (§4.2), nên nghiệm mốc trước là điểm xuất phát rất tốt.

**Nhưng không chép thẳng được**: tập demand đã đổi, nên vector định tuyến có độ dài khác và chỉ số mang ý nghĩa khác.

```
   MỐC n                              MỐC n+1

   demand A ──► đường [0,3,7]    ───► demand A vẫn còn
   demand B ──► đường [2,5]      ───► demand B vẫn còn
   demand C ──► đường [1,9,4]    ──X  demand C ĐÃ RỜI  → bỏ
                                  ?   demand D MỚI ĐẾN → dùng đường ngắn nhất
```

Với demand còn sống, có hai trường hợp:

```
   ① đường cũ VẪN còn trong 10 đường ứng viên mới
         → dùng đúng chỉ số đó

   ② đường cũ KHÔNG còn
         → chọn đường ứng viên GIỐNG NHẤT, theo thứ tự:
             (a) trùng nhiều chặng nhất (độ đo Jaccard)
             (b) số chặng gần nhất
             (c) chỉ số nhỏ nhất        ← để kết quả tất định
```

Các nghiệm hạt giống được đưa vào quần thể ban đầu **sau khi repair** (repair sẽ cắt bỏ lightpath thừa của demand đã rời) và được khử trùng lặp.

> **Một chi tiết nhỏ nhưng là cả lập luận đồng nhất:** khi không có hạt giống warm start, hàm này **trả về trước khi chạm vào bộ sinh ngẫu nhiên**. Nhờ vậy đường chạy mặc định rút **đúng dãy ngẫu nhiên** như trước khi có tính năng này. Một lần rút thừa thôi là mọi quyết định sau đó lệch hết. Có test so sánh trạng thái bộ sinh ngẫu nhiên để chứng minh.

### 8.5 Khi GA thất bại: `hold` / `relax` / `abort`

Với `ρ` chặt, có mốc GA **không tìm được nghiệm khả thi nào**. Không thể dừng cả chuỗi, cũng không thể dùng một nghiệm vi phạm ràng buộc.

| Chính sách | Làm gì |
|---|---|
| **`hold`** (mặc định) | **giữ nguyên cấu hình cũ** — không đổi gì |
| `relax` | nới `ρ` rồi thử lại; nới hết mức vẫn hỏng thì **rơi về `hold`** |
| `abort` | dừng cả chuỗi |

**`hold` an toàn về mặt vật lý:** mọi gene của `z⁰` mang **bước sóng chính xác**, nên decoder tái dùng toàn bộ ⇒ `q⁺ = q⁻ = 0`, không vi phạm `ρ`, không vi phạm MBB. Vi phạm duy nhất còn lại có thể là **dung lượng** — đúng nghĩa vật lý *"không kịp tái cấu hình nên một phần lưu lượng không chở được"* — và bộ mô phỏng biến nó thành blocking. Chuỗi tiếp tục từ một cấu hình **đã từng được hiện thực hoá**.

> 🐛 **Một lỗi đã sửa ở đây.** Ban đầu **cả nhánh `abort` lẫn nhánh `hold` đều kiểm tra tên chính sách**. Khi `relax` thất bại, nghiệm rơi xuyên qua cả hai và chuỗi tiếp tục từ một cấu hình **chưa bao giờ được hiện thực hoá** — báo cáo ghi "đã giải" nhưng "không khả thi". Sửa bằng cách làm nhánh `hold` **vô điều kiện**, đúng như comment trong code:
>
> *"It must not be conditional on the policy name: falling through here with an infeasible result would chain the next slot from a configuration that was never realisable, which is the one thing the controller exists to prevent."*

> ⚠️ **Cảnh báo khi đọc kết quả.** Chữ `held` trong bảng kết quả **đếm số mốc** rơi vào trường hợp này. Một chuỗi có vài mốc `held` **không còn thực sự là** *"ρ = 0,15·|L|"* mà là *"ρ = 0,15·|L| ở những chỗ đạt được"*.
>
> Nếu siết `r` quá chặt, số lightpath nhìn có vẻ "đẹp" đơn giản vì GA đã **bỏ cuộc** ở vài mốc, chứ không phải vì nó tối ưu giỏi hơn. Vì vậy **mọi bảng tổng hợp đều báo số mốc `held`**, và trên biểu đồ các điểm có `held > 0` được **tách riêng và dán nhãn**.

### 8.6 Dấu vân tay chuỗi

Mỗi lần chạy sinh ra một mã băm SHA-256 gộp: dữ liệu đầu vào + 23 tham số cấu hình + **mã băm của 5 file `.py` cốt lõi**.

Nếu đổi một dòng trong `strict_ga.py`, mã này đổi, và tuỳ chọn `--resume` **từ chối** tiếp tục một chuỗi cũ. Không có nó, một chuỗi có thể bị ghép từ hai phiên bản code khác nhau mà không ai biết.

---

## 9. Giữa hai mốc — mô phỏng chấp nhận

Phần này **không tối ưu gì cả**. Nó chỉ **đo** xem cấu hình vừa chọn sống sót thế nào trong 2 giờ tiếp theo.

### 9.1 Cấu hình đóng băng

```
   CẤU HÌNH ĐÓNG BĂNG (không đổi suốt 2 giờ)
   ┌──────────────────────────────────────────┐
   │  arc[ 3] :  3 lightpath →  150 Gbps      │
   │  arc[16] : 12 lightpath →  600 Gbps      │
   │  arc[55] : 29 lightpath → 1450 Gbps      │
   │  ...                                     │
   └──────────────────────────────────────────┘
            │
            │   tải thì THAY ĐỔI liên tục
            ▼
   ┌──────────────────────────────────────────┐
   │  arc[55] đang tải 1412 / 1450 Gbps       │
   │          còn trống 38 Gbps               │
   └──────────────────────────────────────────┘
```

> **Mỗi phương pháp chỉ có MỘT việc: sinh ra cấu hình đóng băng + định tuyến tại mỗi `tₙ`.** Toàn bộ phần đo dùng **chung một đoạn mã** cho cả bốn phương pháp. Đây là điều kiện tiên quyết để bốn đường trên cùng một trục có thể so với nhau.

### 9.2 Một request đến thì sao

```
   request mới: 18 Gbps, từ ip_3 tới ip_4
        │
        ▼
   ┌─ là hypergiant? ──────────────────────────────────┐
   │  CÓ  → chọn điểm peering                          │
   │        thất bại → CHẶN (lý do: peering)           │
   └───────────────────────────────────────────────────┘
        │
        ▼
   ┌─ có đường ứng viên nào cho cặp (nguồn, đích)? ────┐
   │  KHÔNG → CHẶN (lý do: unroutable)                 │
   │          và HOÀN LẠI chỗ peering đã đặt tạm       │
   └───────────────────────────────────────────────────┘
        │
        ▼
   ┌─ thử LẦN LƯỢT 10 đường ứng viên ──────────────────┐
   │                                                   │
   │  đường[0]: arc 13 còn  5 / cần 18   ✗             │
   │  đường[1]: arc 14 còn 80 ✓                        │
   │            arc 69 còn 62 ✓                        │
   │            arc 55 còn 41 ✓   MỌI chặng đủ → NHẬN  │
   │                                                   │
   │  nếu hết 10 đường  → CHẶN (lý do: capacity)       │
   │                      và HOÀN LẠI chỗ peering      │
   └───────────────────────────────────────────────────┘
```

**Ba chi tiết dễ bỏ sót:**

1. **Kiểm MỌI chặng của đường**, không phải chặng tệ nhất. Một đường 4 chặng chỉ được nhận nếu cả 4 đều còn đủ chỗ.
2. **Request bị chặn không để lại dấu vết.** Chỗ peering đặt tạm được **hoàn lại**. Không có bước này, peering rò rỉ dần theo thời gian và kết quả sai dồn.
3. **Không thử lại** trước lần tối ưu kế tiếp. Nếu cho thử lại liên tục thì kết quả phụ thuộc **tần suất thử**, không còn là tính chất của cấu hình.

Khi một request **rời**, nó trả lại băng thông trên mọi arc của đường và trả lại chỗ peering. Nếu nó đã **bị chặn** từ đầu thì việc rời là **vô tác dụng** — nó chưa bao giờ giữ gì.

### 9.3 Sáu lý do chặn — tách riêng, không gộp

| Lý do | Nghĩa |
|---|---|
| `capacity` | IP link đã kín trong giới hạn lightpath đang có |
| `peering` | điểm kết nối của hypergiant hết băng thông hoặc transceiver |
| `transceiver` | router hết bộ thu phát |
| `wavelength` | không còn bước sóng chung trên đường quang |
| `unroutable` | không có đường ứng viên cho cặp (nguồn, đích) |
| `drop_at_reopt` | bị loại ngay tại mốc tối ưu (chốt an toàn, chỉ kích hoạt nếu GA trả nghiệm bất khả thi) |

> **Vì sao phải tách:** phương pháp **tham lam không bao giờ tháo lightpath** nên sẽ bò dần lên **trần transceiver** và bắt đầu chặn vì lý do đó. Gộp vào `capacity` sẽ che mất hiện tượng này — đó là một kết quả hợp lệ và thú vị, không phải nhiễu.

### 9.4 Đo blocking bằng Gbps · giờ, không bằng số request

Mỗi khoảng thời gian giữa hai sự kiện, ta **tích phân** băng thông:

```
   băng thông
      ▲
      │      ┌────────┐
 chào │ ─────┘        └────────────      ◄── offered (tổng yêu cầu)
      │ ▓▓▓▓▓▓▓▓▓▓░░░░▓▓▓▓▓▓▓▓▓▓▓▓
 chở  │ ─────┐        ┌────────────      ◄── carried (thực sự chở được)
      │      └────────┘
      └──────────────────────────────────► thời gian
        t=126         t=130        t=134

        phần ░░░ = BỊ CHẶN  (diện tích, không phải số đếm)
```

```
   chào[n]  = Σ  (băng thông × thời gian sống trong cửa sổ)
   chở[n]   = Σ  (băng thông × thời gian GIỮ ĐƯỢC ĐƯỜNG trong cửa sổ)
   chặn[n]  = chào[n] − chở[n]                        ◄── theo CẤU TRÚC
```

Đơn vị là **Gbps × đơn vị thời gian** (1 đơn vị = 15 phút); biểu đồ nhân 0,25 để ra Gbps·giờ.

> **Vì sao phải tích phân theo thời gian chứ không đếm số request:** một request bị chặn ở cửa sổ này **vẫn còn sống** ở mốc sau và sẽ được định tuyến khi đó. Nên *số request bị chặn* **không bảo toàn**, còn *lưu lượng bị chặn* thì có.

Ba bất biến được test:

- `chào == chở + chặn` tới sai số `10⁻⁶`, ở **mọi** cửa sổ và trên tổng;
- nhận-rồi-rời khôi phục **chính xác** mọi trạng thái về như trước;
- **số lightpath bất biến** qua cả cửa sổ — nếu vỡ thì khái niệm "đóng băng" mất nghĩa.

---

## 10. Khác biệt với GA cũ, chi tiết từng file

### 10.1 Nguyên tắc xuyên suốt

> **Mọi tính năng mới mặc định TẮT, và khi tắt thì hành vi phải giống hệt bản cũ TỚI TỪNG BIT.**

Vì sao quan trọng đến thế: repo có kết quả cũ đã lưu kèm dấu vân tay. Nếu một thay đổi âm thầm làm đổi quỹ đạo tìm kiếm, ta sẽ **không bao giờ biết** kết quả mới tốt hơn vì thuật toán hay vì ngẫu nhiên.

Cơ chế bảo đảm: **ảnh chụp vàng** (*golden snapshot*) được tạo và commit **riêng một commit, trên mã chưa sửa**, lưu cả mã băm của **trạng thái bộ sinh ngẫu nhiên**. Digest này là công cụ sắc nhất — nó gãy khi có **bất kỳ** lần rút ngẫu nhiên thừa hoặc thiếu, kể cả khi kết quả cuối vẫn giống nhau một cách tình cờ.

### 10.2 `strict_eon.py` — mô hình bài toán

| Thêm | Chi tiết |
|---|---|
| Hàm mục tiêu có trọng số `(α, γ, δ)` | mặc định `(1, 0, 0)` = y hệt bản cũ |
| `LOCAL_SLOT = -1` | lightpath nội bộ PoP |
| `RHO_UNLIMITED = 10⁹` | mốc khởi động |
| `transceivers` | `{router: 100}`; rỗng = không áp ràng buộc |
| `previous_routes` | `{mã demand: đường}` để đếm reroute |
| `local_arcs` | tập 11 arc nội bộ |
| `slot_index` | truy vết mốc |
| mô hình link vô hướng | `arc_lookup()`, chính tắc hoá |
| đệm chữ ký `z⁰` | nhanh hơn 2–3 lần, hành vi không đổi |
| 5 trường mới trong báo cáo | transceiver ×4 + số reroute |
| 2 hàm cận dưới | §7.9 |

**Ổn định mã băm — ràng buộc then chốt.** Dữ liệu cũ phải cho **đúng mã băm cũ**. Giải bằng cách: các trường mới **chỉ được ghi vào payload khi chúng khác mặc định**. Mọi instance cũ do đó cho đúng JSON chính tắc như trước.

### 10.3 `strict_decoder.py` — giải mã và kiểm tra

| Thay đổi | Chi tiết |
|---|---|
| cấp bước sóng | trả `LOCAL_SLOT` cho arc nội bộ ⇒ **sửa lỗi chặn đường** (§11.1) |
| kiểm phổ / MBB-phổ | bỏ qua lightpath nội bộ |
| kiểm ánh xạ | chấp nhận `−1` cho arc nội bộ, **từ chối** cho arc thường |
| đếm transceiver | trả `(0,0)` ngay khi không có giới hạn nào được cấu hình |
| MBB-transceiver | kiểm trạng thái `z⁰ ∪ q⁺`, bật/tắt bằng cờ |
| đếm reroute | demand ngoài khoảng đã là vi phạm flow ⇒ đóng góp **0** reroute (tránh phạt kép) |
| tra cạnh quang | **chính tắc hoá** ⇒ **sửa 147 vi phạm** (§11.2) |

### 10.4 `strict_ga.py` — engine

| Thay đổi | Mặc định | Khi để mặc định |
|---|---|---|
| biên an toàn `s` | `0.0` | biểu thức cũ **từng ký tự** |
| chế độ cận dưới | `"auto"` | sửa lỗi có chủ đích (§7.9) |
| hạt giống warm start | rỗng | `return` **trước** mọi lần rút ngẫu nhiên |
| giữ quần thể cuối | tắt | trả danh sách rỗng |
| churn | tắt | `return` trước mọi số học mới |
| hình phạt transceiver | — | bằng 0 khi không có giới hạn |
| hàm `cần[a]` tách riêng | — | dùng chung repair + ước lượng nhanh |
| ưu tiên arc chạm router quá tải | — | nhánh cũ khi không có giới hạn |

> 🐛 **Một lỗi tinh vi bị ảnh chụp vàng bắt được.** Ban đầu tôi đưa phần vượt transceiver thành **một trường riêng đứng đầu** trong bộ số ước lượng nhanh. Sáu chỗ gọi đều so sánh `score[0] < current[0]`; với trường mới nó thành `0 < 0` và **âm thầm từ chối mọi đề xuất đột biến** — GA mất hẳn toán tử mạnh nhất mà không báo gì. Sửa bằng cách **gộp vào số hạng đầu** với hệ số phạt 1 000.

> 🐛 **Một lỗi sập chương trình.** Code cũ cộng thẳng vào thống kê toán tử theo khoá. Khi một hạt giống warm start trở thành nghiệm đương nhiệm, khoá `"warm_start"` không tồn tại ⇒ **`KeyError`**. Sửa bằng tra khoá an toàn.

### 10.5 File mới

| File | Dòng | Vai trò |
|---|---|---|
| `strict_rolling.py` | 637 | vòng ngoài: nối chuỗi, ρ, khởi động, fallback, vân tay |
| `strict_warm_start.py` | 183 | chiếu nghiệm giữa hai mốc |
| `dynamic/` (12 module) | 3 491 | toàn bộ tầng dữ liệu động |
| `run_dynamic_study.py` | 331 | CLI chạy nghiên cứu |
| `plot_dynamic_study.py` | 127 | CLI vẽ hình |

### 10.6 Kiểm thử

**304 test**, chạy xanh **kể cả khi không có bộ dữ liệu thật** — một fixture tổng hợp tí hon (5 PoP / 6 router / 7 link, trong đó 2 router cùng PoP để phủ trường hợp nội bộ, 40 request, 4 mốc) gánh toàn bộ pipeline trong **≈ 2 giây**.

| Nhóm | Khẳng định quan trọng nhất |
|---|---|
| Ảnh chụp vàng | trạng thái bộ sinh ngẫu nhiên không đổi sau toàn bộ refactor |
| Đồng nhất hàm mục tiêu | `==` **và** biểu diễn chuỗi giống nhau trên ~500 tổ hợp |
| Mã băm dataset | tái tạo đúng mã băm đã lưu |
| **Nối chuỗi** | **số lightpath trong `z⁰` mốc sau = số lightpath mốc trước báo cáo**, kể cả khi nghiệm chứa gene `None` |
| Bảo toàn lưu lượng | `chào == chở + chặn` tới `10⁻⁶` |
| Tất định | hai lần chạy cùng hạt → CSV **giống hệt từng byte** |

---

## 11. Ba lỗi mô hình chỉ lộ ra khi chạy dữ liệu thật

Điểm chung: **không lỗi nào làm chương trình báo lỗi.** Chúng chỉ làm chương trình **giải đúng một bài toán khác**.

### 11.1 Lightpath nội bộ PoP không decode được

| | |
|---|---|
| **Triệu chứng** | Mọi nghiệm đều không khả thi, không rõ nguyên nhân |
| **Nguyên nhân** | 11/70 IP link nối hai router **cùng một PoP** ⇒ đường quang rỗng ⇒ decoder không tìm được sợi nào để cấp bước sóng ⇒ decode thất bại. Vì tải luôn chạy qua ít nhất một trong số đó, **không một nghiệm nào có thể khả thi** |
| **Cách sửa** | `LOCAL_SLOT = -1`: bỏ qua kiểm tra phổ, **giữ nguyên** mọi phép đếm khác |
| **Bài học** | Thông tin đã có sẵn trong dữ liệu — bộ sinh đánh dấu rõ `status='local'`. Chỉ là ta chưa đọc tới |

### 11.2 Hai chiều của một sợi rơi vào hai khoá chiếm dụng

| | |
|---|---|
| **Triệu chứng** | **147 vi phạm ánh xạ** trên dữ liệu thật |
| **Nguyên nhân** | Hàm tra cạnh quang trả về **hop thô**, nên hai lightpath ngược chiều trên **cùng một sợi** được ghi vào **hai khoá khác nhau** — một xung đột bước sóng **thật** nhưng bộ kiểm tra **không thấy** |
| **Cách sửa** | Chính tắc hoá ngay trong hàm đó, và **dùng lại chính nó** ở bước kiểm ánh xạ |
| **Bài học** | Lỗi im lặng nguy hiểm nhất: bộ kiểm tra **báo khả thi** cho một cấu hình vật lý bất khả thi |

Đây chính là lý do thực tế của mô hình `(min, max)` đã mô tả ở §1.4.

### 11.3 Thiếu ràng buộc transceiver

**Phần (a): thiếu ràng buộc.**

| | |
|---|---|
| **Triệu chứng** | GA cho nghiệm "đẹp" nhưng không tồn tại được trên phần cứng |
| **Nguyên nhân** | Nhánh cũ chỉ kiểm flow/capacity/mapping/spectrum/MBB/ρ. Định tuyến đường-ngắn-nhất ngây thơ cần **113 transceiver tại `ip_14`** trong khi chỉ có **100** |
| **Cách sửa** | Thêm ràng buộc cứng — **và ba chỗ khác nữa** |

> **Thêm vào bộ kiểm tra là CHƯA ĐỦ.** Bộ kiểm tra chỉ biết **nói không**; nó không chỉ đường. Phải sửa thêm ba chỗ, nếu không GA **không có tín hiệu nào** để đi về phía nghiệm khả thi:
>
> 1. **hàm ước lượng nhanh** phải có số hạng transceiver;
> 2. **thứ tự ưu tiên arc** của đột biến `guided` phải đặt arc chạm router quá tải lên đầu;
> 3. **điểm vi phạm** phải đếm theo **độ lớn** vi phạm, không chỉ **số nút** vi phạm.
>
> Và một lớp thứ tư: phải kiểm **trạng thái chuyển tiếp** `max(z⁰, cần)`, không chỉ trạng thái cuối.

**Phần (b): một lựa chọn mô hình của chúng tôi, không có trong paper.**

Paper ràng buộc make-before-break **chỉ trên phổ**: `z⁰ ∪ q⁺` không được chồng lấn bước sóng. Chúng tôi mở rộng: trạng thái `z⁰ ∪ q⁺` cũng phải thoả giới hạn transceiver — vì trong pha chuyển tiếp, lightpath cũ và mới **cùng tồn tại** nên cùng chiếm bộ thu phát. Về vật lý **hợp lý**. Nhưng nó **khắt khe hơn đáng kể**.

**Cách chẩn đoán, đáng kể lại vì nó là phương pháp:**

| Giả thuyết | Kiểm chứng | Kết luận |
|---|---|---|
| ① `ρ` quá chặt | chạy mốc 4 tại `ρ = 55 / 110 / 300 / 100 000` → **kết quả GIỐNG HỆT NHAU** | **Bác bỏ.** Kết quả giống hệt qua ba bậc độ lớn là tín hiệu rất mạnh rằng `ρ` không phải biến ràng buộc |
| ② GA thiếu ngân sách tìm kiếm | tăng ngân sách đánh giá | **Bác bỏ.** Không đổi |
| ③ Chính ràng buộc ta thêm vào | tắt MBB-transceiver | **Đúng.** Mốc giải được ngay |

**Quyết định:** giữ ràng buộc trong code nhưng làm nó **tuỳ chọn** (cờ `--no-mbb-transceivers`). Kết quả chính chạy với **mô hình của paper** để so sánh được.

> **Tự đính chính:** chúng tôi từng kết luận *"biên an toàn hầu như không mua được gì"*. Kết luận đó **sai** — nó bị nhiễu bởi chính ràng buộc này đang bật. Với mô hình của paper, `s = 0,05` **cắt 51 % lưu lượng bị chặn**.

---

## 12. Cách chạy và kết quả

### 12.1 Lệnh

Chạy bộ kiểm thử:

```bash
pytest -q
```

Kết quả chính — bốn phương pháp:

```bash
python run_dynamic_study.py \
    --methods ga,sa,greedy,y0 \
    --seeds 42,43,44 \
    --rho-ratios 0.15 \
    --safety-margins 0.0 \
    --no-mbb-transceivers \
    --study-dir figures/dynamic_study/ga_vs_sa
```

Quét ngân sách `ρ`:

```bash
python run_dynamic_study.py --resume \
    --rho-ratios 0.05,0.10,0.15,0.20,0.30 \
    --seeds 42,43,44 \
    --no-mbb-transceivers \
    --study-dir figures/dynamic_study/rho_sweep
```

Quét biên an toàn `s`:

```bash
python run_dynamic_study.py --resume \
    --safety-margins 0.0,0.05,0.10,0.15,0.20,0.30 \
    --rho-ratios 0.15 --seeds 42,43,44 \
    --no-mbb-transceivers \
    --study-dir figures/dynamic_study/safety_sweep
```

Sinh hình:

```bash
python plot_dynamic_study.py --study-dir figures/dynamic_study/ga_vs_sa
```

### 12.2 Tham số chính

| Cờ | Mặc định | Ý nghĩa |
|---|---|---|
| `--methods` | `ga,greedy,y0` | tập phương pháp so sánh |
| `--rho-ratios` | `0.15` | danh sách `r` |
| `--safety-margins` | `0.0` | danh sách `s` |
| `--seeds` | `42` | hạt giống GA; vì ngẫu nhiên ⇒ nên dùng ≥ 3 |
| `--population` | `20` | kích thước quần thể |
| `--eval-budget` | `8000` | ngân sách đánh giá **mỗi mốc** |
| `--generations` | `2000` | trần số thế hệ |
| `--optical-k` | `3` | số đường quang ứng viên (`1` = tái lập dữ liệu gốc) |
| `--infeasible-policy` | `hold` | `hold` / `relax` / `abort` |
| `--no-warm-start` | tắt | bỏ warm start |
| `--no-mbb-transceivers` | tắt | **dùng mô hình của paper** |
| `--resume` | tắt | bỏ qua tổ hợp đã chạy xong |

### 12.3 Đầu ra

Bốn file CSV dưới `<study-dir>/raw_results/`:

| File | Một dòng = | Cột đáng chú ý |
|---|---|---|
| `runs.csv` | một tổ hợp `(phương pháp, r, s, hạt)` | tỉ lệ chặn, số lightpath TB, số mốc `held` |
| `slots.csv` | một mốc của một lần chạy | `reported` (mốc 0 = `False`), trạng thái, `rho`, `q_plus`, `q_minus` |
| `events.csv` | một sự kiện đến/rời | dựng trục thời gian cho hình |
| `blocks.csv` | một request bị chặn | lý do chặn (6 loại ở §9.3) |

Tám hình dưới `<study-dir>/`.

### 12.4 Kết quả

**Bảng chính** — `r = 0,15`, `s = 0`, mô hình của paper, mốc 1–11, lưu lượng chào = 125 150 Gbps·giờ cho **cả bốn phương pháp**:

| Phương pháp | LP TB | Chặn | LP·giờ | Tái cấu hình | Mốc `held` | Số hạt |
|---|---|---|---|---|---|---|
| `y⁰` đóng băng | 175,0 | 54,84 % | 3 850 | 0 | 0 | 1 |
| Tham lam tăng dần | 302,9 | 6,93 % | 6 664 | 0 | 0 | 1 |
| SA | 250,0 | 18,56 % | 5 500 | 0 | **11** | 1 |
| **GA** | 272,6 | **5,17 %** | 5 997 | 283 | 1,0 | 3 |

> **Đọc đúng bảng này:**
>
> SA có **ít lightpath nhất** (250) — nhưng cột `held` bằng **11/11**: nó **giữ nguyên cấu hình ở mọi mốc**, tức **đã bỏ cuộc**. Con số lightpath thấp vì **không có gì thay đổi**, không phải vì nó tối ưu giỏi.
>
> Tham lam dùng **nhiều** lightpath hơn GA (302,9 so với 272,6) mà **vẫn chặn nhiều hơn** (6,93 % so với 5,17 %) — vì nó **không bao giờ tháo**, nên tài nguyên kẹt ở nơi lưu lượng đã rời đi. Đây là bằng chứng rõ nhất rằng **tháo có kiểm soát**, tức ngân sách `ρ`, là thứ bài toán động cần.
>
> GA dùng **ít hơn 10,0 %** lightpath so với tham lam mà chặn ít hơn.

**Quét `ρ`** (3 hạt, `s = 0`) — lộ ra **ba vùng hành vi**:

| `r` | LP TB | Chặn | Khoảng giữa 3 hạt | Tái cấu hình | `held` | Vùng |
|---|---|---|---|---|---|---|
| 0,05 | 251,3 | 18,37 % | 18,21–18,56 | 0 | `[11,11,11]` | **đóng băng** |
| 0,10 | 262,3 | 10,94 % | **3,91–14,88** | 126 | `[0,9,9]` | **chuyển pha** |
| **0,15** | 274,8 | **4,15 %** | 4,10–4,17 | 317 | `[0,0,0]` | **bão hoà** |
| 0,20 | 276,8 | 4,20 % | 4,18–4,21 | 328 | `[0,0,0]` | bão hoà |
| 0,30 | 276,8 | 4,20 % | 4,18–4,21 | 328 | `[0,0,0]` | bão hoà |

- **Vùng đóng băng** (`r` quá nhỏ): ngân sách không đủ để đổi gì, mọi mốc đều `held`.
- **Vùng chuyển pha**: cực kỳ nhạy — ba hạt cho `3,91 %`, `14,88 %` và ở giữa. Một lần chạy duy nhất ở đây **không nói lên gì**.
- **Vùng bão hoà**: `r = 0,20` và `r = 0,30` giống nhau **đến từng chữ số** ⇒ `ρ` không còn ràng buộc.

Kết quả bão hoà cũng **bác bỏ** giả thuyết *"ρ lớn làm tìm kiếm lan man"*.

**Khuyến nghị vận hành: `r = 0,15`** — giá trị nhỏ nhất trong vùng bão hoà.

**Quét biên an toàn `s`** (3 hạt, `r = 0,15`):

| `s` | LP TB | Chặn | `held` |
|---|---|---|---|
| 0 | 274,8 | 4,15 % | `[0,0,0]` |
| 0,05 | 294,2 | 2,03 % | `[0,0,0]` |
| 0,10 | 310,5 | 1,13 % | `[0,0,1]` |
| 0,15 | 329,9 | **0,43 %** | `[0,0,0]` |
| 0,20 | 291,1 | 18,65 % | `[12,1,0]` ← **lưỡi dao** |
| 0,30 | 175,0 | 55,15 % | `[12,12,12]` ← **vách đứng** |

`s = 0,05` thêm **7,1 %** lightpath và cắt **51 %** lưu lượng bị chặn. Đó là một đánh đổi rất tốt.

> **Vì sao sụp đổ ở `s` lớn:** từ `s ≥ 0,20`, repair đòi **nhiều lightpath hơn mức `ρ` cho phép cấu hình dịch chuyển tới**, nên GA không chạm tới được và chuỗi rơi về `hold`. Biên an toàn và ngân sách tái cấu hình **đánh nhau**.

> **Tự đính chính:** tôi từng viết *"có vách đứng ở `s ≥ 0,20`"*. Chạy 3 hạt cho thấy `s = 0,20` là **lưỡi dao** — `[12,1,0]`: một hạt sụp hoàn toàn, một gần như không sao, một hoàn toàn ổn. **Vách đứng thật nằm ở `s = 0,30`.** Một hạt duy nhất sẽ ủng hộ **cả hai** kết luận — đó chính là lý do phải dùng ba.

---

## 13. Phụ lục: tra nhanh ký hiệu ↔ code

### 13.1 Ký hiệu toán ↔ cấu trúc dữ liệu

| Ký hiệu | Nghĩa | Trong code |
|---|---|---|
| `x^d_uv` | demand `d` có đi qua link `uv` không | `routing_genes[d]` → `demand_paths[d][gene]` |
| `y_uv,p` | số lightpath của link `uv` trên đường quang `p` | đếm theo `(ip_arc, optical_path)` |
| `z^{p,s}_uv` | một lightpath cụ thể | `LightpathAllocation(ip_arc, optical_path, slot)` |
| `z⁰` | cấu hình đang chạy | `instance.baseline.lightpaths` |
| `q⁺`, `q⁻` | lightpath thêm / gỡ | hiệu của hai `Counter` |
| `z̄ = z⁰ + q⁺` | trạng thái chuyển tiếp MBB | bảng chiếm dụng trong `decode()` |
| `ρ` | ngân sách thay đổi | `instance.rho` |
| `B` | dung lượng dùng được mỗi lightpath | `instance.capacity` = **50,0** |
| `W` | số bước sóng mỗi sợi | `instance.slots` = **100** |
| `T_v` | trần transceiver mỗi router | `instance.transceivers[v]` = **100** |
| `s` | biên an toàn | `cfg.capacity_safety_margin` |
| `r` | tỉ lệ sinh `ρ` | `RhoPolicy.ratio` |
| `D_n` | tập demand tại mốc n | `instance.demands` |
| `tₙ` | mốc tái tối ưu | `126 + 8n` |
| `LB` | cận dưới | `lightpath_lower_bound()` |
| `H(X)` | chi phí trễ | `report.delay_cost` |
| `V(X)` | điểm vi phạm | `report.violation_score` |
| `K(X)` | thứ hạng | `report.rank()`, bộ 4 số |

### 13.2 Hằng số hay gặp

| Hằng | Giá trị | Nghĩa |
|---|---|---|
| `LOCAL_SLOT` | `-1` | lightpath nội bộ PoP |
| `RHO_UNLIMITED` | `10⁹` | mốc khởi động (không dùng `inf` vì `int()` tràn) |
| hình phạt transceiver | `1000` | gộp vào số hạng đầu của ước lượng nhanh |
| bước nhảy hạt giống | `1000` | `hạt_mốc_n = hạt + 1000·n` |
| dung sai dung lượng | `10⁻⁹` | khớp giữa repair và bộ kiểm tra |
| chuẩn hoá dung lượng vượt | `80,0` | trong điểm vi phạm |
| chuẩn hoá transceiver vượt | `10,0` | trong điểm vi phạm |
| đơn vị thời gian | 15 phút | `tₙ = 126 + 8n` ⇒ cách nhau 2 giờ |

### 13.3 Những chỗ dễ nhầm nhất

| Nhầm lẫn | Sự thật |
|---|---|
| "slot" = bước sóng | **Hai nghĩa**: bước sóng *và* mốc thời gian. Xem §1.1 |
| "arc" = cung có hướng | Trong bản động nó là **định danh IP link**, vô hướng. §1.4 |
| Dung lượng lightpath = 100 Gbps | **50 Gbps** hiệu dụng. §2.4 |
| `z⁰` mốc sau = nhiễm sắc thể mốc trước | **Sai.** Phải lấy cấu hình đã decode. §8.2 |
| Biên an toàn phóng to tải | **Sai.** Nó thu nhỏ dung lượng. §7.3 |
| `slot_hint` là gợi ý đặt chỗ | Với chính sách mặc định, nó chỉ là **chìa khoá tái dùng**. §7.4 |
| Ít lightpath = tốt hơn | SA có ít nhất **vì nó bỏ cuộc**. Luôn đọc cột `held`. §12.4 |
| Một lần chạy là đủ | Vùng chuyển pha cho `3,91 %` hoặc `14,88 %` tuỳ hạt. §12.4 |
