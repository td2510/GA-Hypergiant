"""Slide §5–§7: kiến trúc, nhiễm sắc thể, và vòng trong của GA."""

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
    # ══════════════════════════════════════════════════════════ 03 · §5
    d.section(3, "Kiến trúc: hai vòng lặp lồng nhau",
              "Toàn bộ chương trình gói gọn trong một hình. Mọi chi tiết sau đó "
              "đều nằm ở một trong hai vòng.",
              ["Vòng ngoài: khi nào tái cấu hình, được đổi bao nhiêu — chạy 12 lần",
               "Vòng trong: GA giải MỘT bài toán tối ưu — tới 2 000 thế hệ",
               "Bước đo: đóng băng cấu hình, chạy 2 giờ, đếm ai bị chặn"],
              accent=OK)
    d.notes(d.prs.slides[-1], "Mở phần 3.",
            ["Đây là slide bản lề — ai nắm hình sau là nắm cả bài."],
            "Vào hình tổng.")

    # ── slide: bức tranh tổng
    s = d.page("KIẾN TRÚC", "Bức tranh cần nhớ trước mọi chi tiết")
    code(s, M, BODY_Y, CW, 4.3, [
        "┌─ VÒNG NGOÀI — cuốn chiếu qua 12 mốc ─────────────────────────────────┐",
        "│                                                                      │",
        "│  Với mỗi mốc n = 0, 1, …, 11:                                        │",
        "│                                                                      │",
        "│    ① Ai đang sống tại tₙ?              → ~390 request                │",
        "│    ② Hypergiant cắm vào đâu?           → nguồn IP thật của mỗi req   │",
        "│    ③ Lắp bài toán của mốc này          → demand + z⁰ + ρ             │",
        "│                                                                      │",
        "│    ④ ┌─ VÒNG TRONG — GA, tối đa 2000 thế hệ ──────────────────────┐  │",
        "│      │                                                            │  │",
        "│      │   repair → decode → validate → xếp hạng → sinh thế hệ mới  │  │",
        "│      │   20 cá thể, ngân sách 8 000 lần đánh giá                  │  │",
        "│      │                                                            │  │",
        "│      └────────────────────────────────────────────────────────────┘  │",
        "│                                                                      │",
        "│    ⑤ Lấy cấu hình vừa chọn làm z⁰ cho mốc n+1   ◄── MẤU CHỐT         │",
        "│    ⑥ Đóng băng cấu hình, chạy 2 giờ, đếm ai bị chặn                  │",
        "│                                                                      │",
        "└──────────────────────────────────────────────────────────────────────┘",
    ], size=11.0, accents={15: AMB})
    callout(s, M, BODY_Y + 4.46, CW,
            "Bước ⑥ KHÔNG tối ưu gì cả — nó chỉ ĐO xem cấu hình vừa chọn "
            "sống sót thế nào trong 2 giờ tiếp theo.",
            accent=BLOCK, h=0.50, fill=SOFT_RED)
    d.notes(s,
            "Slide bản lề: mọi phần sau sẽ chỉ vào một ô của hình này.",
            ["Đi theo số thứ tự ①…⑥, mỗi bước một câu.",
             "Dừng lâu ở ⑤: đó là chaining, và là lỗi khó nhất của dự án.",
             "Dừng ở ⑥: nhấn rằng nó chỉ đo, không tối ưu — nếu không người nghe sẽ tưởng "
             "mạng tự điều chỉnh trong 2 giờ."],
            "Ba nguyên tắc chi phối mọi thứ phía sau.")

    # ── slide: ba nguyên tắc + bản đồ file
    s = d.page("KIẾN TRÚC", "Ba nguyên tắc chi phối mọi thứ — và bản đồ file")
    y = BODY_Y
    card(s, M, y, CW * 0.47, 1.18,
         "① Nhiễm sắc thể lưu LỰA CHỌN, không lưu cấu hình vật lý",
         "Mạng thật chỉ tồn tại sau khi giải mã. Đây là lý do bước ⑤ phải lấy từ "
         "kết quả giải mã, không lấy từ nhiễm sắc thể.", accent=GA)
    card(s, M, y + 1.32, CW * 0.47, 1.00,
         "② Bộ kiểm tra KHÔNG BAO GIỜ sửa",
         "Nó tính lại mọi thứ từ đầu và báo cáo. Nhờ vậy một thứ hạng luôn mô tả "
         "đúng cái nhiễm sắc thể sinh ra nó.", accent=TEAL)
    card(s, M, y + 2.46, CW * 0.47, 1.00,
         "③ Nghiệm tốt nhất được giữ NGOÀI quần thể",
         "Một nghiệm khả thi đã tìm được thì không bao giờ mất, kể cả khi quần thể "
         "trôi dạt đi hướng khác.", accent=OK)
    code(s, M + CW * 0.51, y, CW * 0.49, 4.2, [
        "ga-eon-optimization/",
        "├── dynamic/              ◄── TẦNG ĐỘNG (code mới)",
        "│   ├── paths.py          tìm + xác thực dataset",
        "│   ├── ids.py            'ip_13' → 13",
        "│   ├── timeline.py       warm-up / cửa sổ / mốc",
        "│   ├── topology.py       CSV → topology tĩnh",
        "│   ├── requests.py       active_at, events_in",
        "│   ├── peering.py        tầng user–CDN",
        "│   ├── instance.py       lắp bài toán mỗi mốc",
        "│   ├── simulator.py      mô phỏng chấp nhận",
        "│   ├── baselines.py      hai đối chứng",
        "│   ├── metrics.py        kiểm bảo toàn, ghi CSV",
        "│   ├── study.py          điều phối thí nghiệm",
        "│   └── plots.py          9 hàm vẽ hình",
        "│",
        "├── strict_rolling.py     ◄── MỚI: vòng ngoài",
        "├── strict_warm_start.py  ◄── MỚI: chiếu nghiệm",
        "├── strict_eon.py         ◄── SỬA: mô hình",
        "├── strict_decoder.py     ◄── SỬA: giải mã",
        "└── strict_ga.py          ◄── SỬA: engine",
    ], size=10.0, accents={1: ACC, 15: GRN, 16: GRN, 17: AMB, 18: AMB, 19: AMB})
    d.notes(s,
            "Gắn ba nguyên tắc trừu tượng vào vị trí cụ thể trong cây mã nguồn.",
            ["Ba thẻ trái: đọc nguyên tắc ① chậm, nó là nền của cả phần 6 và phần 8.",
             "Cây file phải: xanh = file mới hoàn toàn, vàng = file cũ được sửa.",
             "Nói rõ: toàn bộ thư mục dynamic/ là mới, phần strict_* là mở rộng bản cũ."],
            "Nguyên tắc ① cần được làm rõ ngay — nhiễm sắc thể là cái gì?")

    # ══════════════════════════════════════════════════════════ 04 · §6
    d.section(4, "Nhiễm sắc thể",
              "GA mô tả một nghiệm bằng danh sách CHỈ SỐ, không bằng cấu hình mạng.",
              ["Genotype: cái GA lai ghép và đột biến",
               "Phenotype: cấu hình mạng thật, chỉ tồn tại sau khi giải mã",
               "Khoảng cách giữa hai thứ sinh ra lỗi khó nhất của dự án"],
              accent=SA)
    d.notes(d.prs.slides[-1], "Mở phần 4.",
            ["Mượn cặp khái niệm từ sinh học — người nghe không cần nền GA."],
            "Bắt đầu từ cặp genotype / phenotype.")

    # ── slide: genotype vs phenotype
    s = d.page("NHIỄM SẮC THỂ", "Genotype và phenotype — hai thứ KHÔNG giống nhau")
    y = BODY_Y
    code(s, M, y, CW, 1.6, [
        "   GENOTYPE                                   PHENOTYPE",
        "   (cái GA thao tác)                          (cấu hình mạng thật)",
        "",
        "   [3, 0, 7, 1, 2, …]       ──decode──►        lightpath (arc 3,  đường 0, bước sóng  7)",
        "   danh sách các CHỈ SỐ                        lightpath (arc 3,  đường 0, bước sóng 12)",
        "                                               lightpath (arc 55, đường 1, bước sóng  4)",
    ], size=11.0, accents={0: ACC, 1: ACC})
    y += 1.82
    callout(s, M, y, CW,
            "GA lai ghép và đột biến GENOTYPE. Ràng buộc được kiểm trên PHENOTYPE. "
            "Cây cầu giữa hai thứ là bước decode.",
            accent=SA, h=0.52)
    y += 0.72
    numbered_steps(s, M, y, CW, [
        ("Nhìn genotype không biết mạng ra sao", "phải decode mới biết"),
        ("Phải decode mới biết có khả thi không", "decode CÓ THỂ thất bại"),
        ("Hai genotype khác nhau…", "…có thể cho cùng một phenotype"),
        ("Toàn bộ chi phí tính toán dồn vào decode", "nên có bộ nhớ đệm theo chữ ký"),
    ], cols=2, box_h=0.80, accent=SA)
    d.notes(s,
            "Đặt nền cho mọi thứ còn lại của phần này và cho lỗi ở phần 8.",
            ["Giải thích cặp khái niệm bằng ví von sinh học: bộ gene và cơ thể.",
             "Nhấn mũi tên decode — đó là nơi toàn bộ chi phí nằm.",
             "Bốn ô dưới là bốn hệ quả thực tế; ô thứ hai sẽ quay lại ở slide decode."],
            "Nhiễm sắc thể gồm hai nửa.")

    # ── slide: hai nửa
    s = d.page("NHIỄM SẮC THỂ", "Hai nửa: định tuyến IP và cấu hình quang")
    y = BODY_Y
    tf = textbox(s, M, y, CW * 0.48, 0.3)
    para(tf, "Nửa 1 — routing_genes · độ dài CỐ ĐỊNH", size=13, bold=True,
         color=GA, first=True, space_after=5)
    code(s, M, y + 0.32, CW * 0.48, 1.1, [
        "routing_genes = [3, 0, 7, 1, 2, 9, 0, 4, …]",
        "                 ▲",
        "                 └── demand 0 đi đường ứng viên 3",
    ], size=11.0, accents={2: ACC})
    bullets(s, M, y + 1.55, CW * 0.48, 1.9, [
        "Độ dài = số demand (~390). Mỗi phần tử là số nguyên 0 ≤ gene < 10.",
        ("KHÔNG lưu dãy router — tra ngược khi cần:", 0, True),
    ], size=11.5, space_after=5)
    code(s, M, y + 2.25, CW * 0.48, 0.95, [
        "đường của demand d",
        "   = danh_sách_ứng_viên[d][ routing_genes[d] ]",
        "",
        "ví dụ gene = 1  ⇒  ip_3 → ip_28 → ip_26 → ip_14 → ip_4",
    ], size=10.5, accents={3: GRN})

    bx = M + CW * 0.52
    tf = textbox(s, bx, y, CW * 0.48, 0.3)
    para(tf, "Nửa 2 — lightpaths · độ dài THAY ĐỔI", size=13, bold=True,
         color=OK, first=True, space_after=5)
    code(s, bx, y + 0.32, CW * 0.48, 1.5, [
        "lightpaths = [ (arc=0, đường=0, bước sóng=   0),",
        "               (arc=0, đường=0, bước sóng=   1),",
        "               (arc=1, đường=0, bước sóng=   0),",
        "               (arc=3, đường=1, bước sóng=None),  ← chưa gán",
        "               (arc=5, đường=0, bước sóng=  -1),  ← nội bộ PoP",
        "               … ]",
    ], size=10.5, accents={3: AMB, 4: AMB})
    table(s, bx, y + 1.95, CW * 0.48, [
        ["Trường", "Khoảng", "Nghĩa"],
        ["ip_arc", "0..69", "phục vụ IP link nào"],
        ["optical_path", "0..2", "đi đường quang nào"],
        ["slot_hint", "0..99 / None / −1", "bước sóng"],
    ], [1.6, 1.9, 2.5], font=10.5, row_h=0.32)
    callout(s, bx, y + 3.30, CW * 0.48,
            "Độ dài thay đổi chính là biến “mở bao nhiêu lightpath” — nên "
            "KHÔNG dùng được vector cố định như GA sách giáo khoa.",
            accent=OK, h=0.64, fill=SOFT_GRN)
    d.notes(s,
            "Mô tả chính xác cấu trúc dữ liệu mà GA thao tác.",
            ["Trái: nhấn rằng GA chỉ chọn một số 0–9 cho mỗi demand. Rất gọn.",
             "Phải: độ dài thay đổi — đây là điểm khác biệt lớn với GA chuẩn.",
             "Bảng ba trường: dừng ở slot_hint, slide sau nói kỹ."],
            "Ba giá trị của slot_hint — và một trong số đó là mầm của lỗi lớn nhất.")

    # ── slide: slot_hint
    s = d.page("NHIỄM SẮC THỂ", "Ba giá trị của slot_hint — và cái bẫy mang tên None")
    y = BODY_Y
    table(s, M, y, CW * 0.52, [
        ["Giá trị", "Nghĩa"],
        ["0 .. 99", "bước sóng cụ thể — gene muốn đúng làn đó"],
        ["None", "chưa có ưu tiên — để decoder tự chọn"],
        ["−1  (LOCAL_SLOT)", "lightpath nội bộ PoP, không đi qua sợi nào"],
    ], [1.9, 4.4], font=11.5, row_h=0.42)
    bx = M + CW * 0.56
    code(s, bx, y - 0.04, CW * 0.44, 1.5, [
        "TRƯỚC decode              SAU decode",
        "(genotype)                (phenotype)",
        "",
        "(arc 3, đường 1, None)",
        "        │",
        "        └──► lightpath (arc 3, đường 1, bước sóng 12)",
        "                                                ▲",
        "                                 decoder đã chọn hộ",
    ], size=10.0, accents={5: GRN, 7: AMB})
    y += 1.88
    callout(s, M, y, CW,
            "Một gene mang None VẪN trở thành lightpath thật sau khi decode — nó có mặt "
            "trong cấu hình vật lý với một bước sóng cụ thể. Nhưng trong nhiễm sắc thể "
            "nó vẫn là None.",
            accent=AMBER, bold_prefix="Hệ quả.  ", h=0.70, fill=SOFT_AMB)
    y += 0.86
    callout(s, M, y, CW,
            "Nhiễm sắc thể và cấu hình vật lý KHÔNG khớp nhau ở chỗ này. "
            "Lấy nhầm cái nào là lỗi — xem phần 6 của bài (nối chuỗi z⁰).",
            accent=BLOCK, h=0.56, fill=SOFT_RED)
    y += 0.74
    bullets(s, M, y, CW, 0.80, [
        "Nhiễm sắc thể chỉ lưu CHỈ SỐ ⇒ rất gọn, lai ghép và đột biến rẻ, so sánh hai nghiệm chỉ là so hai danh sách số.",
        ("Cái giá: mọi thứ phải decode mới thành cấu hình vật lý.", 0, True),
    ], size=12.0, space_after=5)
    d.notes(s,
            "Gieo sẵn lỗi sẽ được mổ xẻ ở phần 6 của bài trình bày.",
            ["Ba giá trị: đọc lần lượt, giá trị −1 nhắc lại 11 arc nội bộ PoP.",
             "Khối mã bên phải là trọng tâm: None đi vào, bước sóng 12 đi ra.",
             "Hai hộp cảnh báo: đừng giải thích hết ở đây, chỉ nói «giữ câu này trong đầu»."],
            "Giờ xem GA làm gì với nhiễm sắc thể đó.")

    # ══════════════════════════════════════════════════════════ 05 · §7
    d.section(5, "Vòng trong — một thế hệ GA",
              "Năm bước lặp đi lặp lại trên một quần thể 20 nhiễm sắc thể.",
              ["repair → decode → validate → xếp hạng → sinh thế hệ mới",
               "Biên an toàn s: vì sao cực tiểu CHÍNH XÁC lại là sai",
               "Xếp hạng khả thi-trước, không dùng tổng có trọng số"],
              accent=GA)
    d.notes(d.prs.slides[-1], "Mở phần 5 — phần dài nhất.",
            ["Báo trước: 9 slide, năm bước và ba cơ chế phụ."],
            "Vòng đời một thế hệ.")

    # ── slide: vòng đời
    s = d.page("VÒNG TRONG", "Vòng đời một thế hệ — năm bước")
    y = BODY_Y
    code(s, M, y, CW * 0.60, 4.25, [
        "   ┌──────────────────────────────────────────────┐",
        "   │   QUẦN THỂ  (20 nhiễm sắc thể)               │",
        "   └───────────────────────┬──────────────────────┘",
        "                           │",
        "          ┌────────────────▼────────────────┐",
        "          │  ① REPAIR                       │  sửa cho hợp lệ",
        "          │     \"đủ lightpath chưa?\"        │  về cấu trúc",
        "          └────────────────┬────────────────┘",
        "          ┌────────────────▼────────────────┐",
        "          │  ② DECODE                       │  gán bước sóng",
        "          │     genotype → phenotype        │  theo luật MBB",
        "          └────────────────┬────────────────┘",
        "          ┌────────────────▼────────────────┐",
        "          │  ③ VALIDATE                     │  11 nhóm ràng buộc",
        "          │     KHÔNG BAO GIỜ SỬA           │  chỉ ĐẾM vi phạm",
        "          └────────────────┬────────────────┘",
        "          ┌────────────────▼────────────────┐",
        "          │  ④ XẾP HẠNG — bộ 4 số           │  khả thi trước",
        "          └────────────────┬────────────────┘",
        "          ┌────────────────▼────────────────┐",
        "          │  ⑤ SINH THẾ HỆ MỚI              │  elite · nhập cư",
        "          │     chọn lọc · lai · đột biến   │  chọn lọc · lai · ĐB",
        "          └────────────────┬────────────────┘",
        "                           └──────────► quay lại ①",
    ], size=9.5)
    bx = M + CW * 0.64
    tf = textbox(s, bx, y - 0.04, CW * 0.36, 0.3)
    para(tf, "Dừng khi một trong ba điều xảy ra", size=12.5, bold=True, color=INK,
         first=True, space_after=5)
    bullets(s, bx, y + 0.28, CW * 0.36, 1.1, [
        "hết 2 000 thế hệ",
        "hết 8 000 lần đánh giá",
        "chạm cận dưới đã chứng minh được",
    ], size=11.5, space_after=4)
    callout(s, bx, y + 1.42, CW * 0.36,
            "Trước khi khởi tạo quần thể, GA đánh giá CHÍNH z⁰ và coi nó là nghiệm "
            "đương nhiệm đầu tiên.",
            accent=GA, bold_prefix="Chi tiết quyết định chất lượng.  ", h=0.95)
    callout(s, bx, y + 2.52, CW * 0.36,
            "Nghiệm đương nhiệm chỉ bị thay khi thứ hạng CẢI THIỆN THỰC SỰ ⇒ cấu hình "
            "trả về cuối mốc KHÔNG BAO GIỜ tệ hơn z⁰.",
            accent=OK, h=1.00, fill=SOFT_GRN)
    callout(s, bx, y + 3.68, CW * 0.36,
            "Trả về chính z⁰ là CẬN DƯỚI của phương pháp, không phải kết quả của nó.",
            accent=MUTED, icon="⇒", h=0.60, fill=PANEL)
    d.notes(s,
            "Khung xương của phần 5 — tám slide sau mổ từng bước.",
            ["Đọc năm bước theo số, mỗi bước một câu.",
             "Nhấn ③: validator chỉ đếm, không sửa — đó là lý do thứ hạng đáng tin.",
             "Ba hộp bên phải là một lập luận liên tục: z⁰ vào trước ⇒ không bao giờ tệ hơn "
             "⇒ y⁰ chặn 54,84 % là cận dưới, GA chặn 5,17 % là phần cải thiện đo được."],
            "Bước ① — repair.")

    # ── slide: repair 1-2
    s = d.page("VÒNG TRONG", "Repair bước 1–2: từ định tuyến ra số lightpath bắt buộc")
    y = BODY_Y
    callout(s, M, y, CW,
            "Sau lai ghép và đột biến, một nhiễm sắc thể thường MÂU THUẪN VỚI CHÍNH NÓ: "
            "định tuyến đòi 20 lightpath trên một arc mà danh sách chỉ có 12.",
            accent=AMBER, h=0.56, fill=SOFT_AMB)
    y += 0.76
    tf = textbox(s, M, y, CW * 0.48, 0.3)
    para(tf, "Bước 1 — cộng dồn tải trên từng arc", size=13, bold=True, color=INK,
         first=True, space_after=5)
    code(s, M, y + 0.32, CW * 0.48, 1.5, [
        "demand 0 (30 Gbps) đi arc 13 → 55 → 16",
        "demand 1 (45 Gbps) đi arc        55 → 16",
        "demand 2 (12 Gbps) đi arc 13",
        "",
        "⇒  tải[13] = 30 + 12 = 42",
        "   tải[55] = 30 + 45 = 75",
        "   tải[16] = 30 + 45 = 75",
    ], size=11.0, accents={4: GRN, 5: GRN, 6: GRN})
    bx = M + CW * 0.52
    tf = textbox(s, bx, y, CW * 0.48, 0.3)
    para(tf, "Bước 2 — tải → số lightpath bắt buộc", size=13, bold=True, color=INK,
         first=True, space_after=5)
    code(s, bx, y + 0.32, CW * 0.48, 0.85, [
        "cần[a]  =  ⌈  tải[a]  /  ( B × (1 − s) )  ⌉",
        "",
        "B = 50 Gbps      s = biên an toàn",
    ], size=12.0, accents={0: ACC})
    bullets(s, bx, y + 1.35, CW * 0.48, 1.3, [
        ("Khi s = 0 công thức rút về ⌈tải / 50⌉", 0, True),
        "— đúng TỪNG KÝ TỰ biểu thức của bản GA cũ.",
        "Nhờ vậy engine mới tái lập chính xác mô hình tĩnh.",
    ], size=11.5, space_after=4)
    y += 2.05
    table(s, M, y, CW, [
        ["Arc", "Tải thật tại t₀ (Gbps)", "Phép tính", "Cần", "y⁰ đang có"],
        ["arc[55]  ip_14 ↔ ip_26", "1 412,3", "⌈1412,3 / 50⌉", "29", "13"],
        ["arc[48]  ip_13 ↔ ip_18", "1 060,2", "⌈1060,2 / 50⌉", "22", "6"],
        ["arc[16]  ip_4 ↔ ip_14", "559,4", "⌈559,4 / 50⌉", "12", "4"],
    ], [3.3, 2.6, 2.6, 1.2, 1.6], font=11.0, accent_col=3,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER,
                PP_ALIGN.CENTER, PP_ALIGN.CENTER])
    callout(s, M, y + 1.52, CW,
            "Cộng trên toàn mạng, định tuyến này cần 265 lightpath trong khi y⁰ chỉ có 175. "
            "Mạng PHẢI mở thêm — đó chính là việc của GA.",
            accent=GA, h=0.50)
    d.notes(s,
            "Biến repair từ «một bước kỹ thuật» thành số học dễ kiểm chứng.",
            ["Bước 1: ví dụ ba demand, cộng dồn — đơn giản nhưng phải nói rõ tải là ĐẠI LƯỢNG DÙNG CHUNG.",
             "Bước 2: công thức, nhấn s = 0 ⇒ giống bản cũ từng ký tự.",
             "Bảng dưới là số thật tại t₀ — chỉ vào arc[55]: cần 29 mà y⁰ chỉ có 13."],
            "Tham số s trong công thức đó là phát hiện quan trọng nhất của nghiên cứu.")

    # ── slide: biên an toàn
    s = d.page("VÒNG TRONG", "Biên an toàn s — vì sao cực tiểu CHÍNH XÁC lại là sai",
               sub="phát hiện nghiên cứu, không phải tham số kỹ thuật")
    y = BODY_Y
    code(s, M, y, CW * 0.52, 1.35, [
        "VẤN ĐỀ — repair cấp đúng mức tải hiện tại cần:",
        "",
        "  arc[55] tải 1412,3  →  ⌈1412,3/50⌉ = 29 LP",
        "          dung lượng  = 29 × 50 = 1450 Gbps",
        "          chỗ trống   = 1450 − 1412,3 = 37,7 Gbps",
    ], size=10.5, accents={4: RED})
    code(s, M + CW * 0.56, y, CW * 0.44, 1.35, [
        "GIẢI PHÁP — s = 0,20:",
        "",
        "  mỗi LP chỉ được TÍNH là 50 × 0,8 = 40 Gbps",
        "  ⇒ cần ⌈1412,3 / 40⌉ = 36 LP",
        "  ⇒ chỗ trống THẬT = 387,7 Gbps",
    ], size=10.5, accents={4: GRN})
    y += 1.60
    callout(s, M, y, CW,
            "37,7 Gbps nghe có vẻ ổn — nhưng cấu hình bị đóng băng 2 giờ, trong đó có "
            "khoảng 68 request mới đến. Chỗ trống hết rất nhanh, và mọi request sau đó bị chặn.",
            accent=BLOCK, h=0.56, fill=SOFT_RED)
    y += 0.76
    code(s, M, y, CW, 1.05, [
        "cần[a] = ⌈ tải[a] / (B · (1 − s)) ⌉       ← ĐÚNG, theo code",
        "cần[a] = ⌈ tải[a] · (1 + s) / B ⌉         ← SAI, từng viết nhầm trong slide và bản thảo",
        "",
        "với s = 0,20:   1/(1−0,2) = 1,25     còn     1+0,2 = 1,20",
    ], size=11.0, accents={0: GRN, 1: RED})
    y += 1.28
    callout(s, M, y, CW * 0.52,
            "Biên an toàn làm GIẢM dung lượng dùng được của một lightpath, "
            "chứ KHÔNG phóng to tải lên.",
            accent=GA, bold_prefix="Cách hiểu đúng.  ", h=0.58)
    callout(s, M + CW * 0.56, y, CW * 0.44,
            "Cực tiểu chính xác số lightpath — đúng hàm mục tiêu của paper tĩnh — "
            "là hàm mục tiêu SAI trong bối cảnh động.",
            accent=AMBER, h=0.58, fill=SOFT_AMB)
    d.notes(s,
            "Slide quan trọng nhất của phần 5. Nếu chỉ nhớ một slide, nhớ slide này.",
            ["Trái: số thật — 37,7 Gbps headroom cho 2 giờ với ~68 request mới đến.",
             "Phải: cùng arc đó với s = 0,20 — 36 lightpath, headroom gấp 10 lần.",
             "Khối mã giữa: nói thẳng rằng chúng tôi từng viết sai công thức này, "
             "và nêu cách kiểm: 80/(80×0,8) = 1,25 → 2 lightpath.",
             "Kết: đây là phát biểu nghiên cứu, không phải tinh chỉnh tham số."],
            "Bước ② — decode, và luật make-before-break.")

    # ── slide: decode + MBB
    s = d.page("VÒNG TRONG", "Decode — gán bước sóng theo make-before-break")
    y = BODY_Y
    callout(s, M, y, CW,
            "Khi chuyển cấu hình, phải BẬT lightpath mới TRƯỚC rồi mới TẮT lightpath cũ, "
            "để dịch vụ không bị đứt. Hệ quả: có một khoảnh khắc cả cũ lẫn mới CÙNG TỒN TẠI.",
            accent=GA, bold_prefix="Make-before-break.  ", h=0.58)
    y += 0.78
    code(s, M, y, CW * 0.52, 1.55, [
        "thời gian ──────────────────────────────►",
        "",
        "trước:    z⁰                    (175 LP)",
        "              ┌──────────────┐",
        "chuyển:       │  z⁰  +  q⁺   │ ◄── phải KHẢ THI",
        "              └──────────────┘",
        "sau:              z⁰ + q⁺ − q⁻   (cấu hình mới)",
    ], size=11.0, accents={4: AMB})
    code(s, M + CW * 0.56, y, CW * 0.44, 1.55, [
        "① ĐẶT CHỖ TRƯỚC mọi bước sóng z⁰ đang dùng,",
        "   KỂ CẢ những cái sẽ bị gỡ sau này",
        "",
        "② Gene TRÙNG HỆT lightpath của z⁰",
        "   → giữ nguyên, không sinh q⁺",
        "",
        "③ Gene còn lại → cấp bước sóng mới",
    ], size=10.5, accents={0: ACC, 3: ACC, 6: ACC})
    y += 1.95
    callout(s, M, y, CW,
            "Tài nguyên của z⁰ KHÔNG BAO GIỜ được giải phóng để lấy chỗ cho lightpath mới. "
            "Nhờ vậy bảng chiếm dụng luôn biểu diễn đúng trạng thái chuyển tiếp z⁰ + q⁺.",
            accent=OK, h=0.56, fill=SOFT_GRN)
    y += 0.70
    code(s, M, y, CW, 1.45, [
        "gene = (arc 3, đường quang 1, bước sóng = None)        đường = 3 sợi",
        "",
        "  sợi opt_1—opt_15 :  ██ ██ ·· ·· ██ ·· ·· ··",
        "  sợi opt_15—opt_6 :  ██ ·· ·· ██ ██ ·· ·· ··",
        "  sợi opt_6—opt_16 :  ·· ·· ·· ·· ██ ·· ██ ··",
        "                      ─────────────────────────",
        "  trống trên CẢ BA :   ✗  ✗  ✓  ✗  ✗  ✓  ✗  ✓      → chọn trong {2, 5, 7}",
    ], size=10.5, accents={6: GRN})
    d.notes(s,
            "Giải thích ràng buộc khó nhất của bài toán bằng hình.",
            ["Bắt đầu từ ý nghĩa vận hành của MBB: không được đứt dịch vụ.",
             "Trục thời gian trái: ô giữa là trạng thái chuyển tiếp, đó là cái phải khả thi.",
             "Ba bước phải: nhấn «kể cả những cái sẽ bị gỡ» — đây là chỗ dễ làm sai.",
             "Khối dưới: continuity bước sóng, phải trống ĐỒNG THỜI trên cả ba sợi."],
            "Chọn bước sóng nào trong ba cái còn trống?")

    # ── slide: chính sách chọn slot + hint
    s = d.page("VÒNG TRONG", "Chọn bước sóng nào — và vai trò THẬT của slot_hint")
    y = BODY_Y
    card(s, M, y, CW * 0.47, 1.15, "least_fragmentation  (mặc định)",
         "Chọn bước sóng có NHIỀU HÀNG XÓM ĐÃ BỊ CHIẾM nhất, để dồn các lightpath "
         "lại gần nhau và để lại khoảng trống liền mạch lớn.", accent=GA)
    card(s, M + CW * 0.51, y, CW * 0.49, 1.15, "Nếu không còn bước sóng chung",
         "Decode THẤT BẠI cho gene đó. Decoder KHÔNG tự đổi sang đường quang khác — "
         "việc đổi đường để dành cho đột biến.", accent=BLOCK)
    y += 1.32
    callout(s, M, y, CW,
            "Nếu decoder được phép đổi đường, nghiệm đã decode sẽ KHÔNG CÒN MÔ TẢ ĐÚNG "
            "nhiễm sắc thể sinh ra nó — và thứ hạng sẽ không phản ánh genotype.",
            accent=MUTED, icon="⇒", h=0.56, fill=PANEL)
    y += 0.76
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Vai trò thật của slot_hint — chỗ này từng bị mô tả sai", size=13.5,
         bold=True, color=INK, first=True, space_after=6)
    table(s, M, y + 0.34, CW, [
        ["Giai đoạn", "Hint có ảnh hưởng không?"],
        ["TÁI DÙNG CHÍNH XÁC — nhận ra gene là lightpath cũ của z⁰",
         "CÓ — đây là CHÌA KHOÁ. Nơi hint thật sự quan trọng"],
        ["Cấp mới, chính sách first_fit", "CÓ — hint được thử đầu tiên"],
        ["Cấp mới, chính sách least_fragmentation  (MẶC ĐỊNH)",
         "KHÔNG — quy tắc chọn là một thứ tự toàn phần"],
    ], [6.3, 5.8], font=11.0, row_h=0.44, bold_rows=(1,),
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    callout(s, M, y + 1.98, CW,
            "Với cấu hình mặc định, hint là CHÌA KHOÁ TÁI DÙNG, không phải gợi ý đặt chỗ.",
            accent=AMBER, h=0.50, fill=SOFT_AMB)
    d.notes(s,
            "Sửa một hiểu nhầm và giải thích một quyết định thiết kế.",
            ["Hai thẻ trên: chính sách chọn, và chuyện gì xảy ra khi hết chỗ.",
             "Hộp xám: lý do decoder không được tự ý đổi đường — tính nhất quán genotype/phenotype.",
             "Bảng ba dòng: nói thẳng rằng tài liệu trước mô tả sai mục này; "
             "hint chỉ quan trọng ở bước tái dùng."],
            "Bước ③ — validate.")

    # ── slide: validate
    s = d.page("VÒNG TRONG", "Validate — 11 nhóm ràng buộc, và vì sao phải đếm ĐỘ LỚN")
    y = BODY_Y
    table(s, M, y, CW * 0.56, [
        ["#", "Nhóm", "Kiểm gì", "Mới?"],
        ["1", "flow", "đường nối đúng nguồn–đích", ""],
        ["2", "capacity", "tải[a] ≤ số LP[a] × 50", ""],
        ["3", "mapping", "đường quang nối đúng hai đầu", ""],
        ["4", "spectrum", "không trùng (sợi, bước sóng)", ""],
        ["5", "MBB-spectrum", "z⁰ ∪ q⁺ cũng không chồng lấn", ""],
        ["6", "MBB-capacity", "trạng thái chuyển tiếp chở được", ""],
        ["7", "reconfiguration", "q⁺ + q⁻ ≤ ρ", ""],
        ["8", "decode", "không gene nào thất bại", ""],
        ["9", "transceiver", "mỗi router ≤ 100", "MỚI"],
        ["10", "MBB-transceiver", "z⁰ ∪ q⁺ cũng thoả trần", "MỚI"],
        ["11", "reroute", "demand đổi đường so với mốc trước", "MỚI"],
    ], [0.5, 2.0, 3.6, 0.8], font=10.0, row_h=0.295,
        aligns=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER],
        accent_col=3, accent_color=OK)
    bx = M + CW * 0.60
    bullets(s, bx, y - 0.04, CW * 0.40, 1.3, [
        ("Nhóm 1–10 là CỨNG:", 0, True),
        "vi phạm ⇒ nghiệm không khả thi.",
        ("Nhóm 11 là MỀM:", 0, True),
        "chỉ tính vào giá, không ảnh hưởng tính khả thi.",
    ], size=11.5, space_after=4)
    code(s, bx, y + 1.42, CW * 0.40, 1.3, [
        "điểm = (số vi phạm của 10 nhóm cứng)",
        "     + (dung lượng vượt)      / 80",
        "     + (transceiver vượt)     / 10",
        "     + (MBB-transceiver vượt) / 10",
    ], size=10.5)
    callout(s, bx, y + 2.85, CW * 0.40,
            "ĐẾM SỐ ràng buộc bị vi phạm KHÔNG tạo ra độ dốc. Một router vượt trần "
            "9 transceiver xếp hạng Y HỆT một router vượt 1 — chọn lọc không phân biệt "
            "được nghiệm gần sửa được với nghiệm vô vọng.",
            accent=AMBER, h=1.25, fill=SOFT_AMB)
    d.notes(s,
            "Danh mục ràng buộc + lý do có số hạng chia.",
            ["Bảng: không đọc hết. Dừng ở 9, 10, 11 — ba nhóm mới.",
             "Giải thích cứng/mềm: nhóm 11 chỉ tính tiền.",
             "Hộp vàng là lập luận quan trọng: cần GRADIENT chứ không chỉ cần ĐẾM.",
             "Nếu bị hỏi về hằng số 80: nó là hằng số cố định trong code, "
             "lựa chọn có nguyên tắc là chia cho B; nó chỉ đổi thứ tự giữa các nghiệm "
             "KHÔNG khả thi, không bao giờ cho nghiệm vi phạm vượt nghiệm hợp lệ."],
            "Bước ④ — xếp hạng.")

    # ── slide: xếp hạng
    s = d.page("VÒNG TRONG", "Xếp hạng — khả thi trước, mục tiêu sau")
    y = BODY_Y
    code(s, M, y, CW, 1.3, [
        "   NGHIỆM KHẢ THI:        ( 0 ,  giá mục tiêu ,  q⁺+q⁻ ,  chi phí trễ )",
        "   NGHIỆM KHÔNG KHẢ THI:  ( 1 ,  điểm vi phạm ,  giá mục tiêu ,  q⁺+q⁻ )",
        "                            ▲",
        "                            └── số 0 LUÔN nhỏ hơn số 1",
    ], size=12.0, accents={0: GRN, 1: RED, 3: ACC})
    y += 1.55
    callout(s, M, y, CW,
            "KHÔNG một lợi thế nào về mục tiêu đủ để một nghiệm vi phạm vượt lên trên "
            "một nghiệm hợp lệ. Khác hẳn cách «tổng có trọng số», nơi một hình phạt đủ nhỏ "
            "có thể làm nghiệm vi phạm thắng.",
            accent=GA, h=0.58)
    y += 0.78
    code(s, M, y, CW * 0.52, 0.85, [
        "giá = α × (số lightpath)",
        "    + γ × (q⁺ + q⁻)",
        "    + δ × (số demand bị đổi đường)",
        "",
        "mặc định   α = 1,  γ = 0,  δ = 0",
    ], size=11.5, accents={4: ACC})
    bullets(s, M + CW * 0.56, y - 0.04, CW * 0.44, 1.8, [
        ("Vì sao để γ = δ = 0:", 0, True),
        "với bộ trọng số đó, «giá» CHÍNH LÀ «số lightpath» — giống TỚI TỪNG BIT biểu thức của bản cũ.",
        "Nhờ vậy engine mới tái lập chính xác mô hình paper tĩnh, và mọi so sánh đều hợp lệ.",
        ("Hai số hạng kia vẫn được ĐO và GHI RA — chỉ là chưa tính tiền.", 0, True),
    ], size=11.0, space_after=4)
    y += 2.05
    callout(s, M, y, CW,
            "Nghiệm KHÔNG khả thi được giữ lại nhưng không bao giờ được đề bạt: một cấu hình "
            "không khả thi thường chỉ cách một nghiệm tốt ĐÚNG MỘT lần đổi đường — "
            "loại bỏ chúng sẽ làm đứt không gian tìm kiếm.",
            accent=TEAL, h=0.64)
    d.notes(s,
            "Giải thích cơ chế xếp hạng và một lựa chọn kỹ thuật tinh tế.",
            ["Bộ 4 số: so sánh theo thứ tự từ điển, giải thích bằng ví dụ nếu cần.",
             "Nhấn phần tử đầu 0/1 — đây là khác biệt thật với tổng có trọng số.",
             "γ = δ = 0: nói rõ đây là để GIỮ ĐỒNG NHẤT với bản cũ tới từng bit, "
             "không phải vì hai số hạng kia vô dụng.",
             "Hộp cuối: vì sao giữ nghiệm vi phạm trong quần thể."],
            "Bước ⑤ — toán tử di truyền.")

    # ── slide: toán tử
    s = d.page("VÒNG TRONG", "Toán tử: chọn lọc, lai ghép theo cấu trúc, đột biến hai tầng")
    y = BODY_Y
    card(s, M, y, CW * 0.47, 1.0, "Chọn lọc — đấu loại kích thước 3",
         "Bốc ngẫu nhiên 3 cá thể, lấy cá thể thứ hạng tốt nhất. Áp lực chọn lọc "
         "vừa phải — cá thể kém vẫn có cơ hội.", accent=TEAL)
    code(s, M, y + 1.14, CW * 0.47, 1.5, [
        "LAI GHÉP — cắt theo CẤU TRÚC bài toán",
        "",
        "① chọn một arc mục tiêu (vd arc[55])",
        "② tìm mọi demand đi qua arc đó (tối đa 8)",
        "③ HOÁN ĐỔI gene định tuyến của nhóm đó",
        "④ con thừa hưởng lightpath của cha chính",
        "   + lightpath của cha kia TRÊN ARC ĐÓ",
    ], size=10.5, accents={0: ACC})
    bullets(s, M, y + 2.80, CW * 0.47, 1.2, [
        "Các quyết định liên quan tới CÙNG MỘT ARC là một khối có nghĩa.",
        ("Sau lai ghép, định tuyến và lightpath có thể không khớp ⇒ repair BẮT BUỘC.", 0, True),
    ], size=11.0, space_after=4)
    bx = M + CW * 0.51
    table(s, bx, y, CW * 0.49, [
        ["Toán tử", "Tỉ lệ", "Làm gì"],
        ["guided", "50 %", "đổi đường CÓ TÍNH TOÁN"],
        ["grouped", "25 %", "đổi cả NHÓM demand chung một arc"],
        ["reroute", "15 %", "đổi đường một demand, ngẫu nhiên"],
        ["optical", "5 %", "đổi đường quang của một lightpath"],
        ["baseline_pull", "5 %", "kéo một gene về giống z⁰"],
    ], [1.7, 0.9, 3.4], font=10.5, row_h=0.33, bold_rows=(1,))
    callout(s, bx, y + 2.00, CW * 0.49,
            "Đây là tỉ lệ TRONG HỖN HỢP, không phải xác suất đột biến mỗi con. "
            "Xác suất thực của guided là 0,25 × 0,50 = 12,5 %.",
            accent=MUTED, icon="!", h=0.70, fill=PANEL)
    code(s, bx, y + 2.86, CW * 0.49, 1.35, [
        "guided — vì sao GA đạt được KHẢ THI",
        "",
        "① xếp arc theo mức đáng gỡ tải:",
        "   arc chạm router VƯỢT TRẦN transceiver TRƯỚC",
        "   (ở đó một lần đổi đường GỠ ĐƯỢC MỘT VI PHẠM)",
        "② thử đổi đường cho demand đi qua arc đó",
        "③ giữ tối đa 12 đề xuất tốt nhất",
    ], size=10.0, accents={0: ACC, 3: AMB})
    d.notes(s,
            "Cho thấy toán tử ở đây được thiết kế theo bài toán, không phải toán tử chuẩn.",
            ["Chọn lọc: ngắn, không cần dừng lâu.",
             "Lai ghép: nhấn «cắt theo arc» chứ không cắt ngẫu nhiên giữa chừng.",
             "Bảng tỉ lệ: đọc hộp xám ngay sau — đây là chỗ người nghe hay hiểu nhầm.",
             "guided là toán tử quan trọng nhất: nó là thứ kéo nghiệm về phía khả thi "
             "khi có ràng buộc transceiver. Hàm ước lượng nhanh dùng CHUNG công thức với repair."],
            "Hai cơ chế phụ: thích ứng và cận dưới.")

    # ── slide: thích ứng + cận dưới
    s = d.page("VÒNG TRONG", "Thích ứng độ đa dạng, churn, và cận dưới")
    y = BODY_Y
    code(s, M, y, CW * 0.47, 0.8, [
        "độ đa dạng = 0,65 × (tỉ lệ NST duy nhất)",
        "           + 0,35 × (tỉ lệ khác biệt đường đi)",
    ], size=11.0)
    table(s, M, y + 0.95, CW * 0.47, [
        ["Tình trạng", "Đột biến", "Nhập cư"],
        ["bình thường", "0,25", "0,08"],
        ["đa dạng < 0,45", "≥ 0,35", "≥ 0,10"],
        ["trì trệ ≥ 20 thế hệ", "≥ 0,45", "≥ 0,15"],
        ["trì trệ ≥ 60 thế hệ", "≥ 0,70", "≥ 0,25"],
        ["trì trệ ≥ 120 thế hệ", "≥ 0,90", "tối đa"],
    ], [2.4, 1.4, 1.4], font=10.5, row_h=0.31)
    callout(s, M, y + 3.05, CW * 0.47,
            "Cá thể nhập cư KHÔNG ngẫu nhiên hoàn toàn: chúng là nhiễu quanh nghiệm "
            "đương nhiệm rồi repair. Đây là khởi động lại CÓ KIỂM SOÁT.",
            accent=TEAL, h=0.80)
    bx = M + CW * 0.51
    code(s, bx, y, CW * 0.49, 0.8, [
        "churn = (mới + đã rời) / (sống sót + mới + đã rời)",
        "        dữ liệu thật: 25–33 %",
    ], size=11.0, accents={1: GRN})
    callout(s, bx, y + 0.95, CW * 0.49,
            "Mốc nào demand thay đổi nhiều thì nghiệm cũ kém liên quan hơn ⇒ cần thăm dò "
            "rộng hơn NGAY TỪ ĐẦU, không chờ tới khi trì trệ. Cơ chế churn chỉ NÂNG SÀN.",
            accent=AMBER, h=0.86, fill=SOFT_AMB)
    code(s, bx, y + 1.95, CW * 0.49, 1.55, [
        "CẬN DƯỚI — chạm là dừng, đã tối ưu",
        "",
        "theo LƯU LƯỢNG:",
        "   ⌈ Σ (băng thông × số hop tối thiểu) / B ⌉",
        "",
        "theo NGÂN SÁCH:",
        "   max(0, N₀ − ρ)          ← lấy MAX của hai cận",
    ], size=10.5, accents={0: ACC})
    callout(s, bx, y + 3.65, CW * 0.49,
            "Bản cũ CHỈ dùng cận thứ hai, tức giả định nghiệm tối ưu luôn có ÍT lightpath "
            "hơn z⁰ — đúng với bài toán tĩnh, SAI với bài toán động.",
            accent=BLOCK, bold_prefix="Lỗi đã sửa.  ", h=0.82, fill=SOFT_RED)
    d.notes(s,
            "Gom ba cơ chế phụ vào một slide để không làm loãng phần chính.",
            ["Bảng thích ứng: chỉ cần nói «GA tự tăng đột biến khi bí».",
             "Churn: nối lại với bảng ở phần 2 — 25–33 %.",
             "Cận dưới: nhấn lỗi đã sửa — bản cũ giả định tải không tăng, điều đó chỉ đúng khi tĩnh."],
            "Xong vòng trong. Giờ tới vòng ngoài — chỗ 12 mốc nối vào nhau.")
