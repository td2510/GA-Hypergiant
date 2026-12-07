"""Slide §3–§4: vì sao động khác tĩnh, và dữ liệu đầu vào bằng số thật."""

from pptx.enum.text import PP_ALIGN

from slide_kit import (
    AMBER, BLOCK, BODY, GA, GREEDY, INK, LINE, MONO, MUTED, NAVY2, OK, PANEL,
    PAPER, SA, TEAL, WHITE, Y0,
    BODY_Y, CW, M, W,
    bullets, callout, card, chevrons, code, legend, numbered_steps, para,
    picture, rect, runs, stat, table, textbox,
)


def build(d):
    # ══════════════════════════════════════════════════════════ trang bìa
    d.title_slide(
        "GA cho bài toán\ndemand động",
        "Từ mô hình bài toán tới triển khai: dữ liệu, nhiễm sắc thể,\n"
        "vòng lặp GA, cuốn chiếu và đo lưu lượng bị chặn",
        [("Mốc tái tối ưu trên 24 giờ", "12", GA),
         ("Request đang sống mỗi mốc", "~390", TEAL),
         ("IP link vô hướng", "70", OK)],
        "Phần 3 – 9 của tài liệu triển khai chi tiết\n"
        "Nguồn: GA_DEMAND_DONG_CHI_TIET.md",
    )
    d.notes(d.prs.slides[-1],
            "Đặt phạm vi: bài trình bày này đi từ chỗ bài toán đổi bản chất, "
            "qua dữ liệu, tới toàn bộ cơ chế thuật toán.",
            ["Ba con số bên phải là ba thứ cần nhớ: 12 mốc, ~390 demand mỗi mốc, 70 IP link.",
             "Nói rõ: phần kết quả số liệu nằm ở tài liệu riêng, ở đây tập trung vào CƠ CHẾ."],
            "Bắt đầu từ câu hỏi: bài toán đã đổi ở chỗ nào?")

    # ══════════════════════════════════════════════════════════ 01 · §3
    d.section(1, "Vì sao “động” khác “tĩnh”",
              "Hai thay đổi nhỏ trong phát biểu bài toán kéo theo toàn bộ phần còn lại.",
              ["GA cũ: một tập demand cố định, giải một lần",
               "GA mới: 12 mốc nối chuỗi, giữa hai mốc cấu hình đóng băng",
               "Xuất hiện thước đo mới: lưu lượng bị chặn"],
              accent=GA)
    d.notes(d.prs.slides[-1],
            "Mở phần 1.",
            ["Nhấn: không phải «chạy GA 12 lần», mà là MỘT chuỗi phụ thuộc nhau."],
            "Xem GA cũ giải cái gì.")

    # ── slide: tĩnh → động
    s = d.page("BÀI TOÁN ĐỘNG", "Từ một bài toán rời rạc sang một chuỗi phụ thuộc")
    y = BODY_Y
    card(s, M, y, CW / 2 - 0.16, 1.28, "GA cũ — tĩnh, một lần",
         "Cho trước một tập demand CỐ ĐỊNH và cấu hình đang chạy z⁰, "
         "tìm cấu hình mới cực tiểu số lightpath.", accent=Y0)
    card(s, M + CW / 2 + 0.16, y, CW / 2 - 0.16, 1.28, "GA mới — động, cuốn chiếu",
         "Request đến và rời liên tục. Mạng chỉ được tái cấu hình tại 12 mốc "
         "cố định, cách nhau 2 giờ.", accent=GA)
    code(s, M, y + 1.48, CW / 2 - 0.16, 0.9,
         ["(topology, demands, z⁰, ρ)",
          "          │",
          "          ▼",
          "         GA  ──►  z*          chạy MỘT lần, xong"], size=11.5)
    code(s, M + CW / 2 + 0.16, y + 1.48, CW / 2 - 0.16, 0.9,
         ["t₀ ──► GA ──► z⁽⁰⁾ ─┐",
          "                     │  z⁰ của mốc sau",
          "t₁ ──► GA ──► z⁽¹⁾ ◄─┘",
          "t₂ ──► GA ──► …               12 bài toán NỐI CHUỖI"],
         size=11.5)
    y2 = y + 2.62
    callout(s, M, y2, CW,
            "z⁰ không còn là dữ liệu đầu vào — nó là NGHIỆM CỦA MỐC TRƯỚC. "
            "12 bài toán trở thành một chuỗi, không phải 12 bài độc lập.",
            accent=GA, bold_prefix="Thay đổi thứ nhất.  ", h=0.56)
    callout(s, M, y2 + 0.70, CW,
            "Request đến trong lúc cấu hình đóng băng mà không còn chỗ thì bị từ chối. "
            "Đó là cái giá của một cấu hình đã cũ.",
            accent=BLOCK, bold_prefix="Thay đổi thứ hai: lưu lượng bị chặn.  ",
            h=0.56, fill=RGB_SOFTRED)
    callout(s, M, y2 + 1.40, CW,
            "Mọi khác biệt còn lại trong bài trình bày này đều là hệ quả của hai dòng trên.",
            accent=MUTED, icon="⇒", h=0.48, fill=PANEL)
    d.notes(s,
            "Cho người nghe thấy bài toán đổi bản chất chỉ vì hai câu.",
            ["Trái: bản cũ — đọc z⁰ từ file JSON, giải, xong.",
             "Phải: bản mới — mũi tên cong là mấu chốt, nghiệm mốc này là trạng thái đầu của mốc sau.",
             "Nói trước: chính mũi tên cong đó về sau sinh ra lỗi khó nhất của dự án (phần 8)."],
            "Vậy 12 mốc đó nằm ở đâu trên trục thời gian?")

    # ── slide: dòng thời gian
    s = d.page("BÀI TOÁN ĐỘNG", "Dòng thời gian: 12 mốc, cách nhau 2 giờ, phủ 24 giờ")
    y = BODY_Y
    code(s, M, y, CW, 2.05, [
        "   mốc:   t₀       t₁       t₂       t₃            t₁₁",
        "          │        │        │        │       ...    │",
        "   ───────┼────────┼────────┼────────┼──────────────┼────►  thời gian",
        "          │◄─ 2h ─►│◄─ 2h ─►│                       │",
        "          │        │        │                       │",
        "   chạy: GA       GA       GA       GA             GA",
        "          │        ▲        ▲        ▲              ▲",
        "          └─ z⁽⁰⁾ ─┘        │        │              │",
        "                   └─ z⁽¹⁾ ─┘        │              │",
        "                            └─ z⁽²⁾ ─┘              │",
        "                                     └──── ... ─────┘",
    ], size=11.5, accents={7: RGB_ACC, 8: RGB_ACC, 9: RGB_ACC, 10: RGB_ACC})
    y += 2.90
    tf = textbox(s, M, y, CW * 0.47, 0.3)
    para(tf, "Số học thời gian", size=13, bold=True, color=INK, first=True, space_after=4)
    bullets(s, M, y + 0.30, CW * 0.47, 1.6, [
        "Đơn vị thời gian của bộ sinh là 15 phút.",
        "126 đơn vị đầu (31,5 giờ) là warm-up — bỏ, chỉ để mạng ổn định.",
        ("tₙ = 126 + 8n  ⇒  mỗi cửa sổ 8 đơn vị = 2 giờ", 0, True),
    ], size=12.5)
    table(s, M + CW * 0.52, y, CW * 0.48, [
        ["Mốc", "t", "Giờ quan sát", "Request sống"],
        ["t₀", "126", "0 → 2", "374"],
        ["t₁", "134", "2 → 4", "371"],
        ["t₅", "166", "10 → 12", "398"],
        ["t₁₁", "214", "22 → 24", "—"],
    ], [0.8, 0.8, 1.6, 1.4], font=11.0)
    d.notes(s,
            "Cố định trong đầu người nghe trục thời gian mà mọi phần sau sẽ tham chiếu.",
            ["Chỉ vào mũi tên cong phía dưới: đó là chaining.",
             "Giải thích warm-up: ta không đo 31,5 giờ đầu vì mạng chưa ở trạng thái ổn định.",
             "Cột «request sống» cho thấy tải khá ổn định quanh 370–400 — bài toán không phải là bùng nổ tải."],
            "Giữa hai mốc đó thì chuyện gì xảy ra?")

    # ── slide: đóng băng
    s = d.page("BÀI TOÁN ĐỘNG", "“Cấu hình đóng băng” — và điều nó KHÔNG có nghĩa")
    y = BODY_Y
    callout(s, M, y, CW,
            "Đóng băng DUNG LƯỢNG, không đóng băng TẢI. Mạng không hề đầy.",
            accent=AMBER, bold_prefix="Hiểu nhầm phổ biến nhất.  ", h=0.52,
            fill=RGB_SOFTAMBER)
    y += 0.70
    table(s, M, y, CW * 0.50, [
        ["Đại lượng", "Giữa hai mốc"],
        ["số lightpath mỗi IP link", "đóng băng"],
        ["dung lượng = số LP × 50 Gbps", "đóng băng (hệ quả)"],
        ["tải đang chạy trên IP link", "THAY ĐỔI liên tục"],
    ], [3.0, 2.6], font=11.5, bold_rows=(3,))
    tf = textbox(s, M + CW * 0.55, y - 0.04, CW * 0.45, 0.3)
    para(tf, "Demand mới vẫn có hai bậc tự do", size=13, bold=True, color=INK,
         first=True, space_after=4)
    bullets(s, M + CW * 0.55, y + 0.28, CW * 0.45, 1.3, [
        ("Dung lượng dư trên lightpath ĐÃ bật.", 0, True),
        "4 lightpath = 200 Gbps, đang tải 130 ⇒ còn 70 Gbps trống.",
        ("Chọn đường ứng viên khác.", 0, True),
        "Đường ngắn nhất tắc không có nghĩa bị chặn — còn 9 đường nữa.",
    ], size=12.0, space_after=4)
    y += 1.62
    code(s, M, y, CW, 1.1, [
        "Request mới 40 Gbps đến, cấu hình đang đóng băng:",
        "",
        "   thử đường[0]:  arc 13 còn  5 Gbps   ✗ không đủ",
        "   thử đường[1]:  arc 14 còn 80 Gbps",
        "                  arc 69 còn 62 Gbps",
        "                  arc 55 còn 41 Gbps   ✓ MỌI chặng đều đủ  →  NHẬN",
    ], size=11.5, accents={2: RGB_RED, 5: RGB_GREEN})
    callout(s, M, y + 1.76, CW,
            "Chỉ khi TẤT CẢ 10 đường ứng viên đều đầy thì request mới bị chặn.",
            accent=GA, h=0.46)
    d.notes(s,
            "Gỡ hiểu nhầm «đóng băng = mạng đầy, demand mới không có đường đi».",
            ["Bảng trái: ba dòng, chỉ hai dòng đầu bị đóng băng.",
             "Phải: hai bậc tự do còn lại — headroom và đường thay thế.",
             "Hộp mã dưới: cơ chế thật, thử lần lượt 10 đường, mỗi đường kiểm MỌI chặng.",
             "Nếu được hỏi: chính vì headroom cạn dần mà sinh ra tham số biên an toàn s ở phần 7."],
            "Phần không vừa đi đâu? Thành blocking.")

    # ── slide: blocking
    s = d.page("BÀI TOÁN ĐỘNG", "Blocking — thước đo mà hàm mục tiêu tĩnh không thấy")
    y = BODY_Y
    code(s, M, y, CW, 1.25, [
        "Cấu hình P:  270 lightpath, đặt ĐÚNG chỗ lưu lượng sắp tới   →  chặn   5 %",
        "Cấu hình Q:  270 lightpath, đặt SAI chỗ                       →  chặn  25 %",
        "",
        "Hàm mục tiêu tĩnh (min số lightpath):   P và Q  BẰNG NHAU.",
        "Thực tế vận hành:                       P tốt hơn Q rất nhiều.",
    ], size=12.0, accents={3: RGB_AMBER, 4: RGB_GREEN})
    y += 1.52
    numbered_steps(s, M, y, CW, [
        ("Đo bằng Gbps · giờ", "không đếm số request — xem lý do ở phần 9"),
        ("Bảo toàn theo cấu trúc", "chặn = chào − chở, đúng ở mọi cửa sổ"),
        ("Phân biệt được hai cấu hình", "mà số lightpath coi là ngang nhau"),
        ("Là động lực của biên an toàn s", "chừa chỗ cho request chưa tồn tại"),
    ], cols=2, box_h=0.80, accent=BLOCK)
    y += 1.95
    callout(s, M, y, CW,
            "Blocking là cái giá của một cấu hình ĐÃ CŨ. Nó là lý do bài toán động "
            "cần một hàm mục tiêu khác với bài toán tĩnh.",
            accent=BLOCK, h=0.54, fill=RGB_SOFTRED)
    d.notes(s,
            "Thuyết phục rằng cần thước đo mới, không phải thêm cho đủ.",
            ["Ví dụ P/Q là ví dụ then chốt — hai cấu hình cùng chi phí, khác hẳn chất lượng.",
             "Bốn ô: vì sao đo bằng Gbps·giờ, và nó dẫn tới đâu.",
             "Đừng đi sâu công thức ở đây, phần 9 sẽ làm."],
            "Tổng kết mọi khác biệt trong một bảng.")

    # ── slide: bảng đối chiếu
    s = d.page("BÀI TOÁN ĐỘNG", "Bảng đối chiếu: bản tĩnh và bản động",
               sub="mọi dòng đều được giải thích ở các phần sau")
    table(s, M, BODY_Y, CW, [
        ["Khía cạnh", "GA cũ (tĩnh)", "GA mới (động)"],
        ["Đầu vào", "1 file JSON", "12 nhóm CSV → 12 bài toán"],
        ["Demand", "100–200, bất biến", "374–412 đang sống, ~30 % thay mới mỗi mốc"],
        ["z⁰", "cho sẵn trong file", "NGHIỆM MỐC TRƯỚC, nối chuỗi"],
        ["ρ", "hằng số 50", "⌈r·|L|⌉, quét r"],
        ["Mô hình link", "32 arc có hướng", "70 arc vô hướng (min, max)"],
        ["Dung lượng", "C = 100 Gbps", "B = 100 × 0,5 = 50 Gbps hiệu dụng"],
        ["Ràng buộc", "flow · capacity · mapping · spectrum · MBB · ρ",
         "+ transceiver, + MBB-transceiver, + reroute"],
        ["Link nội bộ PoP", "không có khái niệm", "LOCAL_SLOT = −1, 11/70 link"],
        ["Hàm mục tiêu", "min #LP", "min(α·#LP + γ·(q⁺+q⁻) + δ·reroute)"],
        ["Khởi tạo quần thể", "luôn từ z⁰", "+ warm start từ nghiệm mốc trước"],
        ["Repair", "⌈tải / C⌉", "⌈tải / (B·(1−s))⌉ — có biên an toàn"],
        ["Thước đo", "#LP, q⁺+q⁻, runtime", "+ blocking (Gbps·giờ), LP·giờ, số mốc held"],
        ["Đầu ra", "1 nghiệm", "12 cấu hình + 4 CSV + 8 hình"],
    ], [2.5, 3.9, 5.7], font=10.5, row_h=0.355, head_h=0.36,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    d.notes(s,
            "Bảng tham chiếu — không đọc hết, chỉ dừng ở ba dòng.",
            ["Dừng ở dòng z⁰: đó là phần 8.",
             "Dừng ở dòng «Mô hình link»: 32 có hướng → 70 vô hướng, giải thích ở slide sau.",
             "Dừng ở dòng «Dung lượng»: 50 chứ không phải 100 — cái bẫy đã làm sai kết quả một lần.",
             "Nói: mọi dòng còn lại sẽ gặp lại trong các phần sau."],
            "Chuyển sang dữ liệu thật.")

    # ══════════════════════════════════════════════════════════ 02 · §4
    d.section(2, "Dữ liệu đầu vào, bằng số thật",
              "Mọi khái niệm trong bài trình bày này đều neo vào một giá trị cụ thể "
              "lấy từ dataset đang chạy.",
              ["Topology: 19 PoP · 29 sợi · 29 router · 70 IP link",
               "2 036 request, chỉ một file mang chiều thời gian",
               "Tầng peering có thể ĐỔI nguồn IP của một request"],
              accent=TEAL)
    d.notes(d.prs.slides[-1],
            "Mở phần 2.",
            ["Nhấn: từ đây trở đi mọi con số đều là số thật, không phải số minh hoạ."],
            "Bắt đầu từ topology.")

    # ── slide: topology bốn phần
    s = d.page("DỮ LIỆU", "Topology — bốn phần, đọc một lần, dùng chung 12 mốc")
    y = BODY_Y
    numbered_steps(s, M, y, CW, [
        ("19 PoP và 29 sợi quang", "mỗi sợi có độ dài km và 100 bước sóng"),
        ("29 router, mỗi router đặt tại một PoP", "nhiều router có thể ở CHUNG một PoP"),
        ("70 IP link, lưu dạng (min, max)", "một link = một tên gọi duy nhất"),
        ("Đường quang ứng viên mỗi link", "đường 0 ghim theo bộ sinh, thêm k-shortest"),
    ], cols=2, box_h=0.82, accent=TEAL)
    y += 1.98
    tf = textbox(s, M, y, CW * 0.52, 0.3)
    para(tf, "Router nằm ở đâu — và vì sao điều đó quan trọng", size=13, bold=True,
         color=INK, first=True, space_after=5)
    code(s, M, y + 0.34, CW * 0.52, 1.35, [
        "ip_0  → opt_0        ip_1  → opt_1",
        "ip_4  → opt_4        ip_16 → opt_16",
        "",
        "ip_23 → opt_1    ◄── CÙNG PoP với ip_1",
        "ip_25 → opt_1    ◄── cũng vậy",
    ], size=11.5, accents={3: RGB_AMBER, 4: RGB_AMBER})
    tfs = [("19", "PoP quang", TEAL), ("29", "sợi quang", TEAL),
           ("29", "router IP", GA), ("70", "IP link", GA),
           ("11", "link nội bộ PoP", AMBER), ("175", "lightpath của y⁰", OK)]
    bx = M + CW * 0.57
    for i, (v, lab, col) in enumerate(tfs):
        r, c = divmod(i, 3)
        stat(s, bx + c * 1.72, y + 0.05 + r * 0.92, 1.65, v, lab, color=col,
             vsize=26, lsize=10.5)
    callout(s, M, y + 1.82, CW,
            "11 trong 70 IP link nối hai router CÙNG MỘT PoP — chúng không đi qua "
            "sợi quang nào. Quên xử lý chuyện này làm MỌI nghiệm bất khả thi.",
            accent=AMBER, h=0.52, fill=RGB_SOFTAMBER)
    d.notes(s,
            "Dựng bức tranh vật lý, và gài sẵn trường hợp đặc biệt sẽ quay lại ở phần 7.",
            ["Bốn ô trên: bốn thứ topology mang theo.",
             "Khối mã: ip_23 và ip_25 nằm cùng PoP với ip_1 — đây là dữ liệu thật.",
             "Sáu con số bên phải là «thẻ căn cước» của mạng, nên nhớ.",
             "Hộp vàng cuối: báo trước lỗi LOCAL_SLOT."],
            "Xem cụ thể 12 IP link đầu tiên.")

    # ── slide: bảng 12 arc
    s = d.page("DỮ LIỆU", "Mười hai IP link đầu tiên — nguyên văn từ dataset")
    y = BODY_Y
    table(s, M, y, CW * 0.56, [
        ["Arc", "Hai đầu", "PoP ↔ PoP", "y⁰"],
        ["arc[0]", "ip_0 ↔ ip_8", "0 ↔ 8", "2"],
        ["arc[1]", "ip_0 ↔ ip_14", "0 ↔ 14", "3"],
        ["arc[2]", "ip_1 ↔ ip_7", "1 ↔ 7", "1"],
        ["arc[3]", "ip_1 ↔ ip_16", "1 ↔ 16", "1"],
        ["arc[4]", "ip_1 ↔ ip_17", "1 ↔ 17", "1"],
        ["arc[5]", "ip_1 ↔ ip_23", "1 ↔ 1   ← nội bộ", "1"],
        ["arc[6]", "ip_1 ↔ ip_25", "1 ↔ 1   ← nội bộ", "5"],
        ["arc[7]", "ip_2 ↔ ip_4", "2 ↔ 4", "3"],
        ["arc[8]", "ip_2 ↔ ip_12", "2 ↔ 12", "1"],
        ["arc[9]", "ip_2 ↔ ip_15", "2 ↔ 15", "1"],
    ], [1.1, 1.8, 2.0, 0.7], font=10.5, row_h=0.325,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER])
    bx = M + CW * 0.60
    tf = textbox(s, bx, y - 0.04, CW * 0.40, 0.3)
    para(tf, "Vì sao lưu dạng (min, max)", size=13, bold=True, color=INK,
         first=True, space_after=5)
    code(s, bx, y + 0.30, CW * 0.40, 1.0, [
        "arc[3] được lưu là (1, 16)",
        "      = (min(1,16), max(1,16))",
        "",
        "(16,1) bị viết lại thành (1,16)",
    ], size=11.0)
    bullets(s, bx, y + 1.62, CW * 0.40, 2.1, [
        "Một IP link viết được hai cách, nhưng nó là MỘT sợi cáp.",
        ("Lightpath là thực thể HAI CHIỀU", 0, True),
        "50 Gbps dùng chung cho cả hai hướng ⇒ hai hướng phải cộng tải vào cùng một ô.",
        ("Mô hình có hướng cho 140 thực thể; vô hướng cho 70.", 0, True),
    ], size=11.5, space_after=5)
    code(s, bx, y + 3.45, CW * 0.40, 0.8, [
        "A: … → ip_1  → ip_16 → …  ┐",
        "                          ├► arc[3]",
        "B: … → ip_16 → ip_1  → …  ┘",
    ], size=10.5)
    d.notes(s,
            "Làm rõ khái niệm arc và lý do chính tắc hoá.",
            ["Bảng trái là dữ liệu thật — chỉ vào arc[5], arc[6]: PoP 1 ↔ PoP 1.",
             "Phải: min/max áp lên ID SỐ CỦA HAI ROUTER, không phải lên gì khác.",
             "Nhấn: chữ «arc» là di sản từ bản cũ, giờ nó chỉ là «định danh IP link», không có hướng.",
             "Nếu bị hỏi: bỏ chính tắc hoá gây 147 vi phạm ánh xạ mà validator không thấy."],
            "Mỗi IP link đi qua những sợi nào?")

    # ── slide: đường quang ứng viên
    s = d.page("DỮ LIỆU", "Đường quang ứng viên — IP link nằm trên sợi nào")
    y = BODY_Y
    code(s, M, y, CW, 1.5, [
        "arc[3] = ip_1 ↔ ip_16          (PoP 1 ↔ PoP 16)",
        "",
        "  đường quang[0] = opt_1 → opt_15 → opt_4 → opt_16             ◄── GHIM",
        "  đường quang[1] = opt_1 → opt_15 → opt_6 → opt_16",
        "  đường quang[2] = opt_1 → opt_15 → opt_4 → opt_13 → opt_16",
    ], size=11.5, accents={2: RGB_ACC})
    y += 1.70
    code(s, M, y, CW * 0.56, 1.2, [
        "arc[7] = ip_2 ↔ ip_4",
        "",
        "  [0] opt_2 → opt_12 → opt_6 → opt_16 → opt_4",
        "  [1] opt_2 → opt_12 → opt_6 → opt_15 → opt_4",
        "  [2] opt_2 → opt_12 → opt_6 → opt_16 → opt_13 → opt_4",
    ], size=10.5)
    bullets(s, M + CW * 0.60, y - 0.06, CW * 0.40, 1.6, [
        ("Đường [0] luôn là đúng đường của bộ sinh", 0, True),
        "được ghim cố định, không bao giờ bị thay.",
        ("Đường [1], [2] là k-shortest theo km", 0, True),
        "lọc bỏ đường dài hơn 2 lần đường ngắn nhất.",
    ], size=11.5, space_after=4)
    y += 1.45
    callout(s, M, y, CW,
            "--optical-k 1 khoá mỗi IP link về đúng một đường quang, TÁI LẬP CHÍNH XÁC "
            "dữ liệu gốc của bộ sinh. Dùng để đối chiếu kết quả.",
            accent=TEAL, h=0.52)
    callout(s, M, y + 0.68, CW,
            "Một lightpath phải dùng CÙNG MỘT bước sóng trên TOÀN BỘ các sợi của đường — "
            "mạng trong suốt, không có thiết bị đổi màu ở giữa (continuity bước sóng).",
            accent=GA, bold_prefix="Ràng buộc kèm theo.  ", h=0.58)
    d.notes(s,
            "Nối tầng IP xuống tầng quang bằng một ví dụ cụ thể.",
            ["arc[3] đi qua 3 sợi — vẽ bằng tay trên bảng nếu cần.",
             "Giải thích vì sao có nhiều đường ứng viên: cho GA chỗ để tránh sợi bị tắc.",
             "Hộp xanh cuối là ràng buộc continuity — sẽ dùng lại ở phần decode."],
            "Giờ tới phía cầu: ai đang cần băng thông?")

    # ── slide: request
    s = d.page("DỮ LIỆU", "Request — nguồn duy nhất mang chiều thời gian")
    y = BODY_Y
    code(s, M, y, CW * 0.62, 1.45, [
        "h_dyn_0   H   hg_3   ip_24 → ip_1    13,307 Gbps   [  0,094 ,  22,064 )",
        "h_dyn_1   H   hg_8   ip_21 → ip_16    8,955 Gbps   [  0,198 ,  15,588 )",
        "h_dyn_2   H   hg_1   ip_21 → ip_16   17,034 Gbps   [  0,245 ,  64,214 )",
        "bg_dyn_0  BG   —     ip_0  → ip_5    15,084 Gbps   [  0,271 ,  47,867 )",
        "h_dyn_3   H   hg_4   ip_9  → ip_1    15,665 Gbps   [  0,373 ,  76,354 )",
    ], size=10.0)
    table(s, M + CW * 0.65, y - 0.02, CW * 0.35, [
        ["Đại lượng", "Giá trị"],
        ["Tổng request", "2 036"],
        ["Loại H (hypergiant)", "1 422"],
        ["Loại BG (nền)", "614"],
        ["Băng thông nhỏ nhất", "1,87 Gbps"],
        ["Băng thông lớn nhất", "26,59 Gbps"],
        ["Trung bình", "14,1 Gbps"],
    ], [2.4, 1.7], font=10.5, row_h=0.30)
    y += 2.22
    tf = textbox(s, M, y, CW * 0.50, 0.3)
    para(tf, "Hai phép toán dùng suốt chương trình", size=13, bold=True, color=INK,
         first=True, space_after=5)
    code(s, M, y + 0.32, CW * 0.50, 0.75, [
        "active_at(t):   arrival ≤ t < end",
        "                đóng trái, mở phải",
    ], size=11.0)
    bullets(s, M, y + 1.20, CW * 0.50, 0.9, [
        "Dấu < bên phải ⇒ một request KHÔNG BAO GIỜ bị đếm hai lần ở hai cửa sổ liên tiếp.",
    ], size=11.5)
    tf = textbox(s, M + CW * 0.54, y, CW * 0.46, 0.3)
    para(tf, "Quy tắc “rời TRƯỚC đến” khi trùng thời điểm", size=13, bold=True,
         color=INK, first=True, space_after=5)
    code(s, M + CW * 0.54, y + 0.32, CW * 0.46, 1.4, [
        "tại t = 150,0 có 2 sự kiện:",
        "   • X RỜI  (giải phóng 20 Gbps)",
        "   • Y ĐẾN  (cần 18 Gbps)",
        "",
        "ĐÚNG: X rời → có chỗ → Y được NHẬN   ✓",
        "SAI  : Y đến → chưa có chỗ → CHẶN OAN ✗",
    ], size=10.5, accents={4: RGB_GREEN, 5: RGB_RED})
    d.notes(s,
            "Cho thấy dữ liệu thời gian trông như thế nào và hai quy tắc tinh tế.",
            ["Năm dòng trên là dữ liệu thật, đọc một dòng cho người nghe quen định dạng.",
             "H và BG khác nhau ở chỗ nào: H có thể đổi nguồn (slide sau), BG thì không.",
             "Quy tắc nửa khoảng và quy tắc rời-trước-đến đều có test riêng — nhấn rằng "
             "đảo thứ tự sẽ gây chặn oan."],
            "Demand thay mới bao nhiêu giữa hai mốc?")

    # ── slide: churn
    s = d.page("DỮ LIỆU", "Churn — khoảng 80 % demand sống sót qua mỗi mốc")
    y = BODY_Y
    table(s, M, y, CW * 0.56, [
        ["Chuyển mốc", "Sống sót", "Mới đến", "Đã rời", "Churn"],
        ["t₀ → t₁", "303", "68", "71", "31,4 %"],
        ["t₁ → t₂", "303", "68", "68", "31,0 %"],
        ["t₂ → t₃", "305", "87", "66", "33,4 %"],
        ["t₄ → t₅", "332", "66", "58", "27,2 %"],
        ["t₈ → t₉", "349", "57", "61", "25,3 %"],
        ["t₁₀ → t₁₁", "349", "63", "56", "25,4 %"],
    ], [1.5, 1.2, 1.1, 1.0, 1.1], font=11.0, accent_col=4, accent_color=AMBER)
    bx = M + CW * 0.60
    stat(s, bx, y - 0.05, 2.0, "≈ 80 %", "demand sống sót", color=OK, vsize=28)
    stat(s, bx + 2.3, y - 0.05, 2.2, "25–33 %", "tỉ lệ thay mới", color=AMBER, vsize=28)
    bullets(s, bx, y + 1.05, CW * 0.40, 2.2, [
        ("Đây là cơ sở của WARM START (phần 8).", 0, True),
        "Nghiệm mốc trước là điểm xuất phát rất tốt — nhưng không chép thẳng được.",
        ("Và là tín hiệu điều chỉnh độ đa dạng (phần 7).", 0, True),
        "Mốc nào demand thay đổi nhiều thì nghiệm cũ kém liên quan hơn ⇒ cần thăm dò rộng hơn ngay từ đầu.",
    ], size=11.5, space_after=5)
    callout(s, M, y + 2.55, CW,
            "churn = (mới + đã rời) / (sống sót + mới + đã rời)",
            accent=AMBER, icon="∑", h=0.48, fill=RGB_SOFTAMBER)
    d.notes(s,
            "Biến một con số thống kê thành hai quyết định thiết kế.",
            ["Chỉ vào cột «sống sót»: khoảng 80 % — đó là lý do warm start có nghĩa.",
             "Chỉ vào cột churn: nó không cố định, dao động 25–33 % ⇒ dùng làm tín hiệu thích ứng.",
             "Nói rõ: cả hai cơ chế đều là MỚI so với bản tĩnh."],
            "Một bước xử lý dễ gây bất ngờ: nguồn của request có thể đổi.")

    # ── slide: peering
    s = d.page("DỮ LIỆU", "Tầng peering — vì sao nguồn của một request có thể đổi")
    y = BODY_Y
    code(s, M, y, CW * 0.58, 1.85, [
        "hg_2 có các điểm peering:",
        "",
        "   cdn_7  ──► cắm vào ip_9",
        "   cdn_10 ──► cắm vào ip_3       ◄── CHỌN cái này",
        "   cdn_15 ──► cắm vào ip_21",
        "",
        "request h_dyn_9 ghi  \"src = ip_12\"",
        "        │  tầng peering chạy",
        "        ▼",
        "demand thật:  ip_3 → ip_4,  12,203 Gbps",
    ], size=11.0, accents={3: RGB_ACC, 9: RGB_GREEN})
    bx = M + CW * 0.62
    tf = textbox(s, bx, y - 0.04, CW * 0.38, 0.3)
    para(tf, "Điều kiện nhận — cả HAI vế", size=13, bold=True, color=INK,
         first=True, space_after=5)
    code(s, bx, y + 0.30, CW * 0.38, 0.95, [
        "① b ≤ dung lượng còn lại",
        "② ⌈b / 50⌉ ≤ transceiver / 2",
    ], size=11.0)
    bullets(s, bx, y + 1.40, CW * 0.38, 1.6, [
        "Chia đôi vì mỗi lightpath tiêu một transceiver ở MỖI đầu.",
        ("Giải bằng THAM LAM, không bằng GA:", 0, True),
        "phải chạy lại ở mọi sự kiện đến/rời — hàng trăm lần mỗi 2 giờ.",
    ], size=11.5, space_after=4)
    y += 3.10
    callout(s, M, y, CW * 0.58,
            "Giữ tầng này không đổi làm cho so sánh 4 phương pháp "
            "trở thành so sánh HAI TẦNG DƯỚI.",
            accent=TEAL, h=0.56)
    callout(s, M + CW * 0.62, y, CW * 0.38,
            "Điểm peering bận nhất dùng 77,6 %. Tầng này KHÔNG phải nút thắt.",
            accent=OK, h=0.56, fill=RGB_SOFTGREEN)
    y += 0.74
    callout(s, M, y, CW,
            "Bản fork thêm hai thứ bản gốc thiếu: TRẢ VỀ phép gán (bản gốc chỉ trả lời "
            "có/không), và có release() — bắt buộc, vì bộ mô phỏng phải giải phóng "
            "peering khi request rời, nếu không peering rò rỉ dần theo thời gian.",
            accent=AMBER, h=0.62, fill=RGB_SOFTAMBER)
    d.notes(s,
            "Giải thích một bước mà người đọc code hay vấp.",
            ["Chỉ vào ip_12 → ip_3: nguồn ĐÃ ĐỔI. Đây là số liệu thật của h_dyn_9.",
             "Vì sao tham lam chứ không GA: tần suất. Nói con số «hàng trăm lần mỗi 2 giờ».",
             "Hộp cuối: release() là thứ bản gốc không cần vì bản gốc không có thời gian."],
            "Còn cấu hình đang chạy trước khi tối ưu — y⁰ — trông thế nào?")

    # ── slide: y0
    s = d.page("DỮ LIỆU", "Cấu hình gốc y⁰ — và việc phải TỰ gán bước sóng")
    y = BODY_Y
    callout(s, M, y, CW,
            "Bộ sinh cho biết lightpath nào tồn tại và đi đường nào, nhưng KHÔNG cho biết "
            "chúng chiếm bước sóng nào — 0 / 154 bản ghi có số bước sóng.",
            accent=AMBER, bold_prefix="Vấn đề.  ", h=0.56, fill=RGB_SOFTAMBER)
    y += 0.74
    bullets(s, M, y, CW, 0.75, [
        "Mà decoder BẮT BUỘC phải biết: make-before-break yêu cầu giữ nguyên tài nguyên của cấu hình cũ.",
        ("Cách giải: first-fit — lấy bước sóng nhỏ nhất còn trống trên MỌI sợi của đường.", 0, True),
    ], size=12.5, space_after=5)
    y += 0.85
    code(s, M, y, CW * 0.60, 1.5, [
        "LightpathGene(ip_arc= 0, optical_path=0, slot=0)    ip_0 ↔ ip_8",
        "LightpathGene(ip_arc= 0, optical_path=0, slot=1)    ip_0 ↔ ip_8",
        "LightpathGene(ip_arc= 1, optical_path=0, slot=0)    ip_0 ↔ ip_14",
        "LightpathGene(ip_arc= 1, optical_path=0, slot=1)    ip_0 ↔ ip_14",
        "LightpathGene(ip_arc= 1, optical_path=0, slot=2)    ip_0 ↔ ip_14",
        "LightpathGene(ip_arc= 2, optical_path=0, slot=0)    ip_1 ↔ ip_7",
    ], size=10.5)
    table(s, M + CW * 0.63, y - 0.02, CW * 0.37, [
        ["Đại lượng", "Giá trị"],
        ["Tổng lightpath của y⁰", "175"],
        ["Trong đó nội bộ PoP (−1)", "21"],
        ["Bước sóng dùng nhiều nhất / sợi", "29 / 100"],
        ["Trung bình", "12,6 / 100"],
    ], [3.0, 1.5], font=10.5, row_h=0.32)
    y += 1.72
    callout(s, M, y, CW,
            "First-fit LUÔN thành công ở đây vì mạng còn rất rộng chỗ — "
            "29/100 bước sóng ở chỗ chật nhất.",
            accent=OK, h=0.48, fill=RGB_SOFTGREEN)
    callout(s, M, y + 0.64, CW,
            "y⁰ vừa là điểm xuất phát của mốc đầu tiên, vừa là ĐỐI CHỨNG để đo mức cải thiện.",
            accent=GA, h=0.48)
    d.notes(s,
            "Giải thích một bước tiền xử lý bắt buộc mà dữ liệu gốc không cung cấp.",
            ["Nhấn: 0/154 bản ghi có bước sóng — ta phải tự gán, và phải gán ĐÚNG.",
             "First-fit đủ dùng vì mạng rỗng, nói rõ con số 29/100.",
             "Hộp cuối: y⁰ đóng hai vai, nên nó xuất hiện cả ở phần kết quả."],
            "Cuối cùng: ba loại hạt giống ngẫu nhiên, rất hay bị nhầm.")

    # ── slide: seed
    s = d.page("DỮ LIỆU", "Ba loại hạt giống ngẫu nhiên — đừng nhầm lẫn")
    y = BODY_Y
    table(s, M, y, CW, [
        ["Loại hạt", "Ảnh hưởng tới", "Trong nghiên cứu này"],
        ["Hạt sinh topology", "mạng vật lý", "cố định, không quét"],
        ["Hạt sinh request", "ai đến lúc nào, bao nhiêu Gbps",
         "cố định — CÙNG một dataset cho cả 4 phương pháp"],
        ["Hạt của GA", "quần thể ban đầu, chọn lọc, lai ghép, đột biến",
         "QUÉT 3 giá trị: 42, 43, 44"],
    ], [2.8, 4.6, 4.7], font=11.5, row_h=0.44, bold_rows=(3,),
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    y += 1.85
    code(s, M, y, CW * 0.52, 0.65, [
        "hạt_của_mốc_n  =  hạt_gốc  +  1000 × n",
    ], size=12.5)
    bullets(s, M, y + 0.80, CW * 0.52, 1.6, [
        "Nếu mọi mốc dùng CHUNG một hạt, mà quần thể ban đầu lại gần giống nhau giữa các mốc (do warm start)…",
        ("…thì 12 quỹ đạo tìm kiếm sẽ TƯƠNG QUAN.", 0, True),
        "Khi đó ta không còn biết kết quả đến từ thuật toán hay từ một dãy ngẫu nhiên may mắn.",
    ], size=11.5, space_after=5)
    callout(s, M + CW * 0.56, y, CW * 0.44,
            "GA là thuật toán ngẫu nhiên. MỘT lần chạy không đủ để kết luận bất cứ điều gì.",
            accent=BLOCK, h=0.60, fill=RGB_SOFTRED)
    callout(s, M + CW * 0.56, y + 0.76, CW * 0.44,
            "Chính việc chạy 3 hạt đã BÁC BỎ một kết luận mà chúng tôi từng tin là đúng "
            "(vách đứng của biên an toàn s).",
            accent=AMBER, h=0.78, fill=RGB_SOFTAMBER)
    d.notes(s,
            "Phòng trước câu hỏi «kết quả này có tin được không».",
            ["Ba dòng bảng: chỉ dòng cuối được quét, hai dòng trên cố định để so sánh công bằng.",
             "Công thức hạt theo mốc: giải thích vì sao không dùng chung một hạt.",
             "Hộp đỏ/vàng bên phải: chuẩn bị sẵn cho phần kết quả — một hạt duy nhất "
             "có thể ủng hộ hai kết luận trái ngược."],
            "Xong dữ liệu. Giờ nhìn toàn cảnh thuật toán.")


# màu phụ dùng trong module này (đặt cuối để đọc phần trên gọn hơn)
from pptx.dml.color import RGBColor  # noqa: E402

RGB_ACC = RGBColor(0x8A, 0xB6, 0xFF)
RGB_GREEN = RGBColor(0x6E, 0xE7, 0xB7)
RGB_RED = RGBColor(0xFC, 0xA5, 0xA5)
RGB_AMBER = RGBColor(0xFC, 0xD3, 0x4D)
RGB_HINT = RGBColor(0x9C, 0xC4, 0xFF)
RGB_SOFTRED = RGBColor(0xFE, 0xEC, 0xEC)
RGB_SOFTAMBER = RGBColor(0xFE, 0xF6, 0xE7)
RGB_SOFTGREEN = RGBColor(0xEA, 0xFA, 0xF2)
