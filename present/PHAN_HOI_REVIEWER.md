# Phản hồi 12 nhận xét của reviewer — bản thảo `paper_GA_dynamic.docx`

Nguồn: `Cross_Layer_Optimization_GA_Review_2026_11_08.pdf`, 12 chú thích màu đỏ trên 5 trang.
Phân loại: **L** = lỗi phải sửa · **T** = thắc mắc phải trình bày cho rõ.

---

## Trang 1 — phần đầu bài

### 1. (L) "Sửa lại abstract cho đúng nội dung đi nhé"

**Lỗi thật.** Abstract của bản cũ chưa hề được sửa từ bản SA: nó viết *"we further develop a penalty-based simulated annealing algorithm"* và *"minimizes optical resource cost"*, trong khi bài đã chuyển sang GA. Nó cũng không nhắc một chữ nào về demand động.

**Đã làm:** viết lại hoàn toàn. Abstract mới nêu đúng bốn thứ của bài này — bài toán cuốn chiếu (re-planning mỗi 2 giờ, cấu hình đóng băng giữa hai mốc), mô hình ILP mỗi epoch có nối chuỗi, GA ưu tiên khả thi, và kết quả đo được (54,84 % → 5,17 % lưu lượng bị chặn; ít hơn tham lam 10,0 % lightpath). Không còn chữ "simulated annealing" nào trong vai trò phương pháp đề xuất.

### 2. (L) "Sửa cả tiêu đề và list author nhé. Chưa cần để Hưng & Đức trong bản thảo này."

**Lỗi thật, hai phần.**
- Tiêu đề cũ: *"Physically Aware Multi-Layer Reoptimization for IP-over-WDM Networks"* — sai ở **WDM**, vì toàn bộ phần mô hình trong bài viết "IP-over-EON"; và nó không phản ánh phần đóng góp mới là tính động.
- Danh sách tác giả có Dinh Hung Duong và Anh Duc Vu.

**Đã làm:**
- Tiêu đề mới: **"Rolling Multi-Layer Reoptimization for IP-over-EON Networks under Dynamic Traffic"** — thống nhất EON, và nêu đúng đóng góp.
- Tác giả còn: Quang Huy Duong (liên hệ), Thanh Tung Dinh, Trinh Van Chien.

### 3. (L) "Phần intro cũng cần sửa cho đúng"

**Lỗi thật.** Intro cũ kết bằng *"In this paper, we present an integer linear programming (ILP) formulation…"* — tức là giới thiệu một bài ILP thuần, không nói gì về GA lẫn tính động, và không có danh sách đóng góp.

**Đã làm:** viết lại hai đoạn cuối và thêm một đoạn mới nêu rõ hai tính chất bị bỏ qua trong mô hình tĩnh (tái cấu hình rời rạc theo mốc; demand là luồng request chứ không phải ma trận), rồi mô tả bài toán cuốn chiếu. Thêm **danh sách 5 đóng góp** có đánh dấu (mô hình, phần chặt chẽ hoá MBB, GA, mô hình chấp nhận, nghiên cứu thực nghiệm), mỗi mục trỏ tới đúng section.

---

## Trang 4 — phần công thức

### 4. (T) "Không thấy trường hợp nào q⁺ được tác động để đạt giá trị 1?"

**Thắc mắc chính đáng — bản cũ không giải thích.** Bản cũ chỉ có `q⁺ ≤ 1 − z⁰` và `q⁻ ≤ z⁰`, đều là chặn trên; hàm mục tiêu không thưởng cho `q⁺ = 1`, nên nhìn vào mô hình đúng là không thấy chỗ nào ép `q⁺` lên 1.

**Đã trình bày rõ:** thêm **Lemma 1 (Add/remove indicators are determined)** kèm chứng minh. Ý: `q⁺, q⁻` **không phải biến tự do** — với `z⁰, z` nhị phân, hệ (12)–(13) chỉ có **đúng một** nghiệm:

```
q⁺ = max(0, z − z⁰),   q⁻ = max(0, z⁰ − z)
```

Chứng minh phân hai trường hợp: nếu `z⁰ = 0` thì `q⁻ = 0` nên `q⁺ = z`; nếu `z⁰ = 1` thì `q⁺ = 0` nên `q⁻ = 1 − z`. Vậy **`q⁺ = 1` chính xác khi `z⁰ = 0` và `z = 1`**, tức khi xuất hiện một lightpath chưa có trong cấu hình cũ.

Bài cũng nêu ba hệ quả của bổ đề, để thấy nó không phải hình thức: (i) ràng buộc ngân sách ρ thực sự ràng buộc `z` chứ không ràng buộc biến phụ; (ii) tính bù trừ `q⁺·q⁻ = 0` là hệ quả, **không cần thêm ràng buộc riêng**; (iii) một heuristic sinh thẳng `z` — như GA của chúng tôi — tính được `A = Σq⁺`, `R = Σq⁻` chính xác bằng hiệu đa tập với `z⁰`, không phải tìm kiếm trên chúng.

Ngoài ra bảng biến đã khai báo **miền giá trị tường minh** `q⁺, q⁻ ∈ {0,1}` (bản cũ chỉ mô tả bằng lời).

### 5. (L) "Công thức (14) bị sai, vì công thức này không consider old paths trong quá trình MBB???"

**Reviewer đúng — và đây là điểm kỹ thuật đáng giá nhất của cả vòng review.** Công thức (14) của bản cũ — là (17) trong bản mới — là ràng buộc dung lượng ở trạng thái chuyển tiếp:

```
Σ_d b_d · x^d_uv  ≤  C · Σ_p Σ_s z̄^{p,s}_uv
```

Vế trái dùng **định tuyến cuối** `x`. Nhưng trong pha make-before-break, định tuyến cũ `x⁰` vẫn còn hiệu lực một phần khi lưu lượng đang được chuyển dần, nên ràng buộc này chưa phủ hết trạng thái chuyển tiếp.

**Đã làm — không chỉ sửa mà phát biểu chính xác điều kiện:** thêm **Proposition 1 (Validity of the transient-capacity constraint)** kèm chứng minh:

- **Nếu chuyển mạch nguyên tử** (toàn bộ demand đổi đường trong một lần commit bảng định tuyến), thì (14) là **cần và đủ**. Lý do: chỉ có hai trạng thái, `(x⁰, z̄)` và `(x, z̄)`; trạng thái đầu tự động khả thi vì `z̄ ⊇ z⁰` và `(x⁰, z⁰)` vốn đã thoả dung lượng; trạng thái sau chính là (14).
- **Nếu chuyển mạch tuần tự** từng demand theo thứ tự tuỳ ý, (14) **không đủ**. Điều kiện cần và đủ là

```
Σ_d b_d · x̄^d_uv  ≤  B · Σ_p Σ_s z̄^{p,s}_uv
x̄^d_uv ≥ x^{0,d}_uv,   x̄^d_uv ≥ x^d_uv,   x̄^d_uv ∈ {0,1}
```

tức `x̄ = max(x⁰, x)` đã tuyến tính hoá. Chứng minh lấy supremum tải trên một IP link qua mọi thứ tự chuyển và mọi thời điểm.

**Và nói thẳng giả thiết đang dùng:** phần thực nghiệm chạy theo mô hình **chuyển mạch nguyên tử**, tức là vẫn áp (14). Bài ghi rõ điều đó là một *giả thiết mô hình*, nêu rõ cái giá của phiên bản tuần tự (thêm `|D_n|·|E^IP|` biến nhị phân), thay vì để ngầm. Đây là điểm reviewer nên soi lại ở vòng sau.

### 6. (T) "X = (r, G), thì G được định nghĩa thế nào?"

**Thắc mắc chính đáng.** Bản cũ viết công thức (16) `X = (r, G)` rồi chỉ mô tả G bằng lời ("a variable-length list of lightpath genes"), không cho miền giá trị — trong khi `r` thì có miền đầy đủ `r_d ∈ {0,…,|R_d|−1}`.

**Đã trình bày rõ:** định nghĩa hình thức không gian gene, công thức (25)–(26) của bản mới:

```
G ∈ ⋃_{m≥0} A^m,     A = { (a, j, h) : a ∈ I, j ∈ J_a, h ∈ H_a }
I   = {0,…,|E^IP|−1}            chỉ số IP link
J_a = {0,…,|P_a|−1}             chỉ số đường quang ứng viên của link a
H_a = {∅}                                nếu a là link nội bộ PoP
    = {0,…,W−1} ∪ {null}         nếu không
```

Nói rõ ba điều mà bản cũ bỏ sót: `m` **không cố định** (repair thay đổi nó); `null` nghĩa là "không có ưu tiên, decoder tự chọn"; `∅` là giá trị riêng của lightpath nội bộ PoP, loại lightpath không đi qua sợi quang nào nên không có bước sóng để chọn.

---

## Trang 5 — phần repair / decode

### 7. (T) "'slot_hint': null thì decode thế nào?"

**Thắc mắc chính đáng.** Bản cũ chỉ nói "A missing hint means that the decoder must choose a slot" và để người đọc tự đoán quy tắc chọn.

**Đã trình bày rõ:** mục "Strict Make-Before-Break Spectrum Decoding" nay là **quy trình 4 bước đánh số tường minh**:

1. Link nội bộ PoP → slot `= ∅`, miễn mọi kiểm tra phổ, vẫn tiêu transceiver.
2. Ngược lại, tính `S_free` = tập slot trống **đồng thời trên mọi sợi** của đường quang trong trạng thái chiếm dụng chuyển tiếp. `S_free = ∅` → gene thất bại, tăng bộ đếm decode failure (decoder **không** tự đổi sang đường quang khác, vì làm vậy thì nghiệm đã decode không còn mô tả đúng chromosome).
3. Nếu `h ≠ null` **và** `h ∈ S_free` → lấy slot `h`.
4. Nếu `h = null`, **hoặc** `h ∉ S_free` (hint không dùng được), decoder chọn theo `least_fragmentation`, công thức (29):

```
s* = argmax_{s ∈ S_free}  Σ_{e ∈ F} |{ s' ∈ {s−1, s+1} : (e, s') đã bị chiếm }|
```
phá hoà bằng chỉ số slot nhỏ nhất.

Nói rõ: đây là heuristic tất định **chọn trong một tập vốn đã khả thi**, không nới lỏng ràng buộc nào và không tuyên bố tối ưu phân mảnh toàn cục. Hai trường hợp `null` và "hint không khả thi" được gộp cùng một nhánh, vì cả hai đều nghĩa là hint không mang thông tin dùng được.

### 8. (T) "removed baseline nghĩa là gì?"

**Thắc mắc do thuật ngữ chưa định nghĩa.** Bản cũ viết "it restores removed baseline genes" mà chưa bao giờ nói "removed baseline gene" là gì.

**Đã trình bày rõ:** trong mục repair, thứ tự ưu tiên bốn mức được đặt tên, và mức thứ ba được định nghĩa ngay tại chỗ:

> *"...then **incumbent genes absent from the chromosome**. We refer to the third category as **restoring a removed incumbent gene**: a lightpath that exists in `z⁰` but that the current chromosome no longer requests counts towards `R = Σq⁻`, and re-inserting it both cancels that removal and avoids a new addition."*

Đồng thời đổi từ "baseline" sang **"incumbent"** thống nhất trong cả bài, vì ở bài toán cuốn chiếu `z⁰` không còn là "baseline" cho sẵn mà là **nghiệm của epoch trước** — dùng lại chữ "baseline" sẽ gây hiểu nhầm đúng kiểu này.

### 9. (T) "Có chấp nhận gene lỗi trong quá trình tiến hóa không?"

**Thắc mắc chính đáng.** Bản cũ có trả lời nhưng nằm rải rác hai câu cuối một đoạn dài, dễ bỏ qua.

**Đã trình bày rõ:** tách thành một đoạn có tiêu đề in đậm riêng — ***"Infeasible candidates are retained, never promoted"***:

- **Có**, cá thể vi phạm ràng buộc **vẫn ở lại quần thể** và được xếp hạng bằng nhánh thứ hai của (32). Đây là **cố ý**: một cấu hình không khả thi thường chỉ cách một nghiệm tốt đúng một lần đổi đường, loại bỏ nó sẽ làm đứt không gian tìm kiếm.
- Cái nó **không** làm được: trở thành nghiệm đương nhiệm. Nghiệm đương nhiệm được giữ **ngoài quần thể** cùng allocation và báo cáo của nó, chỉ bị thay khi (32) cải thiện thực sự.
- Cơ chế bảo đảm: phần tử đầu của tuple hạng là `0` cho mọi nghiệm khả thi và `1` cho mọi nghiệm không khả thi, nên **không có lượng lợi thế mục tiêu nào** đủ để một nghiệm vi phạm vượt lên trên một nghiệm hợp lệ.

---

## Trang 6 — phần fitness

### 10. (L) "Tại sao lại là chia cho 80?"

**Reviewer đúng — đây là hằng số ma thuật.** Bản cũ viết "plus total capacity excess divided by 80" và chỉ nói thêm "a fixed scaling constant in the current code". Con số 80 không có xuất xứ nào trong mô hình; nó bằng đúng giá trị `C` của bộ thử nghiệm cũ, bị hard-code lại.

**Đã làm — nêu lý do tồn tại, cho dạng có nguyên tắc, và báo cáo trung thực giá trị đang dùng.** Công thức (33) của bản mới:

```
V(X) = Σ_c v_c(X)  +  Exc^cap(X)/σ_cap  +  Exc^tx(X)/σ_tx
```

Bài nêu ba điều:

1. **Vì sao cần số hạng này.** Đếm số ràng buộc bị vi phạm không tạo gradient: một router vượt trần transceiver 9 đơn vị xếp hạng y hệt một router vượt 1 đơn vị, nên chọn lọc không phân biệt được nghiệm gần sửa được với nghiệm vô vọng.
2. **Vì sao phải chia.** `Exc^cap` tính bằng Gbps còn các số hạng kia là số đếm nguyên; phải quy về cùng bậc độ lớn. **Lựa chọn có nguyên tắc là `σ_cap = B`** — dung lượng một lightpath — vì khi đó phần vượt được biểu diễn bằng *đơn vị lightpath tương đương*.
3. **Giá trị thực tế đang dùng**, nói thẳng: bản cài đặt đã phát hành dùng `σ_cap = 80` Gbps và `σ_tx = 10`.

Và nêu rõ giới hạn ảnh hưởng: các hằng số này **chỉ đổi thứ tự tương đối giữa các nghiệm không khả thi**; chúng không bao giờ cho một nghiệm không khả thi vượt một nghiệm khả thi, và **không sửa dung lượng `B`** mà bất kỳ ràng buộc nào dùng.

### 11. (L) "Tại sao lại không thể tốt hơn baseline. Vậy sao k lấy luôn baseline?"

**Lỗi diễn đạt của bản cũ, gây hiểu ngược.** Câu gốc:

> *"the returned incumbent therefore remains feasible and **cannot have more lightpaths than** the baseline"*

Ý định là "**không nhiều hơn**" (tức không tệ hơn). Reviewer đọc thành "không thể **tốt hơn** baseline", và câu hỏi tiếp theo — "vậy sao không lấy luôn baseline?" — là hệ quả logic hoàn toàn hợp lý của cách đọc đó. Lỗi nằm ở chỗ viết, không ở thuật toán.

**Đã làm:** viết lại thành một đoạn có tiêu đề ***"Incumbent monotonicity"*** và phát biểu theo chiều khẳng định, tránh hẳn cấu trúc "cannot have more than":

> *"...the configuration returned at the end of an epoch is feasible and is **never worse** than `z⁰`: it has at most as many lightpaths and, at equal count, at most as large a reconfiguration distance. **Returning `z⁰` itself is thus the floor of the method, not its outcome**; the measured gains in Section VII are precisely the margin by which the search improves on that floor."*

Câu in đậm thứ hai trả lời trực tiếp "sao không lấy luôn baseline": lấy luôn `z⁰` chính là *cận dưới* của phương pháp — và bảng kết quả cho thấy khoảng cách thực tế so với cận đó (`y⁰` chặn 54,84 %, GA chặn 5,17 %).

---

## Trang 7 — cấu trúc

### 12. (L) "Phải giới thiệu tổng quan khung GA trước khi đi vào từng phần chi tiết !!!"

**Lỗi cấu trúc.** Bản cũ vào thẳng `\subsection{Input Data and Chromosome Representation}` sau hai đoạn mở đầu ngắn, rồi mới đến Algorithm 1 ở tận cuối section — người đọc phải ráp lại bức tranh tổng thể từ các mảnh chi tiết.

**Đã làm:** thêm `\subsection{Framework Overview}` làm **mục đầu tiên** của Section V, trước mọi chi tiết. Nó mô tả **hai vòng lặp lồng nhau**:

- **Vòng ngoài** đi qua các epoch, 6 bước: lấy tập request đang sống → gán peering tham lam → lắp instance (demand + `z⁰` + `ρ_n`) → chạy GA → biến allocation thành cấu hình đóng băng và thành `z⁰` của epoch sau → mô phỏng khoảng `[t_n, t_{n+1})`.
- **Vòng trong** là GA theo thế hệ, mỗi chromosome đi qua cùng một pipeline 4 giai đoạn: **repair → decode → validate → rank**.

Và nêu trước **ba tính chất** chi phối toàn bộ phần còn lại: genotype lưu *lựa chọn* chứ không phải cấu hình vật lý (nên nghiệm vật lý chỉ tồn tại sau decode); validator **không bao giờ sửa**, nên một thứ hạng luôn mô tả đúng chromosome sinh ra nó; nghiệm đương nhiệm giữ **ngoài** quần thể nên không bao giờ mất.

Bổ sung **Algorithm 1 (vòng ngoài)** đặt ngay trong mục tổng quan, song song với **Algorithm 2 (vòng trong)** ở cuối section — người đọc thấy khung trước, chi tiết sau.

---

## Tổng kết

| # | Trang | Phân loại | Nội dung | Xử lý |
|---|---|---|---|---|
| 1 | 1 | L | Abstract còn của bản SA | Viết lại hoàn toàn |
| 2 | 1 | L | Tiêu đề sai WDM/EON; tác giả | Đổi tiêu đề; bỏ 2 tác giả |
| 3 | 1 | L | Intro giới thiệu bài ILP | Viết lại + 5 đóng góp |
| 4 | 4 | T | `q⁺` không bao giờ bị ép lên 1? | **Lemma 1** + miền giá trị tường minh |
| 5 | 4 | L | (14) bỏ qua đường cũ khi MBB | **Proposition 1** + công thức mạnh hơn + nói rõ giả thiết |
| 6 | 4 | T | `G` chưa được định nghĩa | Định nghĩa hình thức không gian gene |
| 7 | 5 | T | `slot_hint: null` decode thế nào | Quy trình 4 bước đánh số + công thức (29) |
| 8 | 5 | T | "removed baseline" nghĩa là gì | Định nghĩa tại chỗ + đổi "baseline" → "incumbent" |
| 9 | 5 | T | Có chấp nhận gene lỗi không | Đoạn riêng: giữ lại, không bao giờ đề bạt |
| 10 | 6 | L | Hằng số ma thuật 80 | Dạng có nguyên tắc `σ_cap = B` + báo cáo giá trị thật |
| 11 | 6 | L | "không thể tốt hơn baseline" | Viết lại theo chiều khẳng định: `z⁰` là **cận dưới** |
| 12 | 7 | L | Thiếu tổng quan khung GA | Mục "Framework Overview" + Algorithm 1 |

**Bài học rút ra, áp dụng cho mọi bản thảo sau:**

1. Khi đổi phương pháp (SA → GA → GA động), **abstract, tiêu đề và intro phải sửa trước tiên**, không để sau cùng. Ba lỗi đầu đều cùng một gốc.
2. **Mọi ký hiệu xuất hiện trong công thức phải có miền giá trị tường minh** ngay tại chỗ (`G`, `q⁺`, `q⁻`).
3. **Không để hằng số ma thuật.** Nếu buộc phải có, nói rõ nó làm gì, dạng có nguyên tắc là gì, và giá trị thật đang dùng là bao nhiêu.
4. Tránh cấu trúc phủ định dễ đọc ngược ("cannot have more than"); viết theo chiều khẳng định.
5. **Tổng quan trước, chi tiết sau** — mọi section thuật toán phải mở bằng một mục khung.
6. Nêu **giả thiết mô hình** một cách tường minh (chuyển mạch nguyên tử, MBB chỉ trên phổ), thay vì để ngầm và chờ reviewer phát hiện.

---

*Số hiệu công thức trích ở trên theo cách đánh số của bản thảo mới `paper_GA_dynamic.docx`; số hiệu (14) ở mục 5 là của bản cũ, theo đúng bản PDF mà reviewer đã chú thích.*
