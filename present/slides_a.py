"""Nội dung slide — phần A: mở đầu, bài toán động, dữ liệu, kiến trúc, GA lõi."""

from __future__ import annotations

from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from slide_kit import (
    AMBER, BLOCK, BODY, CW, GA, GREEDY, HEAD, INK, LINE, M, MONO, MUTED, NAVY,
    NAVY2, OK, PANEL, PAPER, SA, TEAL, W, WHITE, Y0, BODY_Y,
    bullets, callout, card, chevrons, code, legend, numbered_steps, para,
    picture, rect, runs, stat, table, textbox,
)


def dashed_v(slide, x, y0, y1, color=MUTED, width=1.0):
    """Nét đứt dọc — mốc tái tối ưu."""
    c = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y0), Inches(x), Inches(y1))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    try:
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    except Exception:
        pass
    return c


def build(d):
    # ====================================================================== 1
    d.title_slide(
        "Giải thuật di truyền cho tái tối ưu IP-over-EON với demand động",
        "Từ một bài toán tĩnh một lần giải sang vòng lặp tái tối ưu cuốn chiếu "
        "trên dòng thời gian 24 giờ, có mô phỏng chấp nhận yêu cầu giữa hai lần tối ưu.",
        [
            ("Mốc tái tối ưu trên 24 giờ quan sát", "12 × 2 giờ", GA),
            ("Request đến/rời theo Poisson", "2 036 request", OK),
            ("Lưu lượng bị chặn: trạng thái gốc → GA", "54,8 % → 5,2 %", BLOCK),
            ("Kiểm thử tự động, chạy không cần bộ dữ liệu", "304 test", TEAL),
        ],
        "Mạng 19 PoP · 29 router IP · 70 IP link vô hướng · 29 sợi quang\n"
        "Ba tầng: user–CDN (tham lam) · định tuyến IP + tầng quang (GA)",
    )
    d.notes(
        d.prs.slides[-1],
        "Đặt khung cho cả buổi: bài toán không còn là giải một lần, mà là giải "
        "lặp lại trên một dòng thời gian, và thước đo thành công đã đổi.",
        [
            "Mở bằng câu: bản trình bày cũ mô tả GA giải một instance tĩnh; "
            "hôm nay là GA chạy trên demand vào ra liên tục.",
            "Bốn con số bên phải là bốn điểm sẽ chứng minh dần: 12 mốc tối ưu, "
            "2 036 request, giảm chặn từ 54,8 % xuống 5,2 %, và 304 test.",
            "Nhấn mạnh ngay rằng 54,8 % là của trạng thái KHÔNG tối ưu (giữ nguyên "
            "cấu hình ban đầu y⁰) — đó là mốc so sánh xuyên suốt.",
            "Nói rõ ba tầng: tầng user–CDN dùng tham lam, hai tầng dưới dùng GA. "
            "Đây là quyết định thiết kế, không phải giới hạn kỹ thuật.",
        ],
        "Trước khi vào chi tiết, cần thấy rõ bài toán đã đổi ở đúng những chỗ nào "
        "so với bản GA tĩnh.",
    )

    # ====================================================================== 2
    s = d.page("BỐI CẢNH", "Bài toán đã thay đổi ở đâu so với bản GA tĩnh")
    rows = [
        ["Khía cạnh", "GA cũ — bài toán tĩnh", "GA mới — demand động"],
        ["Đầu vào", "1 file JSON instance cố định",
         "12 instance sinh từ luồng request 24 giờ"],
        ["Demand", "100–200, bất biến trong cả run",
         "374–412 đang sống; 16–22 % thay mới mỗi slot"],
        ["Trạng thái z⁰", "baseline cho sẵn trong file",
         "nghiệm của slot trước, nối chuỗi liên tục"],
        ["Ngân sách ρ", "hằng số 50",
         "ρ = ⌈r·|L₍ₙ₋₁₎|⌉, quét r ∈ {0,05 … 0,30}"],
        ["Hàm mục tiêu", "cực tiểu số lightpath",
         "lightpath + lưu lượng bị chặn (hai mục tiêu)"],
        ["Ràng buộc", "flow · capacity · spectrum · MBB · ρ",
         "thêm transceiver, MBB-transceiver, reroute"],
        ["Thước đo", "#LP, q⁺+q⁻, runtime",
         "thêm blocking (Gbps·giờ), LP-giờ, số slot held"],
        ["So sánh", "GA vs SA trên 6 instance tĩnh",
         "4 phương pháp trên cùng một dòng thời gian"],
    ]
    table(s, M, BODY_Y + 0.05, CW, rows, [2.1, 4.4, 5.6], font=11.5, row_h=0.345,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    callout(s, M, BODY_Y + 3.35, CW,
            "Phần lõi GA — biểu diễn nghiệm, repair, decode, validate, các toán tử — "
            "vẫn giữ nguyên. Cái mới nằm ở vòng ngoài: dữ liệu động, vòng lặp cuốn chiếu "
            "và cách đo kết quả.",
            accent=OK, fill=rgb_soft(OK), bold_prefix="Điều không đổi:  ", h=0.62)
    d.notes(
        s,
        "Cho người nghe một bảng đối chiếu để họ biết phần nào của bản trình bày cũ "
        "vẫn còn giá trị, phần nào đã bị thay.",
        [
            "Đọc theo cột: cột giữa là những gì bản trình bày cũ nói, cột phải là hiện trạng.",
            "Dòng quan trọng nhất là 'Trạng thái z⁰': trước đây z⁰ là dữ liệu đầu vào, "
            "bây giờ z⁰ là đầu ra của lần giải trước. Đây là thay đổi kéo theo mọi thứ khác.",
            "Dòng 'Hàm mục tiêu': cực tiểu số lightpath một mình là sai trong bối cảnh động, "
            "sẽ chứng minh bằng số ở phần kết quả.",
            "Nhấn khối xanh dưới cùng: lõi GA không bị viết lại — có 304 test bảo đảm "
            "hành vi cũ giữ nguyên đến từng bit khi tắt các tính năng mới.",
        ],
        "Bản đồ bảy phần của buổi trình bày.",
    )

    # ====================================================================== 3
    s = d.page("BẢN ĐỒ", "Bảy phần của bài trình bày")
    parts = [
        ("01 · Bài toán demand động", "Dòng thời gian, request vào ra, "
         "vì sao dùng tập request đang sống", GA),
        ("02 · Luồng dữ liệu", "Bộ sinh → 12 file CSV → StrictInstance mỗi slot", TEAL),
        ("03 · Kiến trúc ba tầng", "user–CDN tham lam; IP + quang do GA giải", OK),
        ("04 · Lõi GA", "Biểu diễn, repair, decode, validate, fitness, toán tử", SA),
        ("05 · Vòng lặp cuốn chiếu", "Nối chuỗi z⁰, ngân sách ρ, fallback, "
         "mô phỏng chấp nhận", GREEDY),
        ("06 · Kết quả", "Bốn phương pháp, quét ρ, quét biên an toàn", BLOCK),
        ("07 · Phát hiện & kết luận", "Ba lỗi mô hình, kiểm thử, cách chạy lại", INK),
    ]
    y = BODY_Y + 0.12
    for i, (title, desc, col) in enumerate(parts[:4]):
        card(s, M + i * (CW / 4 + 0.0) if False else M + i * ((CW - 0.3 * 3) / 4 + 0.3),
             y, (CW - 0.3 * 3) / 4, 1.55, title, desc, accent=col,
             title_size=12.5, body_size=11)
    y2 = y + 1.78
    for i, (title, desc, col) in enumerate(parts[4:]):
        card(s, M + i * ((CW - 0.3 * 2) / 3 + 0.3), y2, (CW - 0.3 * 2) / 3, 1.55,
             title, desc, accent=col, title_size=12.5, body_size=11)
    callout(s, M, y2 + 1.80, CW,
            "Phần 01–03 trả lời «dữ liệu vào ra thế nào», phần 04–05 trả lời «thuật toán "
            "chạy thế nào», phần 06–07 trả lời «kết quả ra sao và tin được đến đâu».",
            accent=GA, icon="▸", h=0.52)
    d.notes(
        s,
        "Cho người nghe biết trước cấu trúc để họ không bị lạc ở phần kỹ thuật dài.",
        [
            "Đọc nhanh bảy tiêu đề, dừng lại một câu ở phần 05 — đó là phần mới hoàn toàn "
            "so với bản trình bày cũ.",
            "Nói trước: ai chỉ quan tâm kết quả có thể nhảy thẳng tới phần 06.",
            "Nếu thời gian ngắn, bỏ phần 04 vì nó lặp lại bản trình bày cũ; "
            "giữ 01, 02, 05, 06.",
        ],
        "Bắt đầu phần 01 — bài toán demand động thực chất là gì.",
    )

    # ====================================================================== 4
    s = d.section(
        1, "Bài toán demand động",
        "Request đến và rời liên tục; mạng chỉ được phép tái cấu hình tại những "
        "mốc thời gian cố định.",
        ["Dòng thời gian 24 giờ và 12 mốc tái tối ưu",
         "Hai cách mô hình hoá demand — và vì sao chọn tập request đang sống",
         "Số liệu thật tại 12 mốc",
         "Luật giữa hai mốc: cấu hình đóng băng, phần không chở được bị chặn"],
        accent=GA)
    d.notes(
        s,
        "Chuyển sang phần mô tả bài toán.",
        ["Một câu dẫn: 'Điểm khác biệt duy nhất nhưng thay đổi mọi thứ là thời gian.'"],
        "Bắt đầu bằng bức tranh dòng thời gian.",
    )

    # ====================================================================== 5
    s = d.page("BÀI TOÁN ĐỘNG", "Dòng thời gian: 12 mốc tái tối ưu trên 24 giờ")
    x0, x1 = M + 0.45, W - M - 0.35
    axis_y = 4.35
    span = x1 - x0
    step = span / 12.0
    # vùng cửa sổ được tô sáng
    rect(s, x0 + 3 * step, 2.35, step, 2.45, fill=rgb_soft(GA))
    for n in range(13):
        x = x0 + n * step
        dashed_v(s, x, 2.30, axis_y + 0.08,
                 color=GA if n < 12 else LINE, width=1.1 if n < 12 else 1.0)
        if n < 12:
            tf = textbox(s, x - 0.33, axis_y + 0.30, 0.66, 0.26)
            para(tf, f"s{n:03d}", size=8.5, bold=True, color=GA,
                 align=PP_ALIGN.CENTER, first=True, space_after=0, line=1.0)
            tf2 = textbox(s, x - 0.33, axis_y + 0.52, 0.66, 0.24)
            para(tf2, f"{2 * n} h", size=8, color=MUTED, align=PP_ALIGN.CENTER,
                 first=True, space_after=0, line=1.0)
    # trục
    rect(s, x0 - 0.1, axis_y, span + 0.3, 0.035, fill=INK)
    rect(s, x1 + 0.20, axis_y - 0.06, 0.16, 0.16, fill=INK, shape=MSO_SHAPE.ISOSCELES_TRIANGLE,
         adj=None)
    tfa = textbox(s, x1 - 0.55, axis_y - 0.34, 1.3, 0.26)
    para(tfa, "thời gian", size=9.5, italic=True, color=MUTED, first=True,
         space_after=0, line=1.0)
    # mũi tên request đến (trên trục) và rời (dưới trục)
    arrivals = [0.55, 1.4, 2.1, 3.3, 4.25, 5.6, 6.4, 7.8, 8.6, 9.9, 10.7, 11.4]
    departs = [0.9, 1.9, 2.8, 3.8, 5.0, 6.0, 7.1, 8.2, 9.3, 10.2, 11.0, 11.8]
    for a in arrivals:
        rect(s, x0 + a * step, axis_y - 0.52, 0.09, 0.52, fill=OK,
             shape=MSO_SHAPE.UP_ARROW)
    for dp in departs:
        rect(s, x0 + dp * step, axis_y + 0.045, 0.09, 0.46, fill=BLOCK,
             shape=MSO_SHAPE.DOWN_ARROW)
    legend(s, M + 0.45, 5.18,
           [("request đến", OK), ("request rời", BLOCK),
            ("mốc tái tối ưu tₙ = 126 + 8n", GA),
            ("cửa sổ 2 giờ — cấu hình đóng băng", rgb_soft(GA))])
    # chú thích trên
    tf = textbox(s, M, BODY_Y, CW, 0.55)
    para(tf, "Mạng chỉ được tái cấu hình tại 12 mốc. Giữa hai mốc, cấu hình đứng yên "
             "trong khi request vẫn đến và rời tự do.",
         size=13.5, color=INK, first=True, space_after=0, line=1.1)
    callout(s, M, 5.72, CW * 0.485,
            "126 đơn vị 15 phút = 31,5 giờ khởi động để mạng đạt trạng thái ổn định; "
            "cửa sổ quan sát là 24 giờ sau đó.", accent=TEAL, icon="⏱", h=0.68, size=11.5,
            fill=rgb_soft(TEAL))
    callout(s, M + CW * 0.515, 5.72, CW * 0.485,
            "Slot s000 là bootstrap: nó dựng cấu hình đầu tiên từ y⁰ nên không bị ràng "
            "buộc ρ, và bị loại khỏi mọi bảng kết quả.", accent=GREEDY, icon="⚑",
            h=0.68, size=11.5, fill=rgb_soft(GREEDY))
    d.notes(
        s,
        "Dựng bức tranh thời gian trong đầu người nghe trước khi nói bất kỳ công thức nào.",
        [
            "Chỉ vào trục: mũi tên xanh lên là request đến, mũi tên đỏ xuống là request rời. "
            "Chúng xảy ra liên tục, không chờ thuật toán.",
            "Chỉ vào 12 nét đứt: đây là những thời điểm duy nhất mạng được phép mở hoặc "
            "tháo lightpath. Công thức tₙ = 126 + 8n, đơn vị 15 phút, nên khoảng cách là 2 giờ.",
            "Chỉ vào vùng tô xanh: trong suốt 2 giờ đó cấu hình đứng yên. Đây là nguồn gốc "
            "của hiện tượng chặn — sẽ nói kỹ ở slide sau.",
            "Giải thích 126: 31,5 giờ đầu là giai đoạn khởi động, ta không đo ở đó vì mạng "
            "chưa ổn định. Cửa sổ quan sát là 24 giờ tiếp theo, đánh số lại từ 0.",
            "Nói rõ s000 là slot bootstrap và bị loại khỏi kết quả — nếu không, "
            "người nghe sẽ thắc mắc vì sao bảng chỉ có 11 slot.",
        ],
        "Câu hỏi tiếp theo: tại mỗi mốc, 'demand' chính xác là gì?",
    )

    # ====================================================================== 6
    s = d.page("BÀI TOÁN ĐỘNG", "Hai cách mô hình hoá demand — và lựa chọn")
    cw2 = (CW - 0.40) / 2
    card(s, M, BODY_Y + 0.05, cw2, 2.25,
         "A · Ma trận snapshot gộp sẵn",
         "Bộ sinh đã có sẵn file snapshot: với mỗi cửa sổ, tổng băng thông "
         "giữa từng cặp (nguồn, đích) được cộng lại thành một ma trận.",
         accent=Y0, items=[
             "Instance nhỏ, nạp nhanh",
             "Mất danh tính từng request ⇒ không biết request nào bị chặn",
             "Không mô phỏng được việc request đến/rời giữa hai mốc",
             "Không tính được bảo toàn lưu lượng theo thời gian",
         ])
    card(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 2.25,
         "B · Tập request đang sống tại tₙ   ✓ đã chọn",
         "Lấy trực tiếp từ all_dynamic_requests.csv mọi request thoả "
         "arrival ≤ tₙ < end — giữ nguyên từng request riêng lẻ.",
         accent=GA, items=[
             "Giữ danh tính ⇒ đếm được chính xác request nào bị chặn và vì sao",
             "Mô phỏng được chấp nhận/từ chối trong cửa sổ 2 giờ",
             "Kiểm được bảo toàn: offered = carried + blocked",
             "Request bị chặn vẫn còn sống ⇒ được cứu ở lần tối ưu kế tiếp",
         ])
    code(s, M, BODY_Y + 2.52, cw2, 1.05, [
        "# dynamic/requests.py",
        "def active_at(self, t):",
        "    return [r for r in self.records",
        "            if r.arrival_time <= t < r.end_time]",
    ], size=10.5, accents={0: RGBColor_muted()})
    bullets(s, M + cw2 + 0.40, BODY_Y + 2.52, cw2, 1.15, [
        ("Sự kiện trong cửa sổ được sắp theo (thời điểm, rời trước đến, mã request) "
         "⇒ request rời giải phóng chỗ trước khi request đến tranh chấp cùng mốc.", 0),
        ("Request đến đúng tại tₙ₊₁ thuộc về cửa sổ sau, không thuộc cửa sổ n.", 0),
    ], size=11.5)
    callout(s, M, BODY_Y + 3.78, CW,
            "Vì request bị chặn vẫn nằm trong tập đang sống ở mốc kế tiếp, mọi đại lượng "
            "bảo toàn phải tính bằng Gbps·đơn-vị-thời-gian, không phải bằng số request.",
            accent=BLOCK, icon="⚠", h=0.58, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Giải thích một quyết định thiết kế quan trọng và lý do đằng sau, "
        "vì nó quyết định toàn bộ cách đo kết quả.",
        [
            "Bắt đầu từ cột trái: bộ sinh có sẵn ma trận snapshot, cách này tiện nhưng "
            "cộng gộp mất danh tính request.",
            "Chuyển sang cột phải: ta chọn giữ từng request. Chi phí là instance to hơn, "
            "nhưng đổi lại đo được blocking một cách có ý nghĩa.",
            "Đọc đoạn mã: điều kiện là arrival ≤ t < end, đóng bên trái, mở bên phải — "
            "nhờ vậy một request không bao giờ bị đếm hai lần ở hai cửa sổ liên tiếp.",
            "Nêu quy tắc thứ tự sự kiện: rời trước, đến sau. Nếu làm ngược lại, "
            "một request đến đúng lúc một request khác rời sẽ bị chặn oan.",
            "Khối đỏ là hệ quả dễ bị bỏ sót: một request bị chặn ở cửa sổ này vẫn sống "
            "và sẽ được định tuyến ở lần tối ưu sau. Vì thế không thể đếm 'số request bị "
            "chặn' như một đại lượng bảo toàn — phải đếm theo lưu lượng × thời gian.",
        ],
        "Với định nghĩa này, hãy xem con số thật tại 12 mốc.",
    )

    # ====================================================================== 7
    s = d.page("BÀI TOÁN ĐỘNG", "Số liệu thật tại 12 mốc tái tối ưu")
    rows = [
        ["Mốc", "t (đv)", "Đang sống", "Giữ lại", "Mới", "Rời", "% giữ", "Tải (Gbps)"],
        ["s000", "126", "374", "—", "—", "—", "—", "5 353"],
        ["s001", "134", "371", "303", "68", "71", "81,7 %", "5 403"],
        ["s002", "142", "371", "303", "68", "68", "81,7 %", "5 397"],
        ["s003", "150", "392", "305", "87", "66", "77,8 %", "5 673"],
        ["s004–s010", "158–206", "390–410", "319–349", "57–75", "58–73",
         "81,7–86,0 %", "5 575–5 865"],
        ["s011", "214", "412", "349", "63", "56", "84,7 %", "5 810"],
    ]
    table(s, M, BODY_Y + 0.05, CW, rows, [1.5, 1.2, 1.5, 1.3, 1.0, 1.0, 1.6, 1.9],
          font=11.5, row_h=0.36)
    y = BODY_Y + 2.65
    stat(s, M, y, 3.0, "16–22 %", "demand thay mới mỗi slot", color=GA, vsize=31)
    stat(s, M + 3.2, y, 3.0, "5,35–5,87 Tbps", "tổng tải — gần như phẳng",
         color=OK, vsize=25)
    stat(s, M + 6.4, y, 3.0, "2 036", "tổng số request trong 24 giờ", color=TEAL, vsize=31)
    stat(s, M + 9.6, y, 2.6, "~390", "demand mỗi lần GA giải", color=SA, vsize=31)
    callout(s, M, y + 1.42, CW,
            "Tổng tải gần như không đổi, nhưng mỗi slot có 16–22 % demand hoàn toàn mới. "
            "Nghĩa là số lightpath cần dùng thì ổn định, cái thay đổi là «đặt chúng ở đâu» — "
            "đúng loại bài toán mà ngân sách tái cấu hình ρ được thiết kế để điều tiết.",
            accent=GA, icon="◆", h=0.70)
    d.notes(
        s,
        "Chứng minh bằng số rằng đây là bài toán tái cấu hình chứ không phải bài toán "
        "mở rộng dung lượng.",
        [
            "Đọc cột 'Đang sống': dao động 371–412, rất ổn định.",
            "Đọc cột 'Tải': 5,35 đến 5,87 Tbps — chênh nhau chưa tới 10 %.",
            "Nhưng cột '% giữ' chỉ 78–86 %, tức mỗi slot có khoảng một phần năm demand "
            "là mới hoàn toàn.",
            "Kết luận quan trọng: nếu tải phẳng thì tổng số lightpath cần có cũng phẳng. "
            "Việc của thuật toán không phải là mở thêm thật nhiều lightpath, mà là dịch "
            "chúng sang đúng chỗ với chi phí tái cấu hình nhỏ nhất.",
            "Đây chính là lý do ρ — ngân sách thêm/bớt lightpath — là tham số trung tâm "
            "của cả nghiên cứu.",
        ],
        "Vậy điều gì xảy ra trong 2 giờ giữa hai mốc?",
    )

    # ====================================================================== 8
    s = d.page("BÀI TOÁN ĐỘNG",
               "Giữa hai mốc: cấu hình đóng băng, phần không chở được bị chặn")
    chevrons(s, M, BODY_Y + 0.05, CW, 0.56, [
        "GA giải tại tₙ", "Cấu hình Cₙ đóng băng", "Request đến → thử 10 đường ứng viên",
        "Vừa → nhận · Không vừa → chặn", "Tái tối ưu tại tₙ₊₁",
    ], fills=[GA, TEAL, OK, BLOCK, GA], size=11)
    y = BODY_Y + 0.88
    bullets(s, M, y, CW * 0.55, 1.95, [
        ("Số lightpath trên mỗi IP link bị khoá — không mở thêm được dù có chỗ trống "
         "trên sợi quang.", 0),
        ("Một request được nhận trên đường ứng viên hạng thấp nhất mà MỌI chặng đều "
         "còn chỗ.", 0),
        ("Hết 10 đường ứng viên ⇒ bị chặn, ghi nhận lý do, và không thử lại cho tới "
         "lần tối ưu kế tiếp.", 0),
        ("Request bị chặn không để lại dấu vết: chỗ đã đặt tạm ở tầng peering được "
         "hoàn lại.", 0),
    ], size=12.5)
    code(s, M + CW * 0.58, y, CW * 0.42, 1.30, [
        "# điều kiện nhận trên từng chặng",
        "arc_load[a] + b  ≤  lp_count[a] × 50 − 1e-9",
        "",
        "# lp_count KHÔNG đổi trong cả cửa sổ",
    ], size=11, accents={0: RGBColor_muted(), 3: RGBColor_muted()})
    callout(s, M + CW * 0.58, y + 1.45, CW * 0.42,
            "offered = carried + blocked\nđúng tới 1e-6 ở mọi cửa sổ",
            accent=OK, icon="✓", h=0.68, size=12, fill=rgb_soft(OK))
    y2 = y + 2.12
    tf = textbox(s, M, y2, CW, 0.3)
    para(tf, "Bốn lý do chặn được tách riêng, không gộp chung", size=12.5, bold=True,
         color=INK, first=True, space_after=0, line=1.0)
    reasons = [
        ("capacity", "IP link đã kín trong giới hạn lightpath đang có", BLOCK),
        ("peering", "Điểm kết nối của hypergiant hết băng thông", GREEDY),
        ("transceiver", "Router hết bộ thu phát để mở lightpath", SA),
        ("wavelength", "Không còn bước sóng chung trên đường quang", TEAL),
    ]
    bw = (CW - 0.25 * 3) / 4
    for i, (name, desc, col) in enumerate(reasons):
        card(s, M + i * (bw + 0.25), y2 + 0.34, bw, 0.92, name, desc, accent=col,
             title_size=12, body_size=10.5)
    callout(s, M, y2 + 1.38, CW,
            "Tách bốn lý do là bắt buộc: phương pháp tham lam không bao giờ tháo lightpath "
            "nên sẽ bò dần lên trần transceiver và bắt đầu chặn vì lý do đó — "
            "gộp vào «capacity» sẽ che mất hiện tượng này.",
            accent=MUTED, icon="▸", h=0.56, fill=PANEL)
    d.notes(
        s,
        "Định nghĩa chính xác luật chơi giữa hai mốc — đây là nơi sinh ra đại lượng "
        "blocking mà cả phần kết quả dựa vào.",
        [
            "Đi theo dải mũi tên từ trái sang phải một lượt.",
            "Nhấn điểm cốt lõi: lp_count bị khoá. Mạng có thể còn bước sóng trống, "
            "còn transceiver, nhưng vẫn chặn — vì không ai được phép cấu hình lại.",
            "Đọc điều kiện nhận: phải thoả trên MỌI chặng của đường, không phải chặng tệ nhất.",
            "Giải thích vì sao 'không thử lại': nếu cho thử lại liên tục thì kết quả phụ "
            "thuộc tần suất thử, không còn là tính chất của cấu hình.",
            "Khối xanh bảo toàn: đây là bất biến ta kiểm trong test. Nếu nó vỡ thì bộ mô "
            "phỏng sai, không phải thuật toán sai.",
            "Bốn lý do chặn: nói trước rằng ở phần kết quả sẽ thấy tham lam chặn vì "
            "transceiver còn GA thì không.",
        ],
        "Để dựng được bài toán mỗi slot, trước hết phải biết dữ liệu đến từ đâu.",
    )

    # ====================================================================== 9
    s = d.section(
        2, "Luồng dữ liệu",
        "Từ 12 file CSV của bộ sinh đến một StrictInstance mà GA giải được, "
        "lặp lại 12 lần.",
        ["Bộ sinh dữ liệu và 12 file CSV bắt buộc",
         "Luồng đầu-cuối: CSV → package dynamic/ → StrictInstance → GA",
         "Những trường mới của StrictInstance (schema v3)",
         "Mô hình link vô hướng và dung lượng hiệu dụng 50 Gbps",
         "Cấu hình ban đầu y⁰ và việc tự gán bước sóng"],
        accent=TEAL)
    d.notes(
        s, "Chuyển sang phần dữ liệu.",
        ["Câu dẫn: 'Thuật toán chỉ tốt bằng instance mà ta dựng cho nó.'"],
        "Bắt đầu từ nguồn: bộ sinh dữ liệu.",
    )

    # ===================================================================== 10
    s = d.page("DỮ LIỆU", "Bộ sinh dữ liệu và 12 file CSV bắt buộc")
    groups = [
        ("Topology / Nodes", TEAL, [
            "ip_nodes.csv — 29 router, vai trò, số transceiver",
            "optical_nodes.csv — 19 PoP quang",
        ]),
        ("Topology / Links", TEAL, [
            "initial_ip_links.csv — 70 IP link vô hướng",
            "optical_physical_links.csv — 29 sợi quang, độ dài km",
        ]),
        ("Topology / Mapping", OK, [
            "ip_optical_collocation.csv — router nằm ở PoP nào",
            "cdn_ip_peering.csv — điểm kết nối của từng hypergiant",
            "end_user_ip_mapping.csv — router phục vụ người dùng",
        ]),
        ("Topology / Candidate_Paths", GA, [
            "candidate_ip_paths.csv — 10 đường IP cho mỗi (scope, nguồn, đích)",
            "candidate_optical_paths.csv — đường quang của mỗi IP link",
        ]),
        ("Topology / Lightpaths", SA, [
            "baseline_optical_lightpaths.csv — 154 bản ghi lightpath gốc",
        ]),
        ("Traffict", GREEDY, [
            "all_initial_ip_lightpath_loads.csv — tải gốc ⇒ y⁰ = 175 lightpath",
            "all_dynamic_requests.csv — 2 036 request, giờ đến và giờ rời",
        ]),
    ]
    cw3 = (CW - 0.30 * 2) / 3
    for i, (name, col, files) in enumerate(groups):
        r, c = divmod(i, 3)
        card(s, M + c * (cw3 + 0.30), BODY_Y + 0.05 + r * 1.68, cw3, 1.52,
             name, None, accent=col, title_size=12.5, items=files, body_size=10.5)
    callout(s, M, BODY_Y + 3.48, CW * 0.62,
            "Thêm 3 file tuỳ chọn (snapshot_windows, h_snapshot_demands, "
            "all_initial_routing) chỉ dùng trong test đối chiếu — pipeline chính "
            "không đọc chúng.",
            accent=MUTED, icon="▸", h=0.62, fill=PANEL, size=11.5)
    callout(s, M + CW * 0.645, BODY_Y + 3.48, CW * 0.355,
            "Thiếu file nào thì báo lỗi liệt kê ĐỦ mọi file thiếu và cả bốn nơi "
            "đã tìm — không im lặng rơi về dữ liệu mặc định.",
            accent=BLOCK, icon="⚠", h=0.62, fill=rgb_soft(BLOCK), size=11.5)
    d.notes(
        s,
        "Cho người nghe biết chính xác dữ liệu gồm những gì, để khi nói 'nạp dataset' "
        "họ hình dung được cụ thể.",
        [
            "Đi theo sáu nhóm thư mục, mỗi nhóm một câu.",
            "Dừng ở candidate_ip_paths: 10 đường cho mỗi cặp, và quan trọng là có khoá "
            "'scope' — demand của hypergiant dùng tập đường riêng, lưu lượng nền dùng tập 'BG'.",
            "Dừng ở all_dynamic_requests: đây là file duy nhất mang chiều thời gian. "
            "Mọi thứ còn lại là tĩnh.",
            "Nhấn khối đỏ: trước đây hàm phân giải đường dẫn im lặng rơi về dataset mặc định "
            "khi đường dẫn sai — tức là chạy nhầm dữ liệu mà không ai biết. Đã sửa: "
            "mỗi nguồn được cấu hình là nguồn có thẩm quyền.",
        ],
        "Từ 12 file này, dữ liệu đi qua những bước nào để thành bài toán GA giải được?",
    )

    # ===================================================================== 11
    s = d.page("DỮ LIỆU", "Luồng đầu-cuối: CSV → dynamic/ → StrictInstance → GA")
    y = BODY_Y + 0.05
    stages = [
        ("12 file CSV", "bộ sinh dữ liệu", TEAL,
         ["Topology tĩnh", "2 036 request", "y⁰ gốc"]),
        ("dynamic/", "tầng chuyển đổi", GA,
         ["paths · ids · timeline", "topology · requests", "peering · instance"]),
        ("StrictInstance", "bài toán của slot n", SA,
         ["70 arc chính tắc", "~390 demand", "z⁰ từ slot n−1"]),
        ("StrictGAEngine", "lõi GA", OK,
         ["repair → decode", "→ validate → rank", "8 000 eval/slot"]),
        ("FrozenConfig", "cấu hình đóng băng", GREEDY,
         ["lp_count mỗi arc", "allocations", "→ bộ mô phỏng"]),
    ]
    bw = (CW - 0.42 * 4) / 5
    for i, (name, sub, col, items) in enumerate(stages):
        bx = M + i * (bw + 0.42)
        rect(s, bx, y, bw, 2.15, fill=WHITE, line=LINE, line_w=0.75, radius=0.07,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, y, bw, 0.065, fill=col)
        tf = textbox(s, bx + 0.14, y + 0.22, bw - 0.28, 1.8)
        para(tf, name, size=13, bold=True, color=col, font=HEAD, first=True,
             space_after=2, line=1.0)
        para(tf, sub, size=10, italic=True, color=MUTED, space_after=7, line=1.0)
        for it in items:
            para(tf, "· " + it, size=10.5, color=INK, space_after=3, line=1.02)
        if i < 4:
            rect(s, bx + bw + 0.08, y + 0.92, 0.26, 0.22, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    # vòng lặp quay lại
    rect(s, M + 0.3, y + 2.42, CW - 0.6, 0.035, fill=GA)
    dashed_v(s, M + 0.3, y + 2.15, y + 2.44, color=GA)
    dashed_v(s, W - M - 0.3, y + 2.15, y + 2.44, color=GA)
    tfl = textbox(s, M + CW / 2 - 2.6, y + 2.50, 5.2, 0.3)
    para(tfl, "nghiệm của slot n trở thành z⁰ của slot n+1  —  lặp 12 lần",
         size=11.5, bold=True, color=GA, align=PP_ALIGN.CENTER, first=True,
         space_after=0, line=1.0)
    y2 = y + 2.98
    steps = [
        ("Phân giải & xác thực", "paths.py tìm dataset theo 4 mức ưu tiên, "
         "kiểm đủ 12 file"),
        ("Ánh xạ danh định", "ids.py đổi 'ip_13' → 13 theo hậu tố số; "
         "lưu digest để đối chiếu"),
        ("Dựng topology tĩnh", "topology.py: 70 arc chính tắc, 29 cạnh quang, "
         "11 arc nội bộ PoP, k đường quang"),
        ("Lấy tập request sống", "requests.py: active_at(tₙ) → ~390 bản ghi"),
        ("Gán peering tham lam", "peering.py: Algorithm 1 → mỗi request H có một "
         "điểm vào mạng"),
        ("Lắp instance", "instance.py: demand + z⁰ + tham số → StrictInstance, "
         "khẳng định z⁰ khả thi"),
    ]
    numbered_steps(s, M, y2, CW, steps, cols=3, box_h=0.76, gap_x=0.26, gap_y=0.12,
                   accent=TEAL, size=11.5)
    d.notes(
        s,
        "Đây là slide bản đồ của cả phần dữ liệu — người nghe nên nhớ đúng năm khối này.",
        [
            "Đọc năm khối từ trái sang phải, mỗi khối một câu ngắn.",
            "Nhấn mũi tên quay vòng ở dưới: đầu ra của GA ở slot n chính là z⁰ của slot n+1. "
            "Đây là điểm biến bài toán tĩnh thành chuỗi liên tục.",
            "Sáu bước đánh số ở dưới là nội dung của khối 'dynamic/'. Đi nhanh, "
            "dừng ở bước 5 và 6.",
            "Bước 5: tầng peering chạy TRƯỚC khi GA chạy, vì GA cần biết lưu lượng "
            "vào mạng ở đâu mới tính được tải trên IP link.",
            "Bước 6: trước khi giao cho GA, ta khẳng định z⁰ decode được và khả thi với "
            "khoảng cách tái cấu hình bằng 0. Một khẳng định này bắt được mọi lỗi "
            "nối chuỗi.",
        ],
        "Xem StrictInstance đã phải mở rộng những gì để chứa bài toán mới.",
    )

    # ===================================================================== 12
    s = d.page("DỮ LIỆU", "StrictInstance: trường cũ giữ nguyên, trường mới thêm vào")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 2.55, [
        "StrictInstance(",
        "  parameters, optical_nodes, optical_edges,",
        "  ip_nodes, ip_to_optical, ip_arcs,",
        "  optical_paths, demands, demand_paths,",
        "  baseline,",
        "",
        "  transceivers,        # {router: 100}",
        "  previous_routes,     # demand → đường đang chạy",
        "  objective_weights,   # alpha, gamma, delta",
        "  local_arcs,          # 11 arc nội bộ PoP",
        "  slot_index,          # 0..11",
        ")",
    ], size=11, accents={6: OK, 7: OK, 8: OK, 9: OK, 10: OK})
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 2.60, [
        ("transceivers — ràng buộc CỨNG. Mỗi lightpath tiêu 1 bộ thu phát ở mỗi đầu; "
         "mỗi router có 100.", 0),
        ("previous_routes — để đếm số demand bị đổi đường; ràng buộc MỀM, chỉ vào "
         "hàm mục tiêu.", 0),
        ("objective_weights — α·#LP + γ·(q⁺+q⁻) + δ·reroute. Mặc định α=1, γ=δ=0.", 0),
        ("local_arcs — 11 IP link nối hai router trong cùng một PoP: không đi qua "
         "sợi quang nào.", 0),
        ("slot_index — chỉ để truy vết và gieo hạt ngẫu nhiên theo slot.", 0),
    ], size=11.5)
    callout(s, M, BODY_Y + 2.95, CW,
            "Các trường mới chỉ được ghi vào JSON KHI khác mặc định. Nhờ vậy mọi instance "
            "tĩnh cũ vẫn cho đúng payload v2, đúng instance_hash như trước — "
            "fingerprint của các kết quả đã công bố không bị vô hiệu.",
            accent=OK, icon="✓", h=0.66, fill=rgb_soft(OK))
    code(s, M, BODY_Y + 3.70, CW * 0.52, 0.95, [
        "extras = _rolling_extensions(instance)   # {} khi mọi field mặc định",
        "if extras:",
        "    payload['schemaVersion'] = 3",
        "    payload.update(extras)",
    ], size=10.5)
    bullets(s, M + CW * 0.55, BODY_Y + 3.70, CW * 0.45, 0.95, [
        ("load_instance chấp nhận schemaVersion 2 và 3, từ chối 1 và 4.", 0),
        ("Có test glob toàn bộ datasets/ và results/instances/ khẳng định hash "
         "tái tạo đúng.", 0),
    ], size=11)
    d.notes(
        s,
        "Cho thấy việc mở rộng mô hình được làm theo cách không phá vỡ kết quả cũ.",
        [
            "Đọc khối mã: mười dòng trên là bản cũ, năm dòng xanh là phần thêm.",
            "transceivers là trường quan trọng nhất: bản GA cũ KHÔNG có ràng buộc này, "
            "và trên dữ liệu mới nó bị vi phạm thật — sẽ chứng minh ở phần phát hiện.",
            "objective_weights được thiết kế sao cho với giá trị mặc định, objective_cost "
            "bằng đúng float(total_lightpaths) tới từng bit. Không có nhánh if nào.",
            "Khối xanh và đoạn mã dưới: đây là mẹo giữ ổn định hash. Nếu ghi khoá mới "
            "vô điều kiện thì mọi instance cũ đổi hash và toàn bộ kết quả đã lưu mất "
            "hiệu lực đối chiếu.",
        ],
        "Tham số cụ thể của instance động khác hẳn bản trình bày cũ.",
    )

    # ===================================================================== 13
    s = d.page("DỮ LIỆU", "Tham số của instance động — thay cho bảng của bản cũ")
    rows = [
        ["Tham số", "Bản cũ (tĩnh)", "Bản mới (động)", "Ý nghĩa"],
        ["lightpathCapacityGbps", "100", "50,0", "100 Gbps × hệ số dùng 0,5"],
        ["rawLightpathCapacityGbps", "—", "100,0", "dung lượng thô, chỉ để truy vết"],
        ["maxIpLinkUtilization", "—", "0,5", "trần sử dụng của bộ sinh"],
        ["spectrumSlots", "120", "100", "số bước sóng trên mỗi sợi"],
        ["kPaths", "10", "10", "số đường IP ứng viên — không đổi"],
        ["rhoLimit", "50 cố định", "⌈r·|L₍ₙ₋₁₎|⌉", "ngân sách tái cấu hình theo slot"],
        ["linkModel", "directed", "undirected", "70 arc chính tắc thay vì 140 hop"],
        ["transceiversPerNode", "—", "100", "ràng buộc phần cứng mới"],
        ["seed", "caseSeed = 100042", "seed + 1000·n", "mỗi slot một quỹ đạo riêng"],
    ]
    table(s, M, BODY_Y + 0.05, CW * 0.70, rows, [2.5, 1.7, 1.9, 2.6], font=11, row_h=0.325)
    scale = [
        ("19", "PoP quang", TEAL), ("29", "router IP", GA),
        ("29", "sợi quang", SA), ("70", "IP link vô hướng", OK),
        ("11", "IP link nội bộ PoP", GREEDY), ("175", "lightpath của y⁰", BLOCK),
    ]
    tfh = textbox(s, M + CW * 0.735, BODY_Y + 0.05, CW * 0.265, 0.3)
    para(tfh, "QUY MÔ BÀI TOÁN", size=10.5, bold=True, color=GA, first=True,
         space_after=0, line=1.0)
    for i, (v, lbl, col) in enumerate(scale):
        r, c = divmod(i, 2)
        stat(s, M + CW * 0.735 + c * 1.75, BODY_Y + 0.45 + r * 1.00, 1.7, v, lbl,
             color=col, vsize=24, lsize=10)
    callout(s, M, BODY_Y + 3.52, CW,
            "Nạp 100 thay vì 50 sẽ cấp thiếu đúng một nửa số lightpath, và KHÔNG một test "
            "cũ nào bắt được lỗi đó — vì mọi ràng buộc vẫn thoả, chỉ là mạng bị thiếu "
            "dung lượng một cách im lặng. Vì vậy có một test riêng chỉ để khẳng định "
            "lightpathCapacityGbps == 50,0.",
            accent=BLOCK, icon="⚠", h=0.72, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Thay thế trực tiếp bảng tham số của bản trình bày cũ — mọi con số ở đó "
        "đều không còn đúng.",
        [
            "Nói thẳng: nếu ai đã xem bản cũ, hãy bỏ bảng tham số ở đó đi.",
            "Dòng đầu tiên là dòng dễ sai nhất: bộ sinh định nghĩa lightpath 100 Gbps nhưng "
            "chỉ cho dùng tới 50 %. Dung lượng hiệu dụng là 50, và đó là con số phải nạp.",
            "rhoLimit không còn là hằng số: nó tỉ lệ với kích thước cấu hình hiện tại, "
            "nên slot nào mạng lớn hơn thì được phép đổi nhiều hơn.",
            "linkModel undirected: giải thích ở slide sau.",
            "Cột quy mô bên phải: so với bản cũ (12 router, 32 arc), bài toán lớn hơn "
            "khoảng gấp đôi về số arc và gấp bốn về số demand.",
            "Khối đỏ là bài học: lỗi nguy hiểm nhất không phải lỗi làm chương trình "
            "chạy sai, mà lỗi làm chương trình chạy đúng trên một bài toán khác.",
        ],
        "Mô hình link vô hướng cần giải thích kỹ vì nó khác bản cũ.",
    )

    # ===================================================================== 14
    s = d.page("DỮ LIỆU", "Mô hình link vô hướng và dung lượng hiệu dụng")
    cw2 = (CW - 0.40) / 2
    card(s, M, BODY_Y + 0.05, cw2, 1.62, "Bản cũ · có hướng",
         "32 directed arc. Mỗi chiều của một liên kết là một thực thể riêng, "
         "có lightpath riêng, chiếm bước sóng riêng.",
         accent=Y0, title_size=13, body_size=11.5)
    card(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 1.62,
         "Bản mới · vô hướng   ✓ trung thành bộ sinh",
         "70 arc ở dạng chính tắc (min(u,v), max(u,v)). Một lightpath trên {u,v} "
         "mang 50 Gbps DÙNG CHUNG cho cả hai chiều.",
         accent=GA, title_size=13, body_size=11.5)
    code(s, M, BODY_Y + 1.90, cw2, 1.08, [
        "# một hop theo chiều nào cũng tính vào cùng một arc",
        "idx = arc_index.get((u, v)) or arc_index.get((v, u))",
        "load[idx] += demand.bandwidth",
    ], size=10.5, accents={0: RGBColor_muted()})
    bullets(s, M + cw2 + 0.40, BODY_Y + 1.86, cw2, 1.15, [
        ("Cạnh quang cũng vô hướng: 29 cạnh, mỗi lightpath chiếm 1 bước sóng trên "
         "mỗi cạnh nó đi qua.", 0),
        ("Nhờ chính tắc hoá, hai lightpath ngược chiều trên cùng sợi không còn rơi "
         "vào hai khoá chiếm dụng khác nhau.", 0),
    ], size=11.5)
    y = BODY_Y + 3.18
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Dung lượng hiệu dụng của một lightpath", size=13, bold=True, color=INK,
         first=True, space_after=0, line=1.0)
    boxes = [
        ("C = 100 Gbps", "dung lượng thô của một lightpath", Y0),
        ("u_max = 0,5", "trần sử dụng mà bộ sinh áp", GREEDY),
        ("B = C × u_max = 50 Gbps", "giá trị nạp vào lightpathCapacityGbps", GA),
    ]
    bw = (CW - 0.60 * 2) / 3
    for i, (t, sub, col) in enumerate(boxes):
        bx = M + i * (bw + 0.60)
        rect(s, bx, y + 0.36, bw, 0.84, fill=WHITE, line=col, line_w=1.4, radius=0.09,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        tfb = textbox(s, bx + 0.16, y + 0.50, bw - 0.32, 0.6)
        para(tfb, t, size=14, bold=True, color=col, font=HEAD, first=True,
             space_after=2, line=1.0)
        para(tfb, sub, size=10.5, color=MUTED, space_after=0, line=1.0)
        if i < 2:
            rect(s, bx + bw + 0.17, y + 0.68, 0.26, 0.20, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    callout(s, M, y + 1.34, CW,
            "Nhờ mô hình vô hướng, cấu hình ban đầu của ta đếm được đúng 175 lightpath — "
            "khớp từng con số với bộ sinh. Mô hình có hướng sẽ cho 350 và mọi so sánh "
            "về sau đều lệch.",
            accent=OK, icon="✓", h=0.58, fill=rgb_soft(OK))
    d.notes(
        s,
        "Giải thích một thay đổi mô hình nhỏ nhưng ảnh hưởng tới mọi con số về sau.",
        [
            "So sánh hai thẻ trên: bản cũ coi mỗi chiều là một thực thể, bộ sinh thì không.",
            "Đọc đoạn mã: chỉ có hàm tính tải phải rẽ nhánh. Toàn bộ phần còn lại của "
            "decoder và GA không đổi một dòng.",
            "Nhấn vì sao phải chính tắc hoá: trước khi sửa, hai lightpath ngược chiều trên "
            "cùng một sợi được ghi vào hai khoá khác nhau — tức là một xung đột bước sóng "
            "thật nhưng validator không thấy. Trên dữ liệu thật có 147 vi phạm kiểu này.",
            "Ba hộp dưới: đọc chậm. C là dung lượng thô, u_max là trần sử dụng, "
            "B là thứ duy nhất thuật toán được dùng.",
            "Chốt bằng con số 175: đây là bằng chứng mô hình của ta khớp bộ sinh.",
        ],
        "Cấu hình ban đầu y⁰ còn thiếu một thứ mà bộ sinh không cung cấp.",
    )

    # ===================================================================== 15
    s = d.page("DỮ LIỆU", "Cấu hình ban đầu y⁰ và việc tự gán bước sóng")
    cw2 = (CW - 0.40) / 2
    bullets(s, M, BODY_Y + 0.05, cw2, 2.00, [
        ("y⁰ đọc từ all_initial_ip_lightpath_loads.csv: tổng 175 lightpath "
         "trải trên 70 IP link.", 0),
        ("Mỗi lightpath lấy đường quang chỉ số 0 — đúng đường mà bộ sinh dùng.", 0),
        ("Nhưng baseline_optical_lightpaths.csv có 0/154 bản ghi mang chỉ số "
         "bước sóng.", 0, True, BLOCK),
        ("Ta phải tự gán: chọn bước sóng nhỏ nhất còn trống trên MỌI cạnh quang "
         "của đường (first-fit).", 0),
        ("First-fit luôn thành công: y⁰ dùng nhiều nhất 29/100 bước sóng trên một "
         "sợi, trung bình 12,6.", 0),
    ], size=12.5)
    code(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 2.00, [
        "# dynamic/instance.py — materialize_y0",
        "for lp in baseline_lightpaths:",
        "    edges = optical_edges_for(lp.path)",
        "    if not edges:           # arc nội bộ PoP",
        "        slot = LOCAL_SLOT   # = -1",
        "    else:",
        "        slot = first_free_common(edges)",
        "    allocations.append((arc, path, slot))",
    ], size=10.5, accents={0: RGBColor_muted(), 3: GREEDY, 4: GREEDY})
    y = BODY_Y + 2.28
    stats_row = [
        ("175", "lightpath trong y⁰", GA),
        ("29 / 100", "bước sóng cao nhất trên một sợi", TEAL),
        ("12,6", "bước sóng trung bình mỗi sợi", OK),
        ("0", "vi phạm phổ sau khi gán", SA),
    ]
    for i, (v, lbl, col) in enumerate(stats_row):
        stat(s, M + i * (CW / 4), y, CW / 4 - 0.2, v, lbl, color=col, vsize=28,
             lsize=10.5)
    callout(s, M, y + 1.05, CW,
            "Trước khi giao cho GA, ta chạy validator trên chính z⁰ và khẳng định: "
            "khả thi, khoảng cách tái cấu hình bằng 0, không có lỗi decode. "
            "Một khẳng định duy nhất này bắt được mọi lỗi nối chuỗi ở mọi ranh giới slot.",
            accent=OK, icon="✓", h=0.66, fill=rgb_soft(OK))
    callout(s, M, y + 1.84, CW,
            "Cấu hình y⁰ chính là phương pháp đối chứng «không tối ưu»: giữ nguyên 175 "
            "lightpath suốt 24 giờ. Nó sẽ cho tỉ lệ chặn 54,8 % — mốc để đo mọi cải thiện.",
            accent=Y0, icon="▸", h=0.62, fill=PANEL)
    d.notes(
        s,
        "Giải thích một khoảng trống của dữ liệu đầu vào và cách lấp nó mà không "
        "làm sai lệch bài toán.",
        [
            "y⁰ là cấu hình mạng đang chạy trước khi ta can thiệp. Nó có 175 lightpath.",
            "Vấn đề: bộ sinh cho biết lightpath nào tồn tại và đi đường nào, nhưng không "
            "cho biết chúng chiếm bước sóng nào. Mà decoder bắt buộc phải biết, vì "
            "make-before-break yêu cầu giữ nguyên tài nguyên của cấu hình cũ.",
            "Cách lấp: first-fit. Đọc đoạn mã, chú ý nhánh màu cam — arc nội bộ PoP "
            "không đi qua sợi quang nào nên không có bước sóng để gán; ta đánh dấu "
            "LOCAL_SLOT = −1.",
            "Bốn con số: first-fit an toàn vì mạng còn rất thoáng về phổ — "
            "cao nhất mới dùng 29 trên 100 bước sóng.",
            "Khối xanh: khẳng định z⁰ khả thi trước mỗi slot là chốt chặn rẻ nhất "
            "mà hiệu quả nhất trong toàn hệ thống.",
            "Khối xám cuối: nhắc rằng y⁰ cũng là một trong bốn phương pháp so sánh.",
        ],
        "Bài toán đã sẵn sàng. Ai giải tầng nào?",
    )

    # ===================================================================== 16
    s = d.section(
        3, "Kiến trúc ba tầng",
        "Tầng người dùng – CDN giải bằng tham lam; tầng định tuyến IP và tầng quang "
        "giải bằng GA.",
        ["Vì sao tách tầng user–CDN ra khỏi GA",
         "Algorithm 1 và điều kiện nhận nguyên văn của bộ sinh",
         "Giao diện giữa hai phần: tập demand có nguồn đích cụ thể"],
        accent=OK)
    d.notes(
        s, "Chuyển sang phần kiến trúc.",
        ["Câu dẫn: 'Không phải tầng nào cũng cần tới GA.'"],
        "Xem ba tầng và phân công cụ thể.",
    )

    # ===================================================================== 17
    s = d.page("KIẾN TRÚC", "Ba tầng và phân công thuật toán")
    y = BODY_Y + 0.05
    layers = [
        ("Tầng 1 · Người dùng – CDN", "THAM LAM (Algorithm 1)", GREEDY,
         "Mỗi request của hypergiant phải chọn một điểm kết nối (peering) để đi vào "
         "mạng. Chọn theo khoảng cách quang gần nhất còn đủ chỗ.",
         "Đầu ra: mỗi request có một cặp (nguồn, đích) cụ thể ở tầng IP."),
        ("Tầng 2 · Định tuyến IP", "GA — routing_genes", GA,
         "Mỗi demand chọn một trong 10 đường IP ứng viên. Tải cộng dồn trên từng "
         "IP link quyết định số lightpath cần mở.",
         "Đầu ra: tải trên 70 arc ⇒ số lightpath bắt buộc trên từng arc."),
        ("Tầng 3 · Tầng quang", "GA — lightpath genes", SA,
         "Mỗi lightpath chọn một đường quang ứng viên và một bước sóng, thoả "
         "make-before-break với cấu hình đang chạy.",
         "Đầu ra: cấu hình vật lý hoàn chỉnh (arc, đường quang, bước sóng)."),
    ]
    lh = 1.28
    for i, (name, algo, col, desc, out) in enumerate(layers):
        ly = y + i * (lh + 0.18)
        rect(s, M, ly, CW, lh, fill=WHITE, line=LINE, line_w=0.75, radius=0.05,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, M, ly, 0.08, lh, fill=col)
        tf = textbox(s, M + 0.28, ly + 0.16, 3.0, 1.1)
        para(tf, name, size=13.5, bold=True, color=INK, font=HEAD, first=True,
             space_after=4, line=1.0)
        badge = rect(s, M + 0.28, ly + 0.62, 2.55, 0.34, fill=col, radius=0.25,
                     shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        btf = badge.text_frame
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        btf.margin_left = btf.margin_right = Inches(0.06)
        para(btf, algo, size=10.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER,
             first=True, space_after=0, line=1.0)
        tf2 = textbox(s, M + 3.55, ly + 0.18, CW - 7.1, 1.1)
        para(tf2, desc, size=11.5, color=INK, first=True, space_after=0, line=1.08)
        tf3 = textbox(s, M + CW - 3.35, ly + 0.18, 3.1, 1.1)
        para(tf3, out, size=11, italic=True, color=col, first=True, space_after=0,
             line=1.08)
    callout(s, M, y + 3 * (lh + 0.18) + 0.06, CW,
            "Tầng 1 tách khỏi GA vì nó đã có lời giải tham lam trong chính bộ sinh, "
            "và vì nó phải chạy lại nhiều lần trong cửa sổ 2 giờ (mỗi lần có request "
            "đến/rời) — tần suất mà GA không thể đáp ứng.",
            accent=GREEDY, icon="▸", h=0.62, fill=rgb_soft(GREEDY))
    d.notes(
        s,
        "Làm rõ phân công và lý do, để không ai hỏi 'sao không dùng GA cho cả ba tầng'.",
        [
            "Đi từ trên xuống. Tầng 1 trả lời câu hỏi 'lưu lượng vào mạng ở đâu', "
            "tầng 2 trả lời 'đi đường nào', tầng 3 trả lời 'nằm trên bước sóng nào'.",
            "Cột phải của mỗi tầng là đầu ra — chính là đầu vào của tầng dưới. "
            "Ba tầng ghép lại thành một chuỗi, không phải ba bài toán độc lập.",
            "Lý do tách tầng 1, nói đủ hai vế: thứ nhất bộ sinh đã có sẵn thuật toán tham "
            "lam và ta muốn trung thành với nó; thứ hai tầng 1 phải chạy ở mọi sự kiện "
            "đến/rời trong cửa sổ, tức hàng trăm lần mỗi 2 giờ — GA không chạy được ở "
            "tần suất đó.",
            "Nếu ai hỏi về tính tối ưu: đúng là tách tầng thì mất tối ưu toàn cục. "
            "Đổi lại ta có một điểm so sánh công bằng với bộ sinh và với paper.",
        ],
        "Xem thuật toán tham lam của tầng 1 cụ thể là gì.",
    )

    # ===================================================================== 18
    s = d.page("KIẾN TRÚC", "Tầng user–CDN: Algorithm 1 tham lam")
    cw2 = (CW - 0.40) / 2
    steps = [
        ("Sắp demand", "giảm dần theo băng thông; phá hoà bằng mã request"),
        ("Duyệt peering", "tăng dần theo khoảng cách quang; phá hoà bằng mã CDN"),
        ("Kiểm điều kiện nhận", "đủ băng thông VÀ đủ transceiver"),
        ("Gán và cập nhật", "ghi nhận, trừ tài nguyên, chuyển demand kế tiếp"),
    ]
    numbered_steps(s, M, BODY_Y + 0.05, cw2, steps, cols=1, box_h=0.72, gap_y=0.12,
                   accent=GREEDY, size=12)
    code(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 1.55, [
        "# điều kiện nhận — nguyên văn của bộ sinh",
        "def accepts(allocated, new, p):",
        "    return (new <= p.capacity_gbps",
        "            and ceil(new / 50.0)",
        "                <= p.transceivers // 2)",
    ], size=10.5, accents={0: RGBColor_muted()})
    bullets(s, M + cw2 + 0.40, BODY_Y + 1.78, cw2, 1.65, [
        ("Hai vế đều cần: điểm kết nối phải còn băng thông, VÀ router phải còn đủ "
         "bộ thu phát để mở số lightpath tương ứng.", 0),
        ("Chia đôi vì mỗi lightpath tiêu một bộ thu phát ở mỗi đầu.", 0),
        ("Bản fork của ta thêm hai thứ mà cả hai bản gốc đều thiếu: TRẢ VỀ phép gán, "
         "và có thao tác GIẢI PHÓNG khi request rời.", 0, True),
    ], size=11.5)
    y = BODY_Y + 3.62
    stats_row = [
        ("0,776", "mức dùng cao nhất của một peering", GREEDY),
        ("0", "cặp (nguồn, đích) thiếu đường ứng viên", OK),
        ("12/12", "cửa sổ khớp cột alg1_feasible của bộ sinh", GA),
    ]
    for i, (v, lbl, col) in enumerate(stats_row):
        stat(s, M + i * (CW / 3), y, CW / 3 - 0.3, v, lbl, color=col, vsize=26,
             lsize=10.5)
    callout(s, M, y + 1.00, CW,
            "Có test đối chiếu bản fork với hàm gốc của bộ sinh: kết luận khả thi phải "
            "khớp từng bit trên cả 12 cửa sổ. Đây là thứ giữ cho bản fork không trôi "
            "khỏi bản gốc.",
            accent=OK, icon="✓", h=0.56, fill=rgb_soft(OK))
    d.notes(
        s,
        "Trình bày tầng tham lam đủ để người nghe tin rằng nó trung thành với bộ sinh.",
        [
            "Bốn bước bên trái là thuật toán. Nhấn phần phá hoà: demand sắp theo "
            "(−băng thông, mã), peering sắp theo (khoảng cách, mã CDN). "
            "Không có phá hoà xác định thì kết quả phụ thuộc thứ tự dòng trong CSV.",
            "Đọc điều kiện nhận từng vế. Vế thứ hai dễ bị quên: không chỉ cần băng thông, "
            "mà router hai đầu phải còn bộ thu phát.",
            "Nhấn dòng in đậm: bản gốc chỉ trả lời 'có khả thi không'. Ta cần biết "
            "'gán vào đâu' để tầng dưới dùng, và cần giải phóng khi request rời — "
            "nếu không, bộ mô phỏng sẽ rò rỉ tài nguyên theo thời gian.",
            "Ba con số: tầng này không phải nút thắt. Peering cao nhất mới dùng 78 %, "
            "và không có lỗ hổng đường đi nào.",
        ],
        "Sang phần lõi GA — phần nhiều người đã quen từ bản trình bày cũ.",
    )

    # ===================================================================== 19
    s = d.section(
        4, "Lõi GA",
        "Biểu diễn nghiệm, repair, decode, validate, fitness và các toán tử — "
        "phần lớn giữ nguyên, bổ sung những gì bài toán động đòi hỏi.",
        ["Bốn kiểu dữ liệu và vòng đời của chúng",
         "Chromosome hai phần: routing genes + lightpath genes",
         "Repair ba bước, nay có thêm biên an toàn",
         "Decode theo make-before-break nghiêm ngặt",
         "Validator: ba nhóm ràng buộc mới",
         "Fitness, toán tử và cấu hình"],
        accent=SA)
    d.notes(
        s, "Chuyển sang lõi thuật toán.",
        ["Câu dẫn: 'Phần này gần như giữ nguyên bản cũ — tôi sẽ chỉ rõ chỗ nào đã đổi.'"],
        "Bắt đầu từ bốn kiểu dữ liệu.",
    )

    # ===================================================================== 20
    s = d.page("LÕI GA", "Bốn kiểu dữ liệu và vòng đời", sub="giữ nguyên từ bản cũ")
    rows = [
        ["Object", "Nội dung", "GA biến đổi?"],
        ["StrictInstance", "Topology, demand, đường ứng viên, z⁰, dung lượng, "
         "bước sóng, ρ, transceiver, previous_routes", "Không — chỉ đọc"],
        ["StrictChromosome", "routing_genes + danh sách lightpath genes", "Có"],
        ["DecodedSolution", "Phép gán vật lý thực tế + số lần decode thất bại",
         "Tạo lại mỗi lần đánh giá"],
        ["ConstraintReport", "Khả thi, hàm mục tiêu, bộ đếm vi phạm, q⁺/q⁻, reroute",
         "Tạo lại mỗi lần đánh giá"],
    ]
    table(s, M, BODY_Y + 0.05, CW, rows, [2.6, 7.1, 2.6], font=11.5, row_h=0.50,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    y = BODY_Y + 2.50
    flow = ["Instance", "Chromosome", "Decoded", "Report"]
    chevrons(s, M + 1.5, y, CW - 3.0, 0.62, flow, fills=[Y0, GA, SA, OK], size=13)
    bullets(s, M, y + 0.95, CW, 1.6, [
        ("StrictInstance bất biến trong suốt một slot. Mọi chromosome trong cùng "
         "quần thể phải được diễn giải trên cùng một instance.", 0),
        ("Toán tử chỉ chạm StrictChromosome. DecodedSolution không bao giờ được lưu "
         "như một phần có thể sửa của chromosome — nó luôn được tái tạo từ genotype.", 0),
        ("ConstraintReport là kết quả đánh giá độc lập và là nguồn duy nhất của thứ hạng.", 0),
        ("MỚI: sang slot sau, instance được tạo lại bằng dataclasses.replace nên bộ nhớ "
         "đệm chữ ký baseline tự nhiên theo slot, không bao giờ cũ.", 0, True, OK),
    ], size=12.5)
    d.notes(
        s,
        "Thiết lập lại vòng đời dữ liệu — nội dung này giữ nguyên từ bản trình bày cũ.",
        [
            "Nếu khán giả đã xem bản cũ, đi nhanh slide này.",
            "Điểm duy nhất cần nhấn: ranh giới mutable/immutable. Instance chỉ đọc, "
            "chromosome mới là thứ GA sửa.",
            "Dòng xanh cuối cùng là điểm mới: mỗi slot ta tạo một instance mới bằng "
            "dataclasses.replace. Nhờ vậy bộ nhớ đệm gắn vào instance tự động hết hạn "
            "theo slot — không cần cơ chế vô hiệu hoá thủ công.",
            "Nhắc rằng cột 'Nội dung' của StrictInstance đã dài hơn bản cũ: thêm "
            "transceiver và previous_routes.",
        ],
        "Nửa thứ nhất của chromosome: routing genes.",
    )

    # ===================================================================== 21
    s = d.page("LÕI GA", "Chromosome phần 1: routing_genes", sub="giữ nguyên từ bản cũ")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.90, [
        "routing_genes = [3, 9, 7, 6, 3, 1, 2, 4, …]",
        "",
        "# demand d0",
        "gene  = routing_genes[0] = 3",
        "route = demand_paths[0][3]",
        "      = 1 → 8 → 11 → 9 → 7 → 2",
        "",
        "0 ≤ routing_genes[d] < len(demand_paths[d])",
    ], size=11.5, accents={2: RGBColor_muted(), 7: OK})
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 1.95, [
        ("Mỗi demand có đúng MỘT chỉ số đường trong chromosome.", 0),
        ("Gene là số nguyên chỉ mục, không phải danh sách node. Đường đầy đủ luôn "
         "được tra lại từ StrictInstance.", 0),
        ("Sai lầm thường gặp: coi chỉ số arc là mã node. Thực tế nó là vị trí trong mảng.", 0),
        ("Đổi một gene làm tải trên NHIỀU arc đổi theo ⇒ phải chạy lại repair.", 0),
    ], size=12)
    y = BODY_Y + 2.45
    callout(s, M, y, CW,
            "Khác bản cũ: với bài toán động, đường ứng viên được tra theo khoá "
            "(scope, nguồn, đích) — demand của hypergiant dùng tập đường của hypergiant đó, "
            "lưu lượng nền dùng tập «BG». Mỗi họ có đúng 10 đường.",
            accent=GA, icon="◆", h=0.62)
    y += 0.84
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Độ dài vector routing_genes theo slot", size=12.5, bold=True, color=INK,
         first=True, space_after=0, line=1.0)
    rows = [
        ["Bản cũ (tĩnh)", "Bản mới (động)"],
        ["100 phần tử, cố định suốt run",
         "374–412 phần tử, đổi mỗi slot theo tập request đang sống"],
    ]
    table(s, M, y + 0.36, CW * 0.66, rows, [3.0, 5.6], font=11.5, row_h=0.40,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    bullets(s, M + CW * 0.70, y + 0.34, CW * 0.30, 1.0, [
        ("Vì độ dài đổi, warm start phải CHIẾU nghiệm cũ sang không gian mới "
         "chứ không chép thẳng.", 0, True, SA),
    ], size=11.5)
    d.notes(
        s,
        "Ôn lại biểu diễn định tuyến và chỉ ra một khác biệt nhỏ nhưng quan trọng "
        "của bài toán động.",
        [
            "Đọc đoạn mã: gene bằng 3 nghĩa là chọn đường ứng viên thứ 3 của demand d0.",
            "Nhấn lại: chromosome chỉ giữ chỉ số, nên rất gọn; cái giá là mọi thứ "
            "phải tra ngược về instance.",
            "Điểm mới thứ nhất (khối xanh): đường ứng viên có thêm chiều 'scope'. "
            "Hai demand cùng cặp nguồn–đích nhưng khác hypergiant sẽ dùng hai tập "
            "đường khác nhau.",
            "Điểm mới thứ hai (bảng dưới): độ dài vector thay đổi giữa các slot vì "
            "tập request sống thay đổi. Đây là lý do không thể bê nguyên nghiệm slot "
            "trước sang slot sau — phải chiếu.",
        ],
        "Nửa thứ hai của chromosome: danh sách lightpath gene.",
    )

    # ===================================================================== 22
    s = d.page("LÕI GA", "Chromosome phần 2: LightpathGene và LOCAL_SLOT")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.30, [
        "LightpathGene(",
        "    ip_arc = 0,        # chỉ số arc chính tắc",
        "    optical_path = 0,  # chỉ số đường quang của arc đó",
        "    slot_hint = 47,    # gợi ý bước sóng, có thể None",
        ")",
    ], size=11.5)
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 1.35, [
        ("Danh sách có độ dài thay đổi: repair thêm, tái dùng hoặc cắt gene để khớp "
         "số lightpath bắt buộc.", 0),
        ("slot_hint chỉ là gợi ý — bước sóng thật chỉ xuất hiện sau decoder.", 0),
    ], size=12)
    y = BODY_Y + 1.60
    rect(s, M, y, CW, 2.05, fill=rgb_soft(GREEDY), radius=0.05,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, y, 0.08, 2.05, fill=GREEDY)
    tf = textbox(s, M + 0.30, y + 0.16, CW - 0.6, 0.35)
    para(tf, "MỚI · LOCAL_SLOT = −1 cho lightpath nội bộ PoP", size=14, bold=True,
         color=AMBER, font=HEAD, first=True, space_after=0, line=1.0)
    bullets(s, M + 0.30, y + 0.58, cw2 - 0.3, 1.35, [
        ("11 trong 70 IP link nối hai router nằm trong CÙNG một PoP quang.", 0, False, INK),
        ("Những link này không đi qua sợi quang nào ⇒ danh sách cạnh quang rỗng.", 0,
         False, INK),
        ("Bản cũ: hàm gán bước sóng trả về None ⇒ decode thất bại ⇒ "
         "KHÔNG nghiệm nào có thể khả thi.", 0, True, BLOCK),
    ], size=11.5, gcolor=AMBER)
    bullets(s, M + cw2 + 0.35, y + 0.58, cw2 - 0.3, 1.35, [
        ("Sửa: arc nội bộ nhận slot = −1, bỏ qua mọi kiểm tra phổ.", 0, False, INK),
        ("Nhưng vẫn tiêu 2 bộ thu phát và vẫn tính vào tổng số lightpath, "
         "vào q⁺ và q⁻.", 0, False, INK),
        ("Validator chấp nhận −1 cho arc nội bộ và TỪ CHỐI cho arc thường.", 0,
         False, INK),
    ], size=11.5, gcolor=AMBER)
    callout(s, M, y + 2.22, CW,
            "Đây là lỗi chặn đường đầu tiên khi chạy dữ liệu thật: 11/70 link bị ảnh hưởng, "
            "và vì tải luôn chạy qua ít nhất một trong số đó nên không một nghiệm nào "
            "có thể khả thi. Bộ sinh đã đánh dấu sẵn các link này bằng "
            "optical_link_id = 'local_collocation'.",
            accent=BLOCK, icon="⚠", h=0.70, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Ôn lại lightpath gene và trình bày lỗi mô hình đầu tiên phát hiện được "
        "khi chạy dữ liệu thật.",
        [
            "Phần trên giữ nguyên bản cũ: ba trường, độ dài thay đổi, slot_hint chỉ là gợi ý.",
            "Khối cam là nội dung mới. Kể như một câu chuyện gỡ lỗi: chạy lần đầu trên "
            "dữ liệu thật, mọi nghiệm đều infeasible, không hiểu vì sao.",
            "Nguyên nhân: 11 IP link nối hai router trong cùng một PoP. Về mặt vật lý "
            "chúng là cáp trong nhà trạm, không chiếm bước sóng nào. Nhưng hàm gán "
            "bước sóng nhận danh sách cạnh rỗng và trả None, bị hiểu là 'không cấp được'.",
            "Cách sửa phải cẩn thận: bỏ qua kiểm tra phổ nhưng KHÔNG bỏ qua transceiver "
            "và không bỏ khỏi phép đếm tái cấu hình. Một lightpath nội bộ vẫn là một "
            "lightpath thật.",
            "Nhấn chi tiết cuối: bộ sinh đã đánh dấu sẵn. Thông tin có trong dữ liệu, "
            "chỉ là ta chưa đọc tới.",
        ],
        "Vì sao GA tối ưu chromosome chứ không tối ưu trực tiếp các biến của mô hình toán.",
    )

    # ===================================================================== 23
    s = d.page("LÕI GA", "GA tối ưu chromosome, không tối ưu ma trận biến",
               sub="giữ nguyên từ bản cũ")
    cols = [
        ("GA trực tiếp thay đổi", GA, [
            "routing_genes[d]", "lightpath genes", "optical_path", "slot_hint"]),
        ("Pipeline suy ra", SA, [
            "tải trên từng IP arc", "số lightpath bắt buộc", "bước sóng thực tế",
            "q⁺ và q⁻"]),
        ("Biến của mô hình toán", OK, [
            "x · định tuyến IP", "y · số lightpath / đường", "z · phép gán",
            "q⁺ / q⁻ · thêm, tháo"]),
    ]
    bw = (CW - 0.80 * 2) / 3
    for i, (name, col, items) in enumerate(cols):
        bx = M + i * (bw + 0.80)
        rect(s, bx, BODY_Y + 0.05, bw, 2.45, fill=WHITE, line=LINE, line_w=0.75,
             radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, BODY_Y + 0.05, bw, 0.065, fill=col)
        tf = textbox(s, bx + 0.18, BODY_Y + 0.26, bw - 0.36, 2.1)
        para(tf, name, size=12.5, bold=True, color=col, font=HEAD, first=True,
             space_after=8, line=1.0)
        for it in items:
            para(tf, "· " + it, size=12, color=INK, space_after=7, line=1.02, font=MONO)
        if i < 2:
            rect(s, bx + bw + 0.26, BODY_Y + 1.18, 0.28, 0.22, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    bullets(s, M, BODY_Y + 2.72, CW, 1.6, [
        ("GA không giữ toàn bộ tensor x, y, z, q trong chromosome — chỉ giữ các lựa chọn.", 0),
        ("Repair và decoder chuyển genotype này thành các biến có ý nghĩa vật lý.", 0),
        ("Cách biểu diễn này thu nhỏ không gian tìm kiếm rất nhiều, nhưng bắt buộc "
         "phải repair và validate nghiêm ngặt — nếu không, nghiệm «đẹp» có thể "
         "không tồn tại trên phần cứng.", 0),
    ], size=12.5)
    callout(s, M, BODY_Y + 4.28, CW,
            "Hệ quả trong bài toán động: vì chromosome chỉ là lựa chọn, việc nối chuỗi "
            "giữa hai slot KHÔNG được chép chromosome — phải chép phép gán vật lý "
            "đã decode. Sẽ quay lại điểm này ở phần 05.",
            accent=SA, icon="◆", h=0.60, fill=rgb_soft(SA))
    d.notes(
        s,
        "Phân biệt quyết định trực tiếp với biến được suy ra — nền tảng để hiểu "
        "phần nối chuỗi ở sau.",
        [
            "Ba cột đọc từ trái sang phải: GA chỉ chạm cột trái, cột phải là thứ "
            "bài toán tối ưu quan tâm, cột giữa là cầu nối.",
            "Nhấn đánh đổi: không gian tìm kiếm nhỏ hơn rất nhiều, nhưng mỗi lần đánh giá "
            "phải chạy repair và decode — đắt hơn nhiều so với đánh giá một vector nhị phân.",
            "Khối tím cuối là lời báo trước quan trọng. Vì chromosome không mang phép gán "
            "vật lý, nếu nối chuỗi bằng cách chép chromosome thì sẽ mất thông tin. "
            "Đây là lỗi tinh vi nhất của cả dự án, sẽ nói kỹ ở phần 05.",
        ],
        "Quần thể ban đầu được tạo như thế nào.",
    )

    # ===================================================================== 24
    s = d.page("LÕI GA", "Khởi tạo quần thể và warm start giữa các slot")
    cw2 = (CW - 0.40) / 2
    tf = textbox(s, M, BODY_Y + 0.02, cw2, 0.3)
    para(tf, "Khởi tạo quanh z⁰  ·  giữ nguyên từ bản cũ", size=12.5, bold=True,
         color=INK, first=True, space_after=0, line=1.0)
    code(s, M, BODY_Y + 0.36, cw2, 1.55, [
        "population[0] = repair(copy(z⁰))   # neo",
        "",
        "child = copy(z⁰)",
        "child = perturb_routes(child, changes)",
        "if random() < .35:",
        "    child = mutate_optical(child)   # hai lần",
        "child = repair(child)",
        "child = novelize(child, retries=8)",
    ], size=10.5)
    bullets(s, M, BODY_Y + 2.30, cw2, 1.15, [
        ("75 % cá thể đổi đường của 1–4 demand; 25 % đổi 2–12 demand.", 0),
        ("Cá thể số 0 giữ nguyên z⁰ sau repair ⇒ luôn có điểm xuất phát gần "
         "trạng thái đang vận hành.", 0),
    ], size=11.5)
    tf2 = textbox(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 0.3)
    para(tf2, "MỚI · warm start từ slot trước", size=12.5, bold=True, color=SA,
         first=True, space_after=0, line=1.0)
    rect(s, M + cw2 + 0.40, BODY_Y + 0.36, cw2, 2.81, fill=rgb_soft(SA), radius=0.05,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    bullets(s, M + cw2 + 0.58, BODY_Y + 0.52, cw2 - 0.36, 2.5, [
        ("Nghiệm tốt nhất của slot n−1 được CHIẾU sang không gian của slot n, "
         "không chép thẳng.", 0, False, INK),
        ("Demand còn sống: giữ nguyên đường nếu đường đó vẫn nằm trong tập ứng viên; "
         "nếu không, lấy đường gần nhất.", 0, False, INK),
        ("Demand mới: để repair tự chọn.", 0, False, INK),
        ("Demand đã rời: bỏ khỏi vector.", 0, False, INK),
        ("Hạt giống được đưa vào quần thể ban đầu SAU khi repair, và được khử trùng.", 0,
         False, INK),
    ], size=11.5, gcolor=SA)
    callout(s, M, BODY_Y + 3.55, CW,
            "Khi không có hạt giống nào, hàm warm start trả về NGAY trước mọi lời gọi "
            "sinh số ngẫu nhiên. Nhờ vậy đường chạy mặc định rút đúng dãy ngẫu nhiên "
            "như trước khi có tính năng này — có test so sánh trạng thái bộ sinh "
            "ngẫu nhiên để chứng minh.",
            accent=OK, icon="✓", h=0.66, fill=rgb_soft(OK))
    callout(s, M, BODY_Y + 4.33, CW,
            "Warm start và resume loại trừ nhau về mặt cấu trúc: hàm run() đã rẽ nhánh "
            "theo trạng thái khôi phục, nên không cần thêm mã nào để bảo đảm điều đó.",
            accent=MUTED, icon="▸", h=0.56, fill=PANEL)
    d.notes(
        s,
        "Ôn lại khởi tạo và giới thiệu warm start — tính năng mới giúp GA không phải "
        "học lại từ đầu ở mỗi slot.",
        [
            "Cột trái giữ nguyên bản cũ: neo vào z⁰, đa số cá thể nhiễu nhẹ, "
            "một phần tư nhiễu rộng hơn.",
            "Cột phải là mới. Ý tưởng đơn giản: 80 % demand của slot này đã có ở slot trước, "
            "vậy nghiệm trước là điểm xuất phát rất tốt.",
            "Nhưng không chép thẳng được, vì tập demand đã đổi. Phải chiếu theo bốn quy tắc "
            "trong khung tím.",
            "Khối xanh là chi tiết kỹ thuật đáng nói với người làm nghiên cứu tái lập: "
            "thêm một tính năng mà không đổi dãy số ngẫu nhiên là điều kiện để chứng minh "
            "các kết quả cũ không bị ảnh hưởng. Một lần rút thừa thôi là mọi quyết định "
            "sau đó lệch hết.",
        ],
        "Repair — bước nối lựa chọn định tuyến với số lightpath bắt buộc.",
    )

    # ===================================================================== 25
    s = d.page("LÕI GA", "Repair bước 1–2: tải trên arc → số lightpath bắt buộc")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.35, [
        "for d, demand in enumerate(demands):",
        "    route = demand_paths[d][routing_genes[d]]",
        "    for (u, v) in zip(route, route[1:]):",
        "        a = arc_index[(u,v)] or arc_index[(v,u)]",
        "        load[a] += demand.bandwidth",
    ], size=11, accents={3: GA})
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 1.40, [
        ("Mỗi chặng trên đường nhận thêm trọn băng thông của demand.", 0),
        ("Tải là đại lượng DÙNG CHUNG: nhiều demand qua cùng arc thì cộng dồn. "
         "Lightpath phục vụ dung lượng của arc, không thuộc riêng demand nào.", 0),
    ], size=12)
    y = BODY_Y + 1.68
    rect(s, M, y, CW, 1.52, fill=rgb_soft(GA), radius=0.05,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tf = textbox(s, M + 0.30, y + 0.16, CW - 0.6, 0.4)
    runs(para(tf, "", size=16, first=True, space_after=0, line=1.0), [
        ("Bản cũ:   ", MUTED, True), ("required[a] = ⌈ load[a] / C ⌉", Y0, True),
        ("          Bản mới:   ", MUTED, True),
        ("required[a] = ⌈ load[a] / (B × (1 − s)) ⌉", GA, True),
    ], size=15, font=MONO)
    bullets(s, M + 0.30, y + 0.62, cw2 - 0.3, 0.85, [
        ("B = 50 Gbps là dung lượng hiệu dụng, không phải 100.", 0, False, INK),
        ("s là biên an toàn: nó LÀM GIẢM dung lượng dùng được của một lightpath xuống B×(1−s), chứ không phóng to tải.", 0, False, INK),
    ], size=11.5, gcolor=GA)
    bullets(s, M + cw2 + 0.35, y + 0.62, cw2 - 0.3, 0.85, [
        ("s = 0 cho đúng biểu thức cũ tới từng ký tự — có test trên 300 bộ tải "
         "ngẫu nhiên.", 0, False, INK),
        ("Cùng một hàm được dùng bởi repair VÀ hàm ước lượng nhanh, nên hai bên "
         "không bao giờ lệch nhau.", 0, False, INK),
    ], size=11.5, gcolor=GA)
    y2 = y + 1.78
    tf3 = textbox(s, M, y2, CW, 0.3)
    para(tf3, "Vì sao cần biên an toàn — đây là một phát biểu nghiên cứu, "
               "không phải tinh chỉnh kỹ thuật", size=12.5, bold=True, color=INK,
         first=True, space_after=0, line=1.0)
    bullets(s, M, y2 + 0.34, CW, 1.2, [
        ("Repair cấp ĐÚNG số lightpath mà tải hiện tại cần, không chừa một chỗ trống nào.", 0),
        ("Nhưng cấu hình bị đóng băng 2 giờ, trong khi request mới liên tục đến. "
         "Không có chỗ trống nghĩa là request mới đầu tiên đã bị chặn.", 0),
        ("Cực tiểu chính xác số lightpath — đúng hàm mục tiêu của paper — là hàm mục tiêu "
         "SAI trong bối cảnh động.", 0, True, BLOCK),
    ], size=12.5)
    d.notes(
        s,
        "Trình bày hai bước đầu của repair và giải thích vì sao phải thêm biên an toàn.",
        [
            "Bước 1 giữ nguyên bản cũ, trừ một dòng: tra arc theo cả hai chiều "
            "(dòng tô xanh) vì mô hình đã thành vô hướng.",
            "Bước 2 là chỗ đổi công thức. Đọc to cả hai vế để người nghe thấy khác biệt: "
            "mẫu số đổi từ C sang B×(1−s). Ví dụ kiểm chứng: 80 / (80×0,8) = 1,25 ⇒ 2 lightpath.",
            "Giải thích s bằng trực giác trước, bằng số sau: nếu cấp vừa khít, "
            "request mới đến trong cửa sổ không còn chỗ nào để vào.",
            "Nhấn câu in đậm cuối cùng — đây là một trong hai kết luận nghiên cứu chính "
            "của toàn bộ công việc này. Ở phần kết quả sẽ có số: thêm 7 % lightpath "
            "cắt một nửa lưu lượng bị chặn.",
            "Nếu có người hỏi 'sao không đặt s thật lớn': ở phần kết quả có vách đứng "
            "tại s = 0,20 — lớn quá thì repair đòi nhiều lightpath hơn ngân sách ρ "
            "cho phép, và chuỗi sụp.",
        ],
        "Bước 3 của repair: chuẩn hoá danh sách lightpath gene.",
    )

    # ===================================================================== 26
    s = d.page("LÕI GA", "Repair bước 3: chuẩn hoá danh sách lightpath gene",
               sub="giữ nguyên từ bản cũ")
    order = [
        ("Giữ exact z⁰", "ưu tiên gene trùng hệt baseline", OK),
        ("Giữ gene hiện có", "dùng gene của chromosome nếu còn thiếu", GA),
        ("Lấy lại z⁰", "tái chèn baseline gene chưa dùng", TEAL),
        ("Tạo mới", "75 % đường baseline / 25 % mọi đường; hint = None", SA),
        ("Cắt bớt", "bỏ LP thừa; arc không còn tải thì không giữ LP", BLOCK),
    ]
    bw = (CW - 0.22 * 4) / 5
    for i, (name, desc, col) in enumerate(order):
        bx = M + i * (bw + 0.22)
        rect(s, bx, BODY_Y + 0.05, bw, 1.55, fill=WHITE, line=LINE, line_w=0.75,
             radius=0.07, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        badge = rect(s, bx + bw / 2 - 0.19, BODY_Y + 0.18, 0.38, 0.38, fill=col,
                     shape=MSO_SHAPE.OVAL)
        btf = badge.text_frame
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        btf.margin_left = btf.margin_right = 0
        para(btf, str(i + 1), size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER,
             first=True, space_after=0, line=1.0)
        tf = textbox(s, bx + 0.12, BODY_Y + 0.64, bw - 0.24, 0.85)
        para(tf, name, size=12, bold=True, color=col, align=PP_ALIGN.CENTER,
             first=True, space_after=4, line=1.0)
        para(tf, desc, size=10.5, color=MUTED, align=PP_ALIGN.CENTER, space_after=0,
             line=1.03)
        if i < 4:
            rect(s, bx + bw + 0.02, BODY_Y + 0.70, 0.17, 0.18, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    y = BODY_Y + 1.82
    code(s, M, y, CW * 0.44, 0.62, [
        "bất biến sau repair:",
        "len(lightpaths trên arc a) == required[a]",
    ], size=11.5, accents={0: RGBColor_muted()})
    bullets(s, M + CW * 0.47, y - 0.04, CW * 0.53, 0.85, [
        ("Repair ĐỔI ĐỘ DÀI chromosome. Đây là nhiễm sắc thể độ dài thay đổi, "
         "không phải vector số lightpath cố định.", 0, True),
        ("Gene mới chưa có bước sóng thật: slot_hint để None.", 0),
    ], size=11.5)
    y2 = y + 0.98
    callout(s, M, y2, CW,
            "Thứ tự ưu tiên này chính là cơ chế thân thiện với make-before-break: "
            "càng tái dùng được nhiều phép gán của z⁰ thì q⁺ và q⁻ càng nhỏ, "
            "ngân sách ρ càng ít bị tiêu, và trạng thái chuyển tiếp càng dễ khả thi.",
            accent=OK, icon="✓", h=0.62, fill=rgb_soft(OK))
    callout(s, M, y2 + 0.80, CW,
            "Hệ quả quan trọng cho bài toán động: repair được phép tạo gene với "
            "slot_hint = None. Những gene này KHÔNG xuất hiện trong chữ ký baseline. "
            "Vì vậy khi nối chuỗi sang slot sau, phải lấy từ phép gán đã decode — "
            "nếu lấy từ danh sách gene thô, mọi lightpath như vậy sẽ biến mất khỏi z⁰.",
            accent=BLOCK, icon="⚠", h=0.80, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Ôn lại thứ tự ưu tiên của repair và chỉ ra hệ quả mà bài toán động phải "
        "xử lý riêng.",
        [
            "Đọc năm bước theo thứ tự. Ý tưởng xuyên suốt: ưu tiên tái dùng cái đang có "
            "trước khi tạo mới.",
            "Nhấn bất biến: sau repair, số lightpath trên mỗi arc bằng đúng số bắt buộc. "
            "Không thừa, không thiếu.",
            "Nhắc rằng repair đổi độ dài chromosome — đây là điểm khiến cài đặt khó hơn "
            "GA thông thường.",
            "Khối xanh: giải thích vì sao thứ tự này không tuỳ tiện mà phục vụ trực tiếp "
            "ràng buộc ρ.",
            "Khối đỏ là bẫy quan trọng nhất của phần nối chuỗi. Nói chậm: bước 4 tạo gene "
            "với hint = None. Những gene đó vẫn trở thành lightpath thật sau decode, "
            "nhưng chúng không có mặt trong chữ ký baseline. Nếu nối chuỗi từ danh sách "
            "gene, chúng biến mất khỏi z⁰ của slot sau, q⁻ bị đếm thiếu, và ρ bị tiêu "
            "sai. Sẽ quay lại ở phần 05 với một slide riêng.",
        ],
        "Sau repair, decoder đi tìm bước sóng thật.",
    )

    # ===================================================================== 27
    s = d.page("LÕI GA", "Decode: genotype → phenotype theo make-before-break nghiêm ngặt",
               sub="giữ nguyên từ bản cũ, bổ sung LOCAL_SLOT")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2 * 0.92, 1.05, [
        "LightpathGene(ip_arc=0, optical_path=0,",
        "              slot_hint=47)",
        "          ↓  decoder",
        "LightpathAllocation(ip_arc=0, optical_path=0,",
        "                    slot=47)",
    ], size=10.5, accents={2: GA})
    bullets(s, M + cw2 * 0.92 + 0.30, BODY_Y + 0.02, CW - cw2 * 0.92 - 0.30, 1.15, [
        ("slot_hint là ưu tiên; slot là dữ liệu vật lý thực tế mà decoder suy ra.", 0),
        ("Không được ghép allocations với genes theo chỉ số: decoder đưa các lightpath "
         "tái dùng từ baseline lên trước.", 0),
    ], size=11.5)
    y = BODY_Y + 1.52
    steps = [
        ("Reserve z⁰", "giữ toàn bộ cặp (sợi, bước sóng) mà baseline đang dùng", OK),
        ("Exact reuse", "gene trùng chữ ký baseline → giữ nguyên đường và bước sóng", GA),
        ("Chọn slot", "theo chính sách; hint chỉ thắng ở first_fit", TEAL),
        ("Ít phân mảnh", "chọn bước sóng liền kề vùng đã chiếm; phá hoà bằng chỉ số nhỏ", SA),
        ("Thất bại", "không còn bước sóng → decode_failures += 1 → infeasible", BLOCK),
    ]
    bw = (CW - 0.22 * 4) / 5
    for i, (name, desc, col) in enumerate(steps):
        bx = M + i * (bw + 0.22)
        rect(s, bx, y, bw, 1.32, fill=WHITE, line=LINE, line_w=0.75, radius=0.07,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, y, bw, 0.06, fill=col)
        tf = textbox(s, bx + 0.12, y + 0.20, bw - 0.24, 1.0)
        para(tf, f"{i + 1}. {name}", size=12, bold=True, color=col, first=True,
             space_after=4, line=1.0)
        para(tf, desc, size=10.5, color=MUTED, space_after=0, line=1.04)
    y2 = y + 1.50
    callout(s, M, y2, cw2,
            "Nếu lightpath mới không cấp được bước sóng TRONG KHI z⁰ vẫn tồn tại, "
            "nghiệm bị tính là decode failure và không được coi là khả thi. "
            "Decoder không âm thầm chuyển sang đường quang khác.",
            accent=BLOCK, icon="⚠", h=0.90, fill=rgb_soft(BLOCK), size=11.5)
    callout(s, M + cw2 + 0.40, y2, cw2,
            "MỚI: arc nội bộ PoP nhận slot = LOCAL_SLOT (−1) ngay ở bước gán, và mọi "
            "kiểm tra phổ — kể cả kiểm tra phổ ở trạng thái chuyển tiếp — bỏ qua giá trị "
            "này. Mọi phép đếm khác vẫn tính chúng như lightpath bình thường.",
            accent=GREEDY, icon="◆", h=0.90, fill=rgb_soft(GREEDY), size=11.5)
    callout(s, M, y2 + 1.04, CW,
            "Make-before-break nghiêm ngặt: z⁰ và cấu hình mới phải CÙNG TỒN TẠI trong "
            "pha chuyển tiếp. Không được giải phóng z⁰ trước rồi mới cấp cấu hình mới.",
            accent=GA, icon="◆", h=0.56)
    d.notes(
        s,
        "Giải thích nơi make-before-break thực sự được thực thi, và bổ sung xử lý "
        "arc nội bộ.",
        [
            "Trên cùng: phân biệt genotype và phenotype. slot_hint chỉ là mong muốn, "
            "slot là sự thật.",
            "Đi năm bước theo số. Bước 1 là bước định nghĩa make-before-break: ta đặt chỗ "
            "trước toàn bộ tài nguyên mà cấu hình cũ đang dùng, rồi mới tìm chỗ cho "
            "cấu hình mới trong phần còn lại.",
            "Bước 2 quan trọng về chi phí: gene trùng hệt baseline được tái dùng mà không "
            "sinh q⁺. Đây là lý do repair ưu tiên giữ gene baseline.",
            "Bước 5: thất bại thì ghi nhận chứ không tự ý đổi đường quang. Nếu decoder "
            "được phép đổi đường thì chromosome không còn mô tả đúng nghiệm nữa.",
            "Khối cam bên phải là phần mới — nhắc lại LOCAL_SLOT trong ngữ cảnh decoder.",
            "Khối xanh cuối: nhắc lại định nghĩa make-before-break bằng một câu, "
            "vì đây là ràng buộc đặc trưng của bài toán.",
        ],
        "Sau decode, validator độc lập tính mọi đại lượng và kết luận khả thi.",
    )

    # ===================================================================== 28
    s = d.page("LÕI GA", "Validator: bốn nhóm cũ, ba nhóm mới")
    y = BODY_Y + 0.02
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Các nhóm ràng buộc được kiểm độc lập sau mỗi lần decode", size=12.5,
         bold=True, color=INK, first=True, space_after=0, line=1.0)
    groups = [
        ("Định tuyến", "đường nối đúng nguồn–đích; mọi chặng là arc hợp lệ", Y0, False),
        ("Dung lượng IP", "load[a] ≤ số LP trên a × 50 Gbps", Y0, False),
        ("Ánh xạ", "đường quang nối đúng hai đầu của IP link", Y0, False),
        ("Phổ cuối", "không hai lightpath nào trùng (sợi, bước sóng)", Y0, False),
        ("Phổ MBB", "z⁰ ∪ q⁺ cũng không được chồng lấn", Y0, False),
        ("Dung lượng MBB", "trạng thái chuyển tiếp vẫn chở được lưu lượng", Y0, False),
        ("Tái cấu hình", "|q⁺| + |q⁻| ≤ ρ", Y0, False),
        ("Decode", "decode_failures = 0", Y0, False),
        ("Transceiver", "mỗi router ≤ 100 bộ thu phát — RÀNG BUỘC CỨNG", OK, True),
        ("Transceiver MBB", "trạng thái z⁰ ∪ q⁺ cũng phải thoả — tuỳ chọn", GREEDY, True),
        ("Reroute", "đếm demand bị đổi đường — ràng buộc MỀM, chỉ vào mục tiêu", SA, True),
    ]
    bw = (CW - 0.20 * 3) / 4
    for i, (name, desc, col, is_new) in enumerate(groups):
        r, c = divmod(i, 4)
        bx = M + c * (bw + 0.20)
        by = y + 0.36 + r * 0.95
        rect(s, bx, by, bw, 0.82, fill=rgb_soft(col) if is_new else WHITE,
             line=col if is_new else LINE, line_w=1.2 if is_new else 0.75,
             radius=0.07, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        tf2 = textbox(s, bx + 0.14, by + 0.11, bw - 0.28, 0.65)
        p = para(tf2, "", size=11.5, first=True, space_after=3, line=1.0)
        r1 = p.add_run()
        r1.text = name
        r1.font.size = Pt(11.5)
        r1.font.bold = True
        r1.font.name = BODY
        r1.font.color.rgb = col if is_new else INK
        if is_new:
            r2 = p.add_run()
            r2.text = "   MỚI"
            r2.font.size = Pt(8.5)
            r2.font.bold = True
            r2.font.name = BODY
            r2.font.color.rgb = col
        para(tf2, desc, size=10, color=MUTED, space_after=0, line=1.03)
    y2 = y + 0.36 + 3 * 0.95 + 0.14
    bullets(s, M, y2, CW * 0.56, 1.0, [
        ("Validator KHÔNG sửa lỗi. Nó chỉ kết luận khả thi/không và tạo điểm vi phạm.", 0),
        ("Transceiver vào cả cờ khả thi lẫn điểm vi phạm; reroute chỉ vào hàm mục tiêu.", 0),
    ], size=11.5)
    code(s, M + CW * 0.59, y2 - 0.06, CW * 0.41, 0.90, [
        "violation_score = Σ số vi phạm",
        "   + capacity_excess / 80    # độ lớn, không chỉ đếm",
        "   + transceiver_excess / 10",
    ], size=10.5, accents={1: RGBColor_muted(), 2: RGBColor_muted()})
    d.notes(
        s,
        "Liệt kê đầy đủ ràng buộc, phân biệt rõ nhóm cũ và nhóm mới.",
        [
            "Tám ô trắng là bản cũ — đọc lướt, người nghe đã biết.",
            "Ba ô có màu là mới. Dừng lại ở từng ô.",
            "Transceiver: bản GA cũ hoàn toàn không có ràng buộc này. Trên dữ liệu mới "
            "nó bị vi phạm thật — định tuyến đường ngắn nhất ngây thơ cần 113 bộ thu phát "
            "ở router ip_14 trong khi chỉ có 100. Không có ràng buộc này thì GA sẽ "
            "'thắng' bằng một nghiệm không tồn tại được trên phần cứng.",
            "Transceiver MBB: đây là lựa chọn mô hình của chúng tôi, KHÔNG có trong paper. "
            "Nó khắt khe hơn và gây ra hiện tượng slot bị giữ nguyên. Vì vậy nó được làm "
            "thành tuỳ chọn, bật/tắt bằng cờ dòng lệnh. Sẽ nói kỹ ở phần phát hiện.",
            "Reroute: mềm, chỉ ảnh hưởng xếp hạng chứ không làm nghiệm thành bất khả thi.",
            "Đọc công thức điểm vi phạm: chú ý hai số hạng chia — chúng tạo gradient theo "
            "ĐỘ LỚN vi phạm chứ không chỉ đếm số nơi vi phạm. Không có gradient này, "
            "GA không có hướng để đi từ nghiệm xấu sang nghiệm tốt.",
        ],
        "Từ báo cáo ràng buộc, GA xếp hạng các nghiệm.",
    )

    # ===================================================================== 29
    s = d.page("LÕI GA", "Fitness: ưu tiên khả thi, rồi so theo hàm mục tiêu có trọng số")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.95, [
        "objective_cost = (α · total_lightpaths",
        "                + γ · reconfiguration_distance",
        "                + δ · reroute_count)",
        "",
        "# khả thi",
        "rank = (0.0, objective_cost, distance, delay_cost)",
        "",
        "# không khả thi",
        "rank = (1.0, violation_score, objective_cost, distance)",
    ], size=11, accents={4: RGBColor_muted(), 7: RGBColor_muted()})
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, 2.00, [
        ("Mọi thứ hạng khả thi bắt đầu bằng 0,0 nên LUÔN tốt hơn mọi thứ hạng "
         "không khả thi.", 0),
        ("Không có đánh đổi giữa vi phạm và số lightpath — đây là lý do không dùng "
         "tổng có trọng số ở mức ngoài cùng.", 0),
        ("Trong lớp khả thi: ít lightpath trước, rồi ít tái cấu hình, rồi trễ thấp.", 0),
        ("violation_score chỉ để sắp xếp các nghiệm không khả thi, giữ cho chọn lọc "
         "vẫn có hướng đi.", 0),
    ], size=12)
    y = BODY_Y + 2.62
    rect(s, M, y, CW, 1.10, fill=rgb_soft(OK), radius=0.05,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, y, 0.08, 1.10, fill=OK)
    tf = textbox(s, M + 0.30, y + 0.14, CW - 0.6, 0.85)
    para(tf, "Vì sao thay total_lightpaths bằng objective_cost mà không đổi hành vi cũ",
         size=12.5, bold=True, color=OK, first=True, space_after=5, line=1.0)
    para(tf, "Với mặc định α = 1, γ = δ = 0:  1,0 × n chính xác với mọi số nguyên "
             "n < 2⁵³;  0,0 × m = 0,0;  x + 0,0 = x.  Do đó objective_cost CHÍNH LÀ "
             "float(total_lightpaths), cùng biểu diễn IEEE-754, cùng vị trí trong tuple. "
             "Không cần một nhánh if nào để kiểm tra «trọng số có phải mặc định không».",
         size=11.5, color=INK, space_after=0, line=1.08)
    callout(s, M, y + 1.28, cw2,
            "Có test so sánh với biểu thức cũ chép nguyên văn, trên ~500 tổ hợp ngẫu nhiên, "
            "khẳng định cả phép == lẫn repr() giống nhau — tức giống tới từng bit.",
            accent=OK, icon="✓", h=0.70, fill=rgb_soft(OK), size=11.5)
    callout(s, M + cw2 + 0.40, y + 1.28, cw2,
            "Khi γ hoặc δ khác 0, việc chạm cận dưới số lightpath KHÔNG còn đồng nghĩa "
            "tối ưu theo thứ hạng. Vì vậy điều kiện dừng sớm theo cận dưới bị khoá lại "
            "trong trường hợp đó.",
            accent=SA, icon="◆", h=0.70, fill=rgb_soft(SA), size=11.5)
    d.notes(
        s,
        "Giải thích cách mở rộng hàm mục tiêu mà không phá vỡ kết quả cũ.",
        [
            "Đọc hai tuple. Nhấn phần tử đầu tiên: 0,0 cho khả thi, 1,0 cho không khả thi. "
            "Python so sánh tuple từ trái sang phải nên không bao giờ có chuyện một nghiệm "
            "vi phạm ràng buộc lại xếp trên một nghiệm hợp lệ.",
            "Khác bản cũ: vị trí thứ hai không còn là total_lightpaths mà là objective_cost.",
            "Khung xanh giải thích vì sao đây không phải thay đổi hành vi: với trọng số "
            "mặc định, hai giá trị bằng nhau tới từng bit. Giải thích bằng ba đẳng thức "
            "số thực, chậm rãi.",
            "Vì sao phải cẩn thận đến thế: toàn bộ kết quả GA cũ đã được công bố và "
            "có fingerprint. Nếu thứ hạng đổi dù chỉ một chút, mọi so sánh với kết quả cũ "
            "mất hiệu lực.",
            "Khung tím bên phải là một hệ quả tinh tế: nếu bật trọng số tái cấu hình, "
            "GA không còn được phép dừng sớm khi chạm cận dưới số lightpath — vì cận đó "
            "không còn chứng nhận tối ưu.",
        ],
        "Thứ tự thực thi của một thế hệ.",
    )

    # ===================================================================== 30
    s = d.page("LÕI GA", "Thứ tự đầy đủ của một thế hệ", sub="giữ nguyên từ bản cũ")
    items = [
        ("Evaluate", "cache hoặc decode + validate"),
        ("Sort", "thứ hạng ưu tiên khả thi"),
        ("Update", "cập nhật best và bộ đếm trì trệ"),
        ("Measure", "tỉ lệ khả thi + độ đa dạng D"),
        ("Adapt", "điều chỉnh mutation và nhập cư"),
        ("Elite", "chép nguyên 10 % tốt nhất"),
        ("Immigrants", "khi trì trệ ≥ 20 thế hệ"),
        ("Variation", "chọn lọc → lai ghép → đột biến"),
        ("Normalize", "repair → khử trùng → tìm kiếm cục bộ*"),
        ("Next P", "đủ 20 cá thể thì thay quần thể"),
    ]
    numbered_steps(s, M, BODY_Y + 0.05, CW, items, cols=5, box_h=0.88, gap_x=0.22,
                   gap_y=0.16, accent=SA, size=11.5)
    y = BODY_Y + 2.10
    callout(s, M, y, CW,
            "Chromosome thay đổi qua các toán tử; topology, demand, đường ứng viên và z⁰ "
            "luôn bất biến trong suốt một slot.",
            accent=SA, icon="◆", h=0.52, fill=rgb_soft(SA))
    y += 0.74
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Vòng ngoài mới: thứ tự này nằm TRONG một slot", size=12.5, bold=True,
         color=GA, first=True, space_after=0, line=1.0)
    chevrons(s, M, y + 0.36, CW, 0.58, [
        "slot 0 · bootstrap", "slot 1", "slot 2", "…", "slot 11",
        "tổng hợp kết quả",
    ], fills=[GREEDY, GA, GA, GA, GA, OK], size=11.5)
    bullets(s, M, y + 1.08, CW, 0.95, [
        ("Mỗi slot chạy trọn một GA: 20 cá thể, ngân sách 8 000 lần đánh giá, "
         "tối đa 2 000 thế hệ.", 0),
        ("Hạt giống ngẫu nhiên của slot n là seed + 1000·n — nếu dùng chung một hạt, "
         "12 quỹ đạo tìm kiếm sẽ tương quan với nhau.", 0),
    ], size=12)
    d.notes(
        s,
        "Ôn lại vòng lặp GA và đặt nó vào đúng vị trí trong vòng lặp thời gian.",
        [
            "Mười bước ở trên là bản cũ, đi nhanh.",
            "Phần dưới là điều cần nhớ: toàn bộ mười bước đó là NỘI DUNG CỦA MỘT SLOT. "
            "Bên ngoài còn một vòng lặp 12 lần nữa.",
            "Nhấn chi tiết hạt giống: cộng 1000·n. Nếu mọi slot dùng chung một hạt, "
            "mà quần thể ban đầu lại gần giống nhau giữa các slot, thì 12 quỹ đạo tìm kiếm "
            "sẽ tương quan — và ta không còn biết kết quả đến từ thuật toán hay từ "
            "một dãy ngẫu nhiên may mắn.",
            "Nói rõ ngân sách: 8 000 lần đánh giá mỗi slot. Đo được 1,33 ms mỗi lần "
            "đánh giá trên quy mô này, nên ngân sách không phải nút thắt.",
        ],
        "Các toán tử biến dị cụ thể.",
    )

    # ===================================================================== 31
    s = d.page("LÕI GA", "Chọn lọc, lai ghép và đột biến hai tầng")
    cw3 = (CW - 0.30 * 2) / 3
    card(s, M, BODY_Y + 0.05, cw3, 1.45, "Chọn lọc đấu loại",
         "Lấy ngẫu nhiên 3 cá thể đã có thứ hạng, chọn cá thể có rank nhỏ nhất. "
         "Không chạy đánh giá trong lúc chọn.", accent=GA, title_size=12.5,
         body_size=11.5)
    card(s, M + cw3 + 0.30, BODY_Y + 0.05, cw3, 1.45, "Lai ghép định tuyến",
         "Hai điểm cắt: trao đổi một đoạn liên tiếp của routing_genes giữa hai cha mẹ.",
         accent=TEAL, title_size=12.5, body_size=11.5)
    card(s, M + 2 * (cw3 + 0.30), BODY_Y + 0.05, cw3, 1.45, "Lai ghép lightpath",
         "Nhóm lightpath gene theo ip_arc, trao đổi NGUYÊN NHÓM — tránh xé lẻ nhóm "
         "một cách tuỳ tiện.", accent=SA, title_size=12.5, body_size=11.5)
    y = BODY_Y + 1.68
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Đột biến hai tầng — hỗn hợp toán tử đã ĐỔI so với bản cũ", size=12.5,
         bold=True, color=INK, first=True, space_after=0, line=1.0)
    rows = [
        ["Toán tử", "Bản cũ", "Bản mới (profile «complete»)", "Dữ liệu bị thay"],
        ["guided", "—", "50 %", "định tuyến lại demand trên arc quá tải"],
        ["grouped", "—", "25 %", "đổi cả nhóm demand dùng chung một arc"],
        ["reroute", "45 %", "15 %", "một routing_genes[d]"],
        ["multi_reroute", "30 %", "— (đã thay bằng grouped)", "nhiều routing_genes[d]"],
        ["optical", "15 %", "5 %", "optical_path hoặc slot_hint của một LP"],
        ["baseline_pull", "10 %", "5 %", "kéo một LP gene về đúng gene của z⁰"],
    ]
    table(s, M, y + 0.34, CW * 0.80, rows, [2.1, 1.3, 2.9, 3.6], font=11, row_h=0.325,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT])
    bullets(s, M + CW * 0.825, y + 0.30, CW * 0.175, 2.3, [
        ("Tầng 1: random() < tỉ lệ đột biến thích ứng.", 0),
        ("Tầng 2: nếu có đột biến mới chọn toán tử.", 0),
        ("Ví dụ tỉ lệ cơ sở 0,25: xác suất thực tế của guided là 0,25 × 0,50 = 12,5 %.", 0),
    ], size=10.5)
    callout(s, M, y + 2.74, CW,
            "Sau đột biến, repair tính lại TOÀN BỘ tải và số lightpath bắt buộc. "
            "Vì thế chỉ sửa một số nguyên trong routing_genes vẫn có thể làm danh sách "
            "lightpath thay đổi rất nhiều.",
            accent=GA, icon="◆", h=0.58)
    d.notes(
        s,
        "Sửa lại phần toán tử của bản trình bày cũ — tỉ lệ 45/30/15/10 ở đó không còn đúng.",
        [
            "Ba thẻ trên giữ nguyên bản cũ, đi nhanh.",
            "Bảng dưới là phần phải sửa. Nói thẳng: ai nhớ con số 45/30/15/10 từ bản cũ "
            "thì hãy quên đi — đó là profile mặc định, còn nghiên cứu này chạy profile "
            "«complete».",
            "Hai toán tử mới quan trọng: guided chiếm 50 %. Nó không đổi đường ngẫu nhiên "
            "mà nhắm vào các arc đang quá tải hoặc router đang thiếu transceiver. "
            "Đây là lý do GA tìm được nghiệm khả thi trên bài toán có ràng buộc transceiver.",
            "grouped thay cho multi_reroute: thay vì đổi nhiều demand ngẫu nhiên, "
            "nó đổi cả nhóm demand đang dùng chung một arc — một bước đi có ý nghĩa "
            "cấu trúc hơn.",
            "Nhắc lại hai tầng xác suất, vì đây là chỗ người nghe hay nhầm: "
            "50 % không phải xác suất của guided trên mỗi con, mà là tỉ lệ trong hỗn hợp.",
        ],
        "Cơ chế chống hội tụ sớm và bộ nhớ đệm đánh giá.",
    )

    # ===================================================================== 32
    s = d.page("LÕI GA", "Thích ứng độ đa dạng và bộ nhớ đệm đánh giá",
               sub="giữ nguyên từ bản cũ")
    cw2 = (CW - 0.40) / 2
    tf = textbox(s, M, BODY_Y + 0.02, cw2, 0.3)
    para(tf, "D = 0,65 × tỉ lệ genotype duy nhất + 0,35 × tỉ lệ khác biệt đường",
         size=11.5, bold=True, color=GA, font=MONO, first=True, space_after=0, line=1.0)
    rows = [
        ["Điều kiện", "Đột biến", "Nhập cư"],
        ["Bình thường", "0,25", "0 trước khi trì trệ 20"],
        ["D < 0,45", "≥ 0,35", "tỉ lệ ≥ 0,10"],
        ["trì trệ ≥ 20", "≥ 0,45", "≥ 0,15 → 3/20"],
        ["trì trệ ≥ 60", "≥ 0,70", "≥ 0,25 → 5/20"],
        ["trì trệ ≥ 120", "≥ 0,90", "0,35 → 7/20"],
        ["mỗi 100 thế hệ trì trệ", "theo bậc", "khởi động lại ≥ 10/20"],
    ]
    table(s, M, BODY_Y + 0.36, cw2, rows, [2.6, 1.3, 2.2], font=11, row_h=0.325)
    bullets(s, M, BODY_Y + 2.72, cw2, 0.95, [
        ("Cá thể nhập cư được nhiễu quanh nghiệm tốt nhất rồi repair và khử trùng — "
         "không phải ngẫu nhiên hoàn toàn.", 0),
    ], size=11.5)
    tf2 = textbox(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 0.3)
    para(tf2, "Bộ nhớ đệm và ba bộ đếm khác nhau", size=12.5, bold=True, color=INK,
         first=True, space_after=0, line=1.0)
    rows2 = [
        ["Bộ đếm", "Ý nghĩa"],
        ["evaluation_requests", "mọi lần GA yêu cầu đánh giá một chromosome"],
        ["full_evaluations", "trượt cache: thực sự decode + validate"],
        ["cache_hits", "khoá đã có → dùng lại kết quả đã tính"],
    ]
    table(s, M + cw2 + 0.40, BODY_Y + 0.36, cw2, rows2, [2.6, 3.8], font=11,
          row_h=0.38, aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    code(s, M + cw2 + 0.40, BODY_Y + 1.90, cw2, 1.25, [
        "key = instance.chromosome_key(chrom)",
        "if key in cache: return cache[key]",
        "decoded = decoder.decode(chrom)",
        "report  = validator.evaluate(decoded)",
        "cache[key] = (decoded, report)",
    ], size=10.5)
    bullets(s, M + cw2 + 0.40, BODY_Y + 3.26, cw2, 0.90, [
        ("Ngân sách đánh giá chỉ đếm full_evaluations, không đếm cache hit.", 0),
        ("Cache hit KHÔNG phải bằng chứng GA đã hội tụ.", 0),
    ], size=11.5)
    callout(s, M, BODY_Y + 3.80, cw2,
            "MỚI: chữ ký baseline trước đây được dựng lại 3 lần mỗi lần đánh giá. "
            "Nay được đệm trên instance ⇒ nhanh hơn khoảng 2–3 lần, hành vi không đổi.",
            accent=OK, icon="✓", h=0.74, fill=rgb_soft(OK), size=11.5)
    d.notes(
        s,
        "Ôn lại hai cơ chế kỹ thuật của bản cũ và nêu một cải tiến hiệu năng.",
        [
            "Bảng trái: thang bậc chống hội tụ sớm. Đọc hai dòng đầu và dòng cuối là đủ.",
            "Nhấn: cá thể nhập cư không ngẫu nhiên hoàn toàn mà nhiễu quanh nghiệm tốt nhất, "
            "nên đây là khởi động lại có kiểm soát chứ không phải vứt bỏ tiến bộ.",
            "Bảng phải: ba bộ đếm. Người nghe hay nhầm 'số lần đánh giá' với 'số lần "
            "thực sự tính' — phân biệt rõ.",
            "Khối xanh cuối là cải tiến hiệu năng: hàm dựng chữ ký baseline bị gọi ba lần "
            "mỗi lần đánh giá và mỗi lần dựng lại một bộ đếm khoảng 300 phần tử. "
            "Đệm lại cho nhanh hơn 2–3 lần mà không đổi một chút hành vi nào.",
        ],
        "Cấu hình cụ thể dùng cho nghiên cứu động.",
    )

    # ===================================================================== 33
    s = d.page("LÕI GA", "Cấu hình GA dùng cho nghiên cứu động")
    cw2 = (CW - 0.40) / 2
    rows = [
        ["Tham số", "Giá trị", "Ghi chú"],
        ["population_size", "20", "như bản cũ"],
        ["evaluation_budget", "8 000", "mỗi slot; bản cũ để None"],
        ["max_generations", "2 000", "như bản cũ"],
        ["profile", "complete", "guided + grouped + resource crossover"],
        ["crossover_rate", "0,85", "như bản cũ"],
        ["mutation_rate", "0,25", "tỉ lệ cơ sở, sau đó thích ứng"],
        ["elite_ratio", "0,10", "2 cá thể / thế hệ"],
        ["tournament_size", "3", "như bản cũ"],
        ["decoder_policy", "least_fragmentation", "như bản cũ"],
        ["seed", "42 / 43 / 44  + 1000·n", "ba hạt giống × 12 slot"],
    ]
    table(s, M, BODY_Y + 0.05, cw2, rows, [2.4, 1.9, 2.5], font=10.5, row_h=0.295)
    rows2 = [
        ["Tham số MỚI", "Giá trị", "Vai trò"],
        ["capacity_safety_margin", "s ∈ [0; 0,30]", "biên an toàn khi tính số LP"],
        ["lower_bound_mode", "auto", "max(cận dòng chảy, cận tái cấu hình)"],
        ["warm_start_seeds", "nghiệm slot trước", "rỗng = hành vi cũ nguyên vẹn"],
        ["warm_start_policy", "project", "chiếu sang không gian demand mới"],
        ["retain_final_population", "True", "để lấy top-k làm hạt giống"],
        ["churn_ratio", "None", "nâng sàn đa dạng khi demand thay nhiều"],
        ["objective_weights", "α=1, γ=0, δ=0", "mặc định = hành vi cũ tới từng bit"],
        ["rho", "⌈r·|L₍ₙ₋₁₎|⌉", "slot 0 dùng RHO_UNLIMITED"],
        ["mbbTransceiverCheck", "tắt ở kết quả chính", "lựa chọn mô hình, xem phần 07"],
    ]
    table(s, M + cw2 + 0.40, BODY_Y + 0.05, cw2, rows2, [2.6, 1.9, 2.6], font=10.5,
          row_h=0.295)
    callout(s, M, BODY_Y + 3.45, CW,
            "Nguyên tắc xuyên suốt: MỌI tính năng mới mặc định TẮT, và khi tắt thì hành vi "
            "phải giống hệt bản cũ tới từng bit. Có một bộ ảnh chụp vàng (golden snapshot) "
            "ghi lại cả trạng thái bộ sinh số ngẫu nhiên, chụp TRƯỚC khi sửa bất kỳ dòng nào, "
            "để chứng minh điều đó.",
            accent=OK, icon="✓", h=0.72, fill=rgb_soft(OK))
    callout(s, M, BODY_Y + 4.28, CW,
            "Đo được 1,33 ms mỗi lần decode + validate ở quy mô này ⇒ 8 000 đánh giá × "
            "12 slot ≈ 13 phút chi phí decode thuần. Ngân sách tính toán không phải nút thắt.",
            accent=MUTED, icon="▸", h=0.54, fill=PANEL)
    d.notes(
        s,
        "Thay bảng cấu hình của bản cũ và nêu nguyên tắc kỹ thuật quan trọng nhất "
        "của toàn bộ đợt sửa đổi.",
        [
            "Bảng trái là những tham số đã có, phần lớn giữ nguyên. Khác đáng kể nhất: "
            "bản cũ không đặt ngân sách đánh giá, bản mới đặt 8 000 mỗi slot để 12 slot "
            "chạy trong thời gian hợp lý.",
            "Bảng phải là những tham số mới. Đọc ba dòng quan trọng: "
            "capacity_safety_margin, objective_weights và rho.",
            "Dòng cuối bảng phải — mbbTransceiverCheck tắt ở kết quả chính — là một "
            "lựa chọn phải giải thích, sẽ làm ở phần 07. Nói trước để không ai nghĩ "
            "ta giấu.",
            "Khối xanh là nguyên tắc. Giải thích vì sao quan trọng: repo có kết quả cũ "
            "đã lưu kèm fingerprint. Nếu một thay đổi âm thầm làm đổi quỹ đạo tìm kiếm, "
            "ta sẽ không bao giờ biết kết quả mới tốt hơn vì thuật toán hay vì ngẫu nhiên.",
            "Nhấn 'chụp TRƯỚC khi sửa': ảnh chụp vàng được tạo và commit riêng một commit, "
            "trên mã chưa sửa. Sau đó mọi thay đổi phải giữ nó xanh.",
        ],
        "Đã đủ về lõi GA. Giờ là phần hoàn toàn mới: vòng lặp cuốn chiếu trên dòng thời gian.",
    )


# ------------------------------------------------------------------ tiện ích nhỏ

def rgb_soft(color, amount=0.88):
    """Phiên bản rất nhạt của một màu, dùng làm nền khối nhấn."""
    from pptx.dml.color import RGBColor as _R
    r = int(color[0] + (255 - color[0]) * amount)
    g = int(color[1] + (255 - color[1]) * amount)
    b = int(color[2] + (255 - color[2]) * amount)
    return _R(r, g, b)


def RGBColor_muted():
    from pptx.dml.color import RGBColor as _R
    return _R(0x7F, 0x93, 0xB0)
