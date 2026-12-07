"""Slide §8–§9: vòng ngoài cuốn chiếu, và mô phỏng chấp nhận giữa hai mốc."""

from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from slide_kit import (
    AMBER, BLOCK, GA, GREEDY, INK, MUTED, OK, PANEL, SA, TEAL, WHITE, Y0,
    BODY_Y, CW, M,
    bullets, callout, card, chevrons, code, numbered_steps, para, rect, stat,
    table, textbox,
)

ACC = RGBColor(0x8A, 0xB6, 0xFF)
GRN = RGBColor(0x6E, 0xE7, 0xB7)
RED = RGBColor(0xFC, 0xA5, 0xA5)
AMB = RGBColor(0xFC, 0xD3, 0x4D)
SOFT_RED = RGBColor(0xFE, 0xEC, 0xEC)
SOFT_AMB = RGBColor(0xFE, 0xF6, 0xE7)
SOFT_GRN = RGBColor(0xEA, 0xFA, 0xF2)


def build(d):
    # ══════════════════════════════════════════════════════════ 06 · §8
    d.section(6, "Vòng ngoài — cuốn chiếu qua 12 mốc",
              "Chỗ 12 bài toán nối vào nhau, và chỗ dễ sai nhất của cả dự án.",
              ["Nối chuỗi z⁰: phải lấy cấu hình ĐÃ GIẢI MÃ, không lấy nhiễm sắc thể",
               "Ngân sách ρ tỉ lệ với kích thước cấu hình, mốc đầu không giới hạn",
               "Khi GA thất bại: hold · relax · abort"],
              accent=GREEDY)
    d.notes(d.prs.slides[-1], "Mở phần 6.",
            ["Báo trước: slide thứ hai của phần này là slide quan trọng nhất cả bài."],
            "Một vòng lặp làm gì.")

    # ── slide: một vòng lặp
    s = d.page("CUỐN CHIẾU", "Một vòng lặp của mốc n")
    y = BODY_Y
    code(s, M, y, CW, 3.3, [
        "previous = (chưa có gì)",
        "",
        "với mỗi mốc n = 0 … 11:",
        "",
        "   ┌─ nếu đây là mốc ĐẦU TIÊN ─────────────────────────────┐",
        "   │    z⁰ = y⁰  (cấu hình gốc, 175 lightpath)             │",
        "   │    ρ  = KHÔNG GIỚI HẠN                                │",
        "   └───────────────────────────────────────────────────────┘",
        "   ┌─ nếu KHÔNG ───────────────────────────────────────────┐",
        "   │    z⁰ = cấu hình VẬT LÝ của mốc trước   ◄── MẤU CHỐT  │",
        "   │    ρ  = ⌈ r × (số lightpath mốc trước) ⌉              │",
        "   │    hạt giống warm start = nghiệm mốc trước            │",
        "   │    churn = tỉ lệ thay mới demand                      │",
        "   └───────────────────────────────────────────────────────┘",
        "",
        "   chạy GA",
        "   nếu GA không tìm được nghiệm khả thi → hold / relax / abort",
        "   previous = kết quả",
    ], size=11.0, accents={9: AMB})
    callout(s, M, y + 3.48, CW,
            "Mốc đầu tiên được ưu đãi: nó phải đi từ y⁰ (175 lightpath, cấu hình gốc cho "
            "mức tải nhẹ hơn nhiều) lên cấu hình chở được ~5,4 Tbps.",
            accent=TEAL, h=0.56)
    d.notes(s,
            "Khung của phần 6; bốn slide sau mổ từng dòng.",
            ["Đọc hai nhánh: mốc đầu và các mốc sau.",
             "Dừng ở dòng có MẤU CHỐT — slide sau dành trọn cho nó.",
             "Nói nhanh về ba dòng còn lại: ρ, warm start, churn — mỗi cái một slide."],
            "Dòng MẤU CHỐT đó: lấy gì làm z⁰ cho mốc sau?")

    # ── slide: nối chuỗi
    s = d.page("CUỐN CHIẾU", "Nối chuỗi z⁰ — điểm dễ sai nhất của cả dự án")
    y = BODY_Y
    callout(s, M, y, CW,
            "“GA giải xong mốc n, lấy gì làm trạng thái ban đầu cho mốc n+1?” "
            "Câu trả lời trực giác là “lấy nghiệm tốt nhất”, tức NHIỄM SẮC THỂ. Và nó SAI.",
            accent=BLOCK, h=0.58, fill=SOFT_RED)
    y += 0.78
    code(s, M, y, CW * 0.52, 0.9, [
        "z0 = nhiễm_sắc_thể_tốt_nhất.lightpaths     ✗ SAI",
        "",
        "z0 = cấu_hình_đã_decode.allocations        ✓ ĐÚNG",
    ], size=11.5, accents={0: RED, 2: GRN})
    bullets(s, M + CW * 0.56, y - 0.06, CW * 0.44, 1.3, [
        "Repair TỰ DO tạo gene với bước sóng None để decoder tự đặt.",
        ("Sau decode, gene đó VẪN trở thành lightpath thật.", 0, True),
        "Nhưng trong nhiễm sắc thể nó vẫn mang None.",
    ], size=11.5, space_after=4)
    y += 1.15
    code(s, M, y, CW * 0.52, 2.35, [
        "Hàm lấy chữ ký của z⁰ CHỈ giữ gene có bước sóng:",
        "",
        "   if g.slot_hint is not None:     ← lọc ở đây",
        "",
        "⇒ gene bước sóng = None biến mất khỏi z⁰",
        "        │",
        "        ▼  q⁻ (số lightpath gỡ) đếm THIẾU",
        "        ▼  ngân sách ρ tiêu THIẾU",
        "        ▼  |L⁽ⁿ⁻¹⁾| SAI  →  ρ của mốc sau SAI",
        "        ▼  lỗi lan dồn qua cả 11 mốc",
    ], size=11.0, accents={2: AMB, 9: RED})
    bx = M + CW * 0.56
    callout(s, bx, y, CW * 0.44,
            "Và KHÔNG CÓ GÌ BÁO LỖI. Chương trình chạy bình thường, chỉ ra con số khác.",
            accent=BLOCK, h=0.62, fill=SOFT_RED)
    callout(s, bx, y + 0.78, CW * 0.44,
            "Cấu hình đã decode là cấu hình VẬT LÝ THỰC SỰ TỒN TẠI sau mốc n: mọi lightpath "
            "đều có bước sóng cụ thể. Đó chính là trạng thái mà mạng thật sẽ ở sau khi "
            "áp dụng cấu hình — nên nó là z⁰ đúng.",
            accent=OK, h=1.15, fill=SOFT_GRN)
    callout(s, bx, y + 2.08, CW * 0.44,
            "Dựng cố ý một nghiệm chứa gene None, rồi khẳng định số lightpath trong z⁰ "
            "mốc sau ĐÚNG BẰNG số lightpath mốc trước báo cáo.",
            accent=GA, bold_prefix="Test giá trị nhất của bộ rolling.  ", h=1.05)
    d.notes(s,
            "Slide quan trọng nhất của cả bài. Đi chậm.",
            ["Bắt đầu bằng câu hỏi, để người nghe tự trả lời sai trước.",
             "Chỉ vào dòng lọc «is not None» — đó là nguyên nhân gốc.",
             "Đọc chuỗi hậu quả theo mũi tên xuống, từng dòng một.",
             "Nhấn dòng «không có gì báo lỗi» — đây là loại lỗi nguy hiểm nhất.",
             "Kết bằng test: một khẳng định duy nhất bắt được lỗi ở MỌI ranh giới mốc."],
            "Ngoài lightpath, việc nối chuỗi còn mang theo đường đang chạy của từng demand.")

    # ── slide: rho
    s = d.page("CUỐN CHIẾU", "Ngân sách ρ — và vì sao mốc đầu phải được ưu đãi")
    y = BODY_Y
    code(s, M, y, CW * 0.50, 0.85, [
        "ρ  =  ⌈ r × (số lightpath hiện có) ⌉",
        "",
        "với |L| ≈ 275 và r = 0,15   ⇒   ρ ≈ 42",
    ], size=12.0, accents={2: GRN})
    bullets(s, M + CW * 0.54, y - 0.06, CW * 0.46, 1.1, [
        "ρ giới hạn số lightpath THÊM cộng số lightpath GỠ trong một lần tái cấu hình.",
        "Nó mô hình hoá thực tế: mỗi thao tác trên thiết bị thật tốn thời gian và có rủi ro.",
    ], size=11.5, space_after=4)
    y += 1.05
    numbered_steps(s, M, y, CW, [
        ("ρ tỉ lệ với kích thước cấu hình",
         "không phải hằng số như bản cũ — mạng càng lớn, mỗi lần đổi càng nhiều"),
        ("ρ vô hạn mã hoá bằng 10⁹",
         "không dùng float(\"inf\") vì code ép kiểu int ⇒ tràn số"),
        ("Mốc đầu PHẢI không giới hạn",
         "ρ hữu hạn làm mốc 0 bất khả thi ngay và đầu độc mọi mốc sau"),
        ("Hệ quả: mốc 0 bị loại khỏi mọi bảng",
         "và phải loại cho CẢ BỐN phương pháp"),
    ], cols=2, box_h=0.88, accent=GREEDY)
    y += 2.10
    callout(s, M, y, CW,
            "Bản đầu tiên chỉ loại mốc 0 cho GA. Kết quả: GA chỉ phải chở 375 Gbps·giờ "
            "còn đối chứng phải chở 461. Con số của GA đẹp hơn — vì nó được đo trên "
            "BÀI TOÁN NHẸ HƠN. Sau khi sửa, cả bốn cùng chào 125 150 Gbps·giờ.",
            accent=BLOCK, bold_prefix="Lỗi công bằng đã sửa.  ", h=0.72, fill=SOFT_RED)
    callout(s, M, y + 0.88, CW,
            "Đây là loại lỗi KHÔNG TEST NÀO BẮT ĐƯỢC — chỉ đọc lại định nghĩa đại lượng mới thấy.",
            accent=MUTED, icon="!", h=0.48, fill=PANEL)
    d.notes(s,
            "Giải thích ρ, và kể một lỗi phương pháp luận đáng nhớ.",
            ["Công thức ρ: nhấn «tỉ lệ», không phải hằng số.",
             "Bốn ô: ô thứ hai là chi tiết kỹ thuật vui, ô thứ ba là lý do thật.",
             "Hộp đỏ: kể như một câu chuyện — chúng tôi suýt công bố một con số đẹp giả tạo.",
             "Nếu được hỏi «làm sao phát hiện»: so lại tổng lưu lượng chào của bốn phương pháp."],
            "Mốc sau còn thừa hưởng gì nữa? Nghiệm của mốc trước.")

    # ── slide: warm start
    s = d.page("CUỐN CHIẾU", "Warm start — tái dùng nghiệm mốc trước")
    y = BODY_Y
    callout(s, M, y, CW,
            "Khoảng 80 % demand sống ở tₙ₊₁ đã sống ở tₙ ⇒ nghiệm mốc trước là điểm xuất phát "
            "rất tốt. NHƯNG không chép thẳng được: tập demand đã đổi, nên vector định tuyến "
            "có độ dài khác và chỉ số mang ý nghĩa khác.",
            accent=GA, h=0.72)
    y += 0.92
    code(s, M, y, CW * 0.54, 1.5, [
        "   MỐC n                          MỐC n+1",
        "",
        "   demand A ──► đường [0,3,7]  ──► demand A vẫn còn",
        "   demand B ──► đường [2,5]    ──► demand B vẫn còn",
        "   demand C ──► đường [1,9,4]  ──X  ĐÃ RỜI    → bỏ",
        "                                ?  demand D MỚI → đường ngắn nhất",
    ], size=10.5, accents={4: RED, 5: AMB})
    code(s, M + CW * 0.58, y, CW * 0.42, 1.5, [
        "Với demand CÒN SỐNG:",
        "",
        "① đường cũ VẪN còn trong 10 ứng viên",
        "   → dùng đúng chỉ số đó",
        "",
        "② đường cũ KHÔNG còn",
        "   → chọn ứng viên GIỐNG NHẤT",
    ], size=10.5, accents={0: ACC})
    y += 1.75
    table(s, M, y, CW * 0.54, [
        ["Thứ tự chọn ứng viên giống nhất", "Vì sao"],
        ["(a) trùng nhiều chặng nhất (Jaccard)", "giữ lại phần lớn quyết định cũ"],
        ["(b) số chặng gần nhất", "giữ chi phí trễ tương đương"],
        ["(c) chỉ số nhỏ nhất", "để kết quả TẤT ĐỊNH"],
    ], [3.6, 3.0], font=10.5, row_h=0.34)
    callout(s, M + CW * 0.58, y - 0.04, CW * 0.42,
            "Hạt giống được đưa vào quần thể SAU KHI repair — repair sẽ cắt bỏ lightpath "
            "thừa của demand đã rời — và được khử trùng lặp.",
            accent=TEAL, h=0.82)
    y += 1.52
    callout(s, M, y, CW,
            "Khi KHÔNG có hạt giống, hàm trả về TRƯỚC KHI chạm vào bộ sinh ngẫu nhiên. "
            "Nhờ vậy đường chạy mặc định rút đúng dãy ngẫu nhiên như trước khi có tính năng này. "
            "Một lần rút thừa thôi là mọi quyết định sau đó lệch hết.",
            accent=AMBER, bold_prefix="Chi tiết nhỏ nhưng là cả lập luận đồng nhất.  ",
            h=0.76, fill=SOFT_AMB)
    d.notes(s,
            "Giải thích warm start và một kỷ luật kỹ thuật đi kèm.",
            ["Nối lại với bảng churn ở phần 2: 80 % sống sót.",
             "Sơ đồ trái: ba tình huống — còn, đã rời, mới đến.",
             "Bảng tiêu chí: nhấn tiêu chí (c) — tất định là yêu cầu bắt buộc để tái lập kết quả.",
             "Hộp vàng cuối: có test so sánh trạng thái bộ sinh ngẫu nhiên để chứng minh."],
            "Nếu GA không tìm được nghiệm khả thi thì sao?")

    # ── slide: hold/relax/abort
    s = d.page("CUỐN CHIẾU", "Khi GA thất bại: hold · relax · abort")
    y = BODY_Y
    table(s, M, y, CW * 0.52, [
        ["Chính sách", "Làm gì"],
        ["hold  (mặc định)", "GIỮ NGUYÊN cấu hình cũ — không đổi gì"],
        ["relax", "nới ρ rồi thử lại; nới hết mức vẫn hỏng ⇒ rơi về hold"],
        ["abort", "dừng cả chuỗi"],
    ], [2.0, 4.3], font=11.0, row_h=0.42, bold_rows=(1,))
    callout(s, M + CW * 0.56, y - 0.04, CW * 0.44,
            "Mọi gene của z⁰ mang bước sóng CHÍNH XÁC ⇒ decoder tái dùng toàn bộ ⇒ "
            "q⁺ = q⁻ = 0, không vi phạm ρ, không vi phạm MBB.",
            accent=OK, bold_prefix="hold an toàn về mặt vật lý.  ", h=1.00,
            fill=SOFT_GRN)
    y += 1.72
    callout(s, M, y, CW,
            "Vi phạm duy nhất còn lại có thể là DUNG LƯỢNG — đúng nghĩa vật lý “không kịp "
            "tái cấu hình nên một phần lưu lượng không chở được” — và bộ mô phỏng biến nó "
            "thành blocking. Chuỗi tiếp tục từ một cấu hình ĐÃ TỪNG ĐƯỢC HIỆN THỰC HOÁ.",
            accent=GA, h=0.70)
    y += 0.86
    callout(s, M, y, CW,
            "Ban đầu CẢ nhánh abort LẪN nhánh hold đều kiểm tra tên chính sách. Khi relax "
            "thất bại, nghiệm rơi xuyên qua cả hai và chuỗi tiếp tục từ một cấu hình "
            "CHƯA BAO GIỜ được hiện thực hoá — báo cáo ghi “đã giải” nhưng “không khả thi”. "
            "Sửa bằng cách làm nhánh hold VÔ ĐIỀU KIỆN.",
            accent=BLOCK, bold_prefix="Lỗi đã sửa.  ", h=0.82, fill=SOFT_RED)
    y += 0.98
    callout(s, M, y, CW,
            "Một chuỗi có vài mốc held KHÔNG CÒN thực sự là “ρ = 0,15·|L|” mà là "
            "“ρ = 0,15·|L| ở những chỗ đạt được”. Nếu siết r quá chặt, số lightpath nhìn "
            "có vẻ đẹp đơn giản vì GA đã BỎ CUỘC ở vài mốc. Vì vậy mọi bảng tổng hợp "
            "đều báo số mốc held.",
            accent=AMBER, bold_prefix="Cảnh báo khi đọc kết quả.  ", h=0.86,
            fill=SOFT_AMB)
    d.notes(s,
            "Cơ chế dự phòng, một lỗi đã sửa, và một cảnh báo khi đọc bảng kết quả.",
            ["Ba chính sách: nhấn hold là mặc định và là nhánh cuối cùng, vô điều kiện.",
             "Lỗi đã sửa: đọc nguyên văn comment trong code nếu người nghe là kỹ sư.",
             "Hộp vàng cuối là thứ cần nhớ khi xem bảng kết quả — "
             "SA có ít lightpath nhất vì nó held 11/11 mốc, tức đã bỏ cuộc."],
            "Xong vòng ngoài. Còn lại: đo lường giữa hai mốc.")

    # ══════════════════════════════════════════════════════════ 07 · §9
    d.section(7, "Giữa hai mốc — mô phỏng chấp nhận",
              "Phần này KHÔNG tối ưu gì cả. Nó chỉ đo xem cấu hình vừa chọn "
              "sống sót thế nào trong 2 giờ tiếp theo.",
              ["Mỗi phương pháp chỉ sinh ra cấu hình; phần đo dùng CHUNG một đoạn mã",
               "Sáu lý do chặn, tách riêng, không gộp",
               "Blocking đo bằng Gbps·giờ và bảo toàn theo cấu trúc"],
              accent=BLOCK)
    d.notes(d.prs.slides[-1], "Mở phần 7 — phần cuối.",
            ["Nhấn ngay: đây là thước đo, không phải thuật toán."],
            "Cấu hình đóng băng trông như thế nào.")

    # ── slide: frozen config
    s = d.page("MÔ PHỎNG", "Cấu hình đóng băng — dung lượng cố định, tải thì không")
    y = BODY_Y
    code(s, M, y, CW * 0.54, 2.4, [
        "CẤU HÌNH ĐÓNG BĂNG  (không đổi suốt 2 giờ)",
        "┌──────────────────────────────────────────┐",
        "│  arc[ 3] :  3 lightpath →  150 Gbps      │",
        "│  arc[16] : 12 lightpath →  600 Gbps      │",
        "│  arc[55] : 29 lightpath → 1450 Gbps      │",
        "│  ...                                     │",
        "└──────────────────────────────────────────┘",
        "         │",
        "         │   tải thì THAY ĐỔI liên tục",
        "         ▼",
        "┌──────────────────────────────────────────┐",
        "│  arc[55] đang tải 1412 / 1450 Gbps       │",
        "│          còn trống 38 Gbps               │",
        "└──────────────────────────────────────────┘",
    ], size=10.5, accents={0: ACC, 8: AMB})
    bx = M + CW * 0.58
    callout(s, bx, y - 0.04, CW * 0.42,
            "Mỗi phương pháp chỉ có MỘT việc: sinh ra cấu hình đóng băng + định tuyến "
            "tại mỗi tₙ.",
            accent=GA, h=0.80)
    callout(s, bx, y + 0.92, CW * 0.42,
            "Toàn bộ phần đo dùng CHUNG MỘT ĐOẠN MÃ cho cả bốn phương pháp. Đây là điều kiện "
            "tiên quyết để bốn đường trên cùng một trục có thể so với nhau.",
            accent=OK, h=1.05, fill=SOFT_GRN)
    bullets(s, bx, y + 2.15, CW * 0.42, 1.0, [
        "Bốn phương pháp: GA · SA · tham lam tăng dần · y⁰ đóng băng.",
        "Khác nhau ở cách sinh cấu hình, giống nhau ở cách đo.",
    ], size=11.0, space_after=4)
    d.notes(s,
            "Làm rõ ranh giới giữa «thuật toán» và «thước đo».",
            ["Khối mã: hai hộp, hộp trên đóng băng, hộp dưới thay đổi.",
             "Nhấn con số 38 Gbps headroom — nối lại với slide biên an toàn.",
             "Hộp xanh lá: đây là lý do kết quả so sánh được. Nếu mỗi phương pháp tự đo "
             "theo cách riêng thì bốn đường không nằm trên cùng một trục."],
            "Một request đến thì chuyện gì xảy ra?")

    # ── slide: một request đến
    s = d.page("MÔ PHỎNG", "Một request đến — đường đi qua ba cửa")
    y = BODY_Y
    code(s, M, y, CW * 0.62, 4.25, [
        "request mới: 18 Gbps, từ ip_3 tới ip_4",
        "     │",
        "     ▼",
        "┌─ là hypergiant? ──────────────────────────────────┐",
        "│  CÓ  → chọn điểm peering                          │",
        "│        thất bại → CHẶN  (lý do: peering)          │",
        "└───────────────────────────────────────────────────┘",
        "     │",
        "     ▼",
        "┌─ có đường ứng viên cho (nguồn, đích)? ────────────┐",
        "│  KHÔNG → CHẶN  (lý do: unroutable)                │",
        "│          và HOÀN LẠI chỗ peering đã đặt tạm       │",
        "└───────────────────────────────────────────────────┘",
        "     │",
        "     ▼",
        "┌─ thử LẦN LƯỢT 10 đường ứng viên ──────────────────┐",
        "│                                                   │",
        "│  đường[0]: arc 13 còn  5 / cần 18   ✗             │",
        "│  đường[1]: arc 14 còn 80 ✓                        │",
        "│            arc 69 còn 62 ✓                        │",
        "│            arc 55 còn 41 ✓   MỌI chặng đủ → NHẬN  │",
        "│                                                   │",
        "│  hết 10 đường → CHẶN (capacity) + HOÀN LẠI peering│",
        "└───────────────────────────────────────────────────┘",
    ], size=9.5, accents={17: RED, 20: GRN})
    bx = M + CW * 0.66
    tf = textbox(s, bx, y - 0.04, CW * 0.34, 0.3)
    para(tf, "Ba chi tiết dễ bỏ sót", size=13, bold=True, color=INK, first=True,
         space_after=6)
    card(s, bx, y + 0.32, CW * 0.34, 0.95, "Kiểm MỌI chặng",
         "không phải chặng tệ nhất. Đường 4 chặng chỉ được nhận nếu cả 4 đều đủ chỗ.",
         accent=GA, title_size=12.0, body_size=10.5)
    card(s, bx, y + 1.40, CW * 0.34, 1.15, "Không để lại dấu vết",
         "chỗ peering đặt tạm được HOÀN LẠI. Không có bước này, peering rò rỉ dần "
         "theo thời gian và kết quả sai dồn.",
         accent=AMBER, title_size=12.0, body_size=10.5)
    card(s, bx, y + 2.68, CW * 0.34, 1.15, "Không thử lại",
         "trước lần tối ưu kế tiếp. Nếu cho thử lại liên tục thì kết quả phụ thuộc "
         "TẦN SUẤT THỬ, không còn là tính chất của cấu hình.",
         accent=BLOCK, title_size=12.0, body_size=10.5)
    d.notes(s,
            "Mô tả chính xác luật chấp nhận — đây là chỗ sinh ra mọi con số blocking.",
            ["Đi theo ba cửa từ trên xuống.",
             "Nhấn ở cửa thứ ba: thử LẦN LƯỢT, mỗi đường kiểm MỌI chặng.",
             "Ba thẻ phải: ba quyết định thiết kế, thẻ thứ ba là quan trọng nhất về mặt "
             "phương pháp — không thử lại, nếu không kết quả phụ thuộc tần suất thử.",
             "Khi request RỜI: trả lại băng thông và chỗ peering; nếu nó đã bị chặn thì "
             "việc rời là vô tác dụng."],
            "Chặn vì lý do gì — và vì sao phải tách riêng.")

    # ── slide: sáu lý do chặn
    s = d.page("MÔ PHỎNG", "Sáu lý do chặn — tách riêng, không gộp")
    y = BODY_Y
    table(s, M, y, CW, [
        ["Lý do", "Nghĩa"],
        ["capacity", "IP link đã kín trong giới hạn lightpath đang có"],
        ["peering", "điểm kết nối của hypergiant hết băng thông hoặc transceiver"],
        ["transceiver", "router hết bộ thu phát"],
        ["wavelength", "không còn bước sóng chung trên đường quang"],
        ["unroutable", "không có đường ứng viên cho cặp (nguồn, đích)"],
        ["drop_at_reopt", "bị loại ngay tại mốc tối ưu — chốt an toàn, chỉ kích hoạt nếu GA trả nghiệm bất khả thi"],
    ], [2.4, 9.7], font=11.5, row_h=0.42,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    y += 3.05
    callout(s, M, y, CW,
            "Phương pháp THAM LAM không bao giờ tháo lightpath, nên nó bò dần lên TRẦN "
            "TRANSCEIVER và bắt đầu chặn vì lý do đó. Gộp vào capacity sẽ che mất hiện tượng "
            "này — đó là một KẾT QUẢ hợp lệ và thú vị, không phải nhiễu.",
            accent=GREEDY, bold_prefix="Vì sao phải tách.  ", h=0.72)
    callout(s, M, y + 0.88, CW,
            "Mỗi request bị chặn được ghi một dòng trong blocks.csv kèm lý do, "
            "nên có thể dựng biểu đồ phân rã nguyên nhân theo thời gian.",
            accent=MUTED, icon="→", h=0.52, fill=PANEL)
    d.notes(s,
            "Giải thích một quyết định ghi log tưởng nhỏ nhưng tạo ra một kết quả nghiên cứu.",
            ["Đọc sáu lý do, dừng ở transceiver và wavelength.",
             "Hộp cam: đây là lập luận chính — nếu gộp, ta mất một phát hiện.",
             "drop_at_reopt gần như không bao giờ xảy ra; nó là chốt an toàn."],
            "Cuối cùng: blocking được đo thế nào.")

    # ── slide: đo blocking
    s = d.page("MÔ PHỎNG", "Đo blocking bằng Gbps · giờ, không bằng số request")
    y = BODY_Y
    code(s, M, y, CW * 0.56, 2.0, [
        "băng thông",
        "   ▲",
        "   │      ┌────────┐",
        "   │ ─────┘        └────────────     ◄── chào  (offered)",
        "   │ ▓▓▓▓▓▓▓▓▓▓░░░░▓▓▓▓▓▓▓▓▓▓▓▓",
        "   │ ─────┐        ┌────────────     ◄── chở   (carried)",
        "   │      └────────┘",
        "   └──────────────────────────────►  thời gian",
        "     t=126         t=130      t=134",
        "",
        "   phần ░░░ = BỊ CHẶN   (DIỆN TÍCH, không phải số đếm)",
    ], size=10.5, accents={3: ACC, 5: GRN, 10: RED})
    bx = M + CW * 0.60
    code(s, bx, y - 0.04, CW * 0.40, 1.25, [
        "chào[n] = Σ b × (thời gian sống trong cửa sổ)",
        "chở[n]  = Σ b × (thời gian GIỮ ĐƯỢC đường)",
        "",
        "chặn[n] = chào[n] − chở[n]   ← theo CẤU TRÚC",
    ], size=10.0, accents={3: AMB})
    callout(s, bx, y + 1.40, CW * 0.40,
            "Một request bị chặn ở cửa sổ này VẪN CÒN SỐNG ở mốc sau và sẽ được định tuyến "
            "khi đó. Nên SỐ REQUEST bị chặn không bảo toàn, còn LƯU LƯỢNG bị chặn thì có.",
            accent=BLOCK, bold_prefix="Vì sao tích phân theo thời gian.  ", h=1.30,
            fill=SOFT_RED)
    y += 2.25
    tf = textbox(s, M, y, CW * 0.56, 0.3)
    para(tf, "Ba bất biến được test", size=13, bold=True, color=INK, first=True,
         space_after=6)
    bullets(s, M, y + 0.32, CW * 0.56, 1.5, [
        "chào == chở + chặn tới sai số 10⁻⁶, ở MỌI cửa sổ và trên tổng.",
        "Nhận-rồi-rời khôi phục CHÍNH XÁC mọi trạng thái về như trước.",
        ("Số lightpath BẤT BIẾN qua cả cửa sổ — nếu vỡ thì khái niệm “đóng băng” mất nghĩa.", 0, True),
    ], size=11.5, space_after=5)
    callout(s, bx, y + 0.60, CW * 0.40,
            "Đơn vị: Gbps × đơn-vị-thời-gian (1 đơn vị = 15 phút). "
            "Biểu đồ nhân 0,25 để ra Gbps·giờ.",
            accent=TEAL, h=0.70)
    d.notes(s,
            "Định nghĩa thước đo và chứng minh nó đáng tin.",
            ["Hình tích phân: phần gạch chéo là diện tích, không phải số đếm.",
             "Lập luận then chốt ở hộp đỏ: số request không bảo toàn vì request bị chặn "
             "vẫn còn sống sang mốc sau.",
             "Ba bất biến: nói rằng chúng được kiểm tự động trong mọi lần chạy, "
             "không phải kiểm tay."],
            "Tổng kết.")

    # ══════════════════════════════════════════════════════════ kết
    s = d.page("TỔNG KẾT", "Bảy điều cần mang về")
    y = BODY_Y
    numbered_steps(s, M, y, CW, [
        ("Bài toán đổi bản chất, không chỉ đổi quy mô",
         "z⁰ là nghiệm mốc trước ⇒ 12 bài toán là MỘT chuỗi"),
        ("Đóng băng dung lượng, không đóng băng tải",
         "demand mới vẫn đi được nếu còn headroom hoặc đường thay thế"),
        ("Nhiễm sắc thể lưu lựa chọn, không lưu cấu hình",
         "mạng thật chỉ tồn tại sau khi decode"),
        ("Nối chuỗi phải lấy cấu hình ĐÃ GIẢI MÃ",
         "lấy nhiễm sắc thể ⇒ lỗi lan qua 11 mốc, không báo gì"),
        ("Cực tiểu CHÍNH XÁC số lightpath là sai",
         "cần biên an toàn s để chừa chỗ cho request chưa tồn tại"),
        ("Khả thi trước, mục tiêu sau",
         "không lợi thế mục tiêu nào vượt được một vi phạm"),
        ("Luôn đọc cột held và luôn chạy nhiều hạt",
         "ít lightpath có thể chỉ có nghĩa là thuật toán đã bỏ cuộc"),
    ], cols=2, box_h=0.80, accent=GA)
    callout(s, M, y + 3.78, CW,
            "Chi tiết đầy đủ, kèm mọi con số và mọi lỗi đã sửa: "
            "GA_DEMAND_DONG_CHI_TIET.md  (phần 3 – 9)",
            accent=MUTED, icon="▸", h=0.50, fill=PANEL)
    d.notes(s,
            "Đóng bài bằng bảy câu, mỗi câu ứng với một phần đã trình bày.",
            ["Đọc chậm từng ô, không giải thích lại.",
             "Nếu còn thời gian, dừng ở ô 4 và ô 5 — đó là hai đóng góp thật của phần động.",
             "Chỉ tới tài liệu đầy đủ cho người muốn đọc tiếp."],
            "Mời câu hỏi.")
