"""Nội dung slide — phần B: vòng lặp cuốn chiếu, kết quả, phát hiện, kết luận."""

from __future__ import annotations

from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from slide_kit import (
    AMBER, BLOCK, BODY, CW, GA, GREEDY, HEAD, INK, LINE, M, MONO, MUTED, NAVY,
    OK, PANEL, SA, TEAL, W, WHITE, Y0, BODY_Y,
    bullets, callout, card, chevrons, code, legend, numbered_steps, para,
    picture, rect, runs, stat, table, textbox,
)
from slides_a import RGBColor_muted, dashed_v, rgb_soft

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures" / "dynamic_study"


def fig(name, sub="ga_vs_sa"):
    return str(FIG / sub / name)


def build(d):
    # ===================================================================== 34
    s = d.section(
        5, "Vòng lặp cuốn chiếu",
        "Phần hoàn toàn mới: cách 12 bài toán rời rạc được nối thành một chuỗi "
        "liên tục và nhất quán về mặt vật lý.",
        ["Vòng lặp một slot, từ tập request đến cấu hình đóng băng",
         "Nối chuỗi z⁰ — điểm dễ sai nhất của cả dự án",
         "Ngân sách ρ theo slot và slot bootstrap",
         "Khi một slot không khả thi: hold / relax / abort",
         "Bộ mô phỏng chấp nhận giữa hai mốc"],
        accent=GREEDY)
    d.notes(
        s, "Chuyển sang phần mới nhất và khó nhất.",
        ["Câu dẫn: 'Đến đây mọi thành phần đã sẵn sàng. Việc còn lại là ghép "
         "12 lần giải thành một chuỗi mà mạng thật có thể đi theo.'"],
        "Bắt đầu bằng sơ đồ một slot.",
    )

    # ===================================================================== 35
    s = d.page("CUỐN CHIẾU", "Vòng lặp một slot: từ request đến cấu hình đóng băng")
    y = BODY_Y + 0.02
    blocks = [
        ("1 · Lấy tập request sống", "active_at(tₙ) → ~390 request", TEAL, 2.15),
        ("2 · Gán peering tham lam", "Algorithm 1 → mỗi request có (nguồn, đích) IP",
         GREEDY, 2.15),
        ("3 · Lắp StrictInstance", "demand + z⁰ (từ slot n−1) + ρ + tham số", SA, 2.15),
        ("4 · Chạy GA", "20 cá thể × 8 000 đánh giá, warm start từ slot trước", GA, 2.15),
        ("5 · Dựng FrozenConfig", "lp_count mỗi arc + phép gán vật lý", OK, 2.15),
        ("6 · Mô phỏng cửa sổ", "[tₙ, tₙ₊₁) → offered / carried / blocked", BLOCK, 2.15),
    ]
    bw = (CW - 0.26 * 5) / 6
    for i, (name, desc, col, _h) in enumerate(blocks):
        bx = M + i * (bw + 0.26)
        rect(s, bx, y, bw, 1.42, fill=WHITE, line=LINE, line_w=0.75, radius=0.07,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, y, bw, 0.065, fill=col)
        tf = textbox(s, bx + 0.13, y + 0.20, bw - 0.26, 1.1)
        para(tf, name, size=11.5, bold=True, color=col, first=True, space_after=5,
             line=1.0)
        para(tf, desc, size=10.5, color=MUTED, space_after=0, line=1.05)
        if i < 5:
            rect(s, bx + bw + 0.04, y + 0.62, 0.18, 0.18, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    # vòng quay lại
    rect(s, M + 0.4, y + 1.66, CW - 0.8, 0.035, fill=GA)
    dashed_v(s, M + 0.4, y + 1.42, y + 1.68, color=GA)
    dashed_v(s, W - M - 0.4, y + 1.42, y + 1.68, color=GA)
    tfl = textbox(s, M + CW / 2 - 3.0, y + 1.74, 6.0, 0.3)
    para(tfl, "cấu hình Cₙ trở thành z⁰ của slot n+1   —   lặp cho n = 0 … 11",
         size=12, bold=True, color=GA, align=PP_ALIGN.CENTER, first=True,
         space_after=0, line=1.0)
    y2 = y + 2.22
    cw2 = (CW - 0.40) / 2
    code(s, M, y2, cw2, 1.45, [
        "for n in range(12):",
        "    reqs  = stream.active_at(timeline.reopt_time(n))",
        "    peer  = assign_batch(topo, cache, reqs)",
        "    inst  = build_slot_instance(n, reqs, peer, z0, rho)",
        "    out   = solve(inst, seed=base_seed + 1000*n)",
        "    z0    = genes_from_allocations(out.decoded)",
        "    tally = simulator.run_window(out.frozen, n)",
    ], size=10.5, accents={5: BLOCK})
    bullets(s, M + cw2 + 0.40, y2 - 0.04, cw2, 1.55, [
        ("Bước 1–3 chỉ dùng dữ liệu; bước 4 là GA; bước 5–6 đo kết quả.", 0),
        ("Ba phương pháp đối chứng dùng CHUNG bước 1, 2, 5, 6 — chỉ khác ở bước 4. "
         "Đây là điều kiện để so sánh công bằng.", 0, True),
        ("Dòng tô đỏ là điểm dễ sai nhất — slide tiếp theo nói riêng về nó.", 0,
         False, BLOCK),
    ], size=11.5)
    d.notes(
        s,
        "Cho người nghe một sơ đồ sáu bước để bám theo trong suốt phần còn lại "
        "của mục 05.",
        [
            "Đi sáu khối từ trái sang phải, mỗi khối một câu.",
            "Nhấn mũi tên quay vòng: đầu ra bước 5 là đầu vào bước 3 của slot kế tiếp.",
            "Đọc đoạn mã — nó chính là sơ đồ viết lại bằng bảy dòng.",
            "Nhấn dòng in đậm bên phải: ba phương pháp đối chứng chia sẻ năm trong sáu bước. "
            "Nếu không làm vậy, chênh lệch kết quả có thể đến từ cách đo chứ không phải "
            "từ thuật toán.",
            "Chỉ vào dòng đỏ trong đoạn mã và nói: 'một dòng này từng sai, và cái sai của "
            "nó không làm chương trình báo lỗi — nó chỉ làm mọi con số lệch đi.'",
        ],
        "Nói riêng về dòng đó.",
    )

    # ===================================================================== 36
    s = d.page("CUỐN CHIẾU", "Nối chuỗi z⁰ — điểm dễ sai nhất của cả dự án")
    cw2 = (CW - 0.40) / 2
    rect(s, M, BODY_Y + 0.02, cw2, 1.95, fill=rgb_soft(BLOCK), radius=0.06,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, BODY_Y + 0.02, 0.08, 1.95, fill=BLOCK)
    tf = textbox(s, M + 0.28, BODY_Y + 0.16, cw2 - 0.5, 1.7)
    para(tf, "✗  SAI — nối từ danh sách gene", size=13.5, bold=True, color=BLOCK,
         font=HEAD, first=True, space_after=6, line=1.0)
    para(tf, "z0 = previous_chromosome.lightpaths", size=11.5, font=MONO, color=INK,
         space_after=8, line=1.0)
    para(tf, "baseline_signatures() chỉ giữ những gene CÓ bước sóng. "
             "Nhưng repair được phép tạo gene với slot_hint = None, và sau decode chúng "
             "vẫn trở thành lightpath thật.", size=11.5, color=INK, space_after=6,
         line=1.06)
    para(tf, "Hậu quả: những lightpath đó biến mất khỏi z⁰ ⇒ q⁻ đếm thiếu ⇒ ρ tiêu thiếu "
             "⇒ |L₍ₙ₋₁₎| sai ⇒ ρ của slot sau cũng sai.", size=11.5, bold=True,
         color=BLOCK, space_after=0, line=1.06)
    rect(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 1.95, fill=rgb_soft(OK), radius=0.06,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M + cw2 + 0.40, BODY_Y + 0.02, 0.08, 1.95, fill=OK)
    tf2 = textbox(s, M + cw2 + 0.68, BODY_Y + 0.16, cw2 - 0.5, 1.7)
    para(tf2, "✓  ĐÚNG — nối từ phép gán đã decode", size=13.5, bold=True, color=OK,
         font=HEAD, first=True, space_after=6, line=1.0)
    para(tf2, "genes = [LightpathGene(a.ip_arc, a.optical_path, a.slot)\n"
              "         for a in decoded.allocations]", size=11, font=MONO, color=INK,
         space_after=8, line=1.05)
    para(tf2, "decoded.allocations là cấu hình VẬT LÝ thực sự tồn tại sau slot n: "
              "mọi lightpath đều có bước sóng cụ thể (hoặc LOCAL_SLOT).",
         size=11.5, color=INK, space_after=6, line=1.06)
    para(tf2, "Đây chính là trạng thái mà mạng thật sẽ ở sau khi áp dụng cấu hình — "
              "nên nó là z⁰ đúng của slot kế tiếp.", size=11.5, bold=True, color=OK,
         space_after=0, line=1.06)
    y = BODY_Y + 2.22
    code(s, M, y, CW * 0.56, 1.30, [
        "def genes_from_allocations(decoded):",
        '    """z0 cho slot kế tiếp, lấy từ phép gán đã decode.',
        "",
        "    KHÔNG lấy từ chromosome.lightpaths: baseline_signatures",
        "    chỉ giữ gene có bước sóng, mà repair tự do tạo gene",
        '    với slot_hint=None."""',
    ], size=10.5, accents={1: RGBColor_muted(), 3: RGBColor_muted(),
                           4: RGBColor_muted(), 5: RGBColor_muted()})
    bullets(s, M + CW * 0.59, y - 0.04, CW * 0.41, 1.45, [
        ("Có một test riêng cho đúng điều này: dựng cố ý một nghiệm chứa gene "
         "slot_hint = None, rồi khẳng định tổng chữ ký baseline của slot sau bằng "
         "đúng tổng số lightpath của slot trước.", 0),
        ("Đây là test giá trị nhất trong cả bộ test rolling.", 0, True, OK),
    ], size=11.5)
    callout(s, M, y + 1.80, CW,
            "Sau khi nối chuỗi, ta chạy validator trên chính z⁰ mới và khẳng định: "
            "khả thi, khoảng cách tái cấu hình = 0, không lỗi decode. "
            "Nếu chuỗi gãy ở bất kỳ đâu, khẳng định này gãy ngay tại slot đó.",
            accent=OK, icon="✓", h=0.62, fill=rgb_soft(OK))
    d.notes(
        s,
        "Trình bày bẫy kỹ thuật tinh vi nhất của dự án, theo cách người nghe có thể "
        "tự tránh trong công việc của họ.",
        [
            "Bắt đầu từ khung đỏ. Đặt câu hỏi: 'sau khi GA giải xong slot n, "
            "ta lấy gì làm trạng thái ban đầu cho slot n+1?' Câu trả lời tự nhiên là "
            "'lấy nghiệm tốt nhất' — tức chromosome. Và nó SAI.",
            "Giải thích vì sao: chromosome chỉ là tập lựa chọn. Repair tạo ra một số gene "
            "chưa có bước sóng. Sau decode chúng thành lightpath thật, nhưng trong "
            "chromosome chúng vẫn mang hint None, và hàm dựng chữ ký baseline bỏ qua chúng.",
            "Nhấn chuỗi hậu quả: thiếu lightpath trong z⁰ → q⁻ đếm thiếu → ngân sách ρ "
            "tiêu thiếu → kích thước cấu hình trước sai → ρ của slot sau sai. "
            "Lỗi lan dồn chứ không dừng lại.",
            "Chuyển sang khung xanh: lời giải là lấy từ decoded.allocations — cấu hình "
            "vật lý thực sự. Nhắc lại thông điệp của slide 'GA tối ưu chromosome': "
            "genotype không phải phenotype.",
            "Kết bằng khẳng định z⁰ khả thi: đây là cách rẻ nhất để phát hiện chuỗi gãy. "
            "Nếu không có nó, lỗi sẽ chỉ hiện ra ở bảng kết quả cuối cùng dưới dạng "
            "những con số hơi lạ.",
        ],
        "Ngân sách tái cấu hình được đặt thế nào ở mỗi slot.",
    )

    # ===================================================================== 37
    s = d.page("CUỐN CHIẾU", "Ngân sách ρ theo slot và slot bootstrap")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.25, [
        "class RhoPolicy:",
        "    ratio: float",
        "    def rho_for(self, slot, previous_lightpaths):",
        "        if slot == 0: return RHO_UNLIMITED   # 10**9",
        "        return max(1, ceil(self.ratio * previous_lightpaths))",
    ], size=10.5, accents={3: GREEDY})
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 1.35, [
        ("ρ tỉ lệ với kích thước cấu hình hiện tại, không phải hằng số như bản cũ.", 0),
        ("Với |L| ≈ 275, r = 0,15 cho ρ ≈ 42 lightpath được thêm hoặc tháo mỗi lần.", 0),
        ("Dùng 10⁹ chứ không dùng vô cực: StrictInstance ép kiểu số nguyên nên "
         "float('inf') gây tràn số.", 0),
    ], size=11.5)
    y = BODY_Y + 1.58
    rect(s, M, y, CW, 1.28, fill=rgb_soft(GREEDY), radius=0.06,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, y, 0.08, 1.28, fill=GREEDY)
    tf = textbox(s, M + 0.30, y + 0.14, CW - 0.6, 1.05)
    para(tf, "Slot 0 là bootstrap — và bị loại khỏi mọi bảng kết quả", size=13.5,
         bold=True, color=AMBER, font=HEAD, first=True, space_after=6, line=1.0)
    para(tf, "Slot 0 phải đi từ y⁰ (175 lightpath, cấu hình gốc chưa tối ưu) tới một cấu "
             "hình chở được ~5,4 Tbps. Khoảng cách đó lớn hơn bất kỳ ngân sách ρ hợp lý nào, "
             "nên slot 0 chạy với ρ không giới hạn. Đổi lại, nó KHÔNG được tính vào kết quả — "
             "và phải loại cho CẢ BỐN phương pháp, không chỉ cho GA.",
         size=11.5, color=INK, space_after=0, line=1.08)
    y2 = y + 1.52
    tf2 = textbox(s, M, y2, CW, 0.3)
    para(tf2, "Vì sao chi tiết «loại cho cả bốn phương pháp» lại quan trọng",
         size=12.5, bold=True, color=INK, first=True, space_after=0, line=1.0)
    rows = [
        ["", "Lưu lượng chào (Gbps·giờ)", "Nhận xét"],
        ["Ban đầu: loại slot 0 chỉ cho GA", "GA 375  ·  đối chứng 461",
         "GA được đo trên một bài toán nhẹ hơn ⇒ so sánh vô nghĩa"],
        ["Sau khi sửa: loại cho tất cả", "cả bốn đều 125 150",
         "mọi phương pháp đối mặt đúng cùng một lượng lưu lượng"],
    ]
    table(s, M, y2 + 0.34, CW, rows, [3.6, 3.2, 5.3], font=11, row_h=0.42,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT])
    callout(s, M, y2 + 1.56, CW,
            "Mọi bảng kết quả trong phần sau đều tính trên slot 1–11. Cột «reported» "
            "trong CSV đánh dấu điều này, nên phần tổng hợp lọc theo cột chứ không "
            "theo chỉ số cứng.",
            accent=MUTED, icon="▸", h=0.56, fill=PANEL)
    d.notes(
        s,
        "Giải thích chính sách ρ và một lỗi so sánh không công bằng đã phát hiện "
        "và sửa.",
        [
            "Đọc đoạn mã. Điểm khác bản cũ: ρ không còn là hằng số 50 mà tỉ lệ với "
            "kích thước cấu hình. Mạng càng lớn thì mỗi lần càng được đổi nhiều hơn.",
            "Chi tiết nhỏ nhưng thật: dùng 10⁹ thay vì vô cực, vì trường rho bị ép kiểu "
            "số nguyên và float('inf') gây tràn.",
            "Khung cam: giải thích slot bootstrap. Nó phải đi từ cấu hình gốc 175 lightpath "
            "lên khoảng 290 — không ngân sách hợp lý nào cho phép, nên phải thả tự do.",
            "Bảng dưới là một bài học về phương pháp. Ban đầu chúng tôi loại slot 0 "
            "chỉ cho GA. Kết quả: GA chỉ phải chở 375 Gbps·giờ còn đối chứng phải chở 461. "
            "Con số của GA đẹp hơn, nhưng vì nó được đo trên bài toán nhẹ hơn.",
            "Nhấn: đây là loại lỗi mà không test nào bắt được, chỉ có đọc lại định nghĩa "
            "đại lượng mới thấy. Sau khi sửa, cả bốn phương pháp cùng chào 125 150 Gbps·giờ.",
        ],
        "Điều gì xảy ra khi GA không tìm được nghiệm khả thi trong ngân sách ρ?",
    )

    # ===================================================================== 38
    s = d.page("CUỐN CHIẾU", "Khi một slot không khả thi: hold · relax · abort")
    cw3 = (CW - 0.30 * 2) / 3
    policies = [
        ("hold   ✓ mặc định", OK,
         "Giữ nguyên cấu hình của slot trước.",
         ["Mọi gene mang bước sóng chính xác ⇒ decoder tái dùng toàn bộ",
          "q⁺ = q⁻ = 0 ⇒ không vi phạm ρ, không vi phạm MBB",
          "Vi phạm duy nhất có thể có là dung lượng — đúng nghĩa vật lý "
          "«không kịp tái cấu hình nên một phần lưu lượng không chở được»",
          "Bộ mô phỏng biến phần đó thành blocking"]),
        ("relax", GREEDY,
         "Nới ρ dần rồi giải lại.",
         ["Dùng khi muốn biết cần bao nhiêu ngân sách mới đủ",
          "Nếu nới hết mức vẫn không khả thi thì rơi về hold",
          "Làm méo ý nghĩa của phép quét ρ nên không dùng cho kết quả chính"]),
        ("abort", BLOCK,
         "Dừng cả chuỗi và báo lỗi.",
         ["Dùng khi gỡ lỗi: muốn biết chính xác slot nào gãy",
          "Không dùng cho sản xuất vì mất toàn bộ kết quả các slot sau"]),
    ]
    for i, (name, col, lead, items) in enumerate(policies):
        bx = M + i * (cw3 + 0.30)
        rect(s, bx, BODY_Y + 0.05, cw3, 2.75, fill=WHITE, line=col, line_w=1.2,
             radius=0.07, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, BODY_Y + 0.05, cw3, 0.07, fill=col)
        tf = textbox(s, bx + 0.18, BODY_Y + 0.26, cw3 - 0.36, 2.4)
        para(tf, name, size=14, bold=True, color=col, font=HEAD, first=True,
             space_after=4, line=1.0)
        para(tf, lead, size=11.5, italic=True, color=INK, space_after=7, line=1.03)
        for it in items:
            p = para(tf, "", size=10.5, space_after=4, line=1.04, indent=0.19,
                     hanging=0.19)
            g = p.add_run()
            g.text = "– "
            g.font.size = Pt(10.5)
            g.font.name = BODY
            g.font.color.rgb = col
            r = p.add_run()
            r.text = it
            r.font.size = Pt(10.5)
            r.font.name = BODY
            r.font.color.rgb = MUTED
    y = BODY_Y + 3.00
    callout(s, M, y, CW,
            "Cảnh báo về cách đọc kết quả: một chuỗi có vài slot «held» không còn thực sự "
            "là «ρ = 0,15·|L|» mà là «ρ = 0,15·|L| ở những chỗ đạt được». Vì vậy cột "
            "trạng thái xuất hiện trong CSV và mọi bảng tổng hợp đều báo số slot held.",
            accent=BLOCK, icon="⚠", h=0.66, fill=rgb_soft(BLOCK))
    y += 0.84
    bullets(s, M, y, CW, 0.95, [
        ("Một lỗi đã sửa: cả nhánh abort lẫn nhánh hold đều kiểm tra tên chính sách, "
         "nên khi relax thất bại, nghiệm rơi xuyên qua cả hai và chuỗi tiếp tục từ một "
         "cấu hình CHƯA BAO GIỜ được hiện thực hoá — báo cáo «đã giải» nhưng «không khả thi».", 0),
        ("Sửa bằng cách làm nhánh dự phòng cuối cùng thành vô điều kiện.", 0, True, OK),
    ], size=11.5)
    d.notes(
        s,
        "Trình bày cơ chế dự phòng và một lỗi logic đã phát hiện trong đó.",
        [
            "Giải thích vì sao cần cơ chế này: với ρ chặt, có slot GA không tìm được "
            "nghiệm khả thi nào. Không thể dừng cả chuỗi, cũng không thể dùng một "
            "nghiệm vi phạm ràng buộc.",
            "hold là lựa chọn mặc định, và nó an toàn về mặt vật lý: giữ nguyên cấu hình "
            "cũ thì chắc chắn khả thi về phổ và transceiver, vì nó đang chạy thật. "
            "Cái mất là dung lượng, và bộ mô phỏng sẽ quy nó thành blocking.",
            "Nhấn khung đỏ: phải báo cáo số slot held. Nếu không, người đọc sẽ tưởng "
            "ρ chặt vẫn cho kết quả tốt, trong khi thực tế là thuật toán đã bỏ cuộc "
            "ở những slot đó.",
            "Lỗi ở cuối slide đáng kể lại: hai nhánh điều kiện đều kiểm tra tên chính sách, "
            "nên có trường hợp rơi xuyên qua cả hai. Triệu chứng rất khó nhận ra: "
            "báo cáo ghi status = solved nhưng feasible = False, và chuỗi vẫn chạy tiếp "
            "từ một cấu hình không tồn tại được.",
        ],
        "Bộ mô phỏng chấp nhận — thành phần quyết định mọi con số blocking.",
    )

    # ===================================================================== 39
    s = d.page("CUỐN CHIẾU", "Bộ mô phỏng chấp nhận giữa hai mốc")
    cw2 = (CW - 0.40) / 2
    code(s, M, BODY_Y + 0.05, cw2, 1.42, [
        "class FrozenConfig:",
        "    lp_count: Dict[int, int]      # số LP mỗi arc",
        "    allocations: List[LightpathAllocation]",
        "    usable_per_lp: float = 50.0",
        "    def capacity(self, arc):",
        "        return self.lp_count.get(arc, 0) * 50.0",
    ], size=9.5)
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 1.50, [
        ("Mỗi phương pháp chỉ có MỘT việc: sinh ra FrozenConfig và routing_genes "
         "tại mỗi mốc tₙ.", 0, True),
        ("Toàn bộ phần đo — chấp nhận, từ chối, tích phân lưu lượng — dùng chung "
         "một đoạn mã cho cả bốn phương pháp.", 0),
        ("Đây là điều kiện tiên quyết để bốn đường trên cùng một trục có thể so với nhau.", 0),
    ], size=11.5)
    y = BODY_Y + 1.72
    tf = textbox(s, M, y, CW, 0.3)
    para(tf, "Xử lý sự kiện trong cửa sổ [tₙ, tₙ₊₁)", size=12.5, bold=True, color=INK,
         first=True, space_after=0, line=1.0)
    steps = [
        ("Request rời", "trả lại băng thông trên mọi arc của đường; trả lại chỗ peering"),
        ("Request đến", "thử lần lượt 10 đường ứng viên theo thứ hạng"),
        ("Kiểm mọi chặng", "arc_load + b ≤ lp_count × 50 trên TẤT CẢ các chặng"),
        ("Nhận", "ghi đường đang dùng, cộng tải, cộng vào lưu lượng chở được"),
        ("Chặn", "ghi lý do; hoàn lại mọi chỗ đã đặt tạm; không thử lại"),
        ("Cuối cửa sổ", "tích phân offered / carried / blocked theo Gbps·thời gian"),
    ]
    numbered_steps(s, M, y + 0.34, CW, steps, cols=3, box_h=0.76, gap_x=0.26,
                   gap_y=0.14, accent=BLOCK, size=11.5)
    y2 = y + 0.34 + 2 * 0.90 + 0.10
    cw3 = (CW - 0.30 * 2) / 3
    card(s, M, y2, cw3, 0.92, "Bảo toàn",
         "offered = carried + blocked, đúng tới 1e-6 ở mọi cửa sổ và trên tổng. "
         "Có hàm kiểm riêng, test khẳng định trả về rỗng.", accent=OK,
         title_size=12, body_size=10.5)
    card(s, M + cw3 + 0.30, y2, cw3, 0.92, "Đơn vị",
         "Mọi tích phân tính bằng Gbps · đơn-vị-thời-gian (1 đơn vị = 15 phút); "
         "hình nhân 0,25 để ra Gbps·giờ.", accent=TEAL, title_size=12, body_size=10.5)
    card(s, M + 2 * (cw3 + 0.30), y2, cw3, 0.92, "Bất biến",
         "lp_count không đổi qua suốt run_window — có test khẳng định điều này, "
         "vì nếu vỡ thì khái niệm «đóng băng» mất nghĩa.", accent=SA,
         title_size=12, body_size=10.5)
    d.notes(
        s,
        "Trình bày thành phần đo lường và giải thích vì sao nó phải dùng chung "
        "cho mọi phương pháp.",
        [
            "FrozenConfig rất đơn giản: số lightpath mỗi arc, danh sách phép gán, "
            "và dung lượng mỗi lightpath. Chỉ thế.",
            "Nhấn dòng in đậm: mỗi phương pháp chỉ sinh ra FrozenConfig. "
            "y⁰ thì sinh ra cùng một cấu hình 12 lần; tham lam thì cộng dồn; "
            "GA và SA thì tối ưu. Nhưng cách đo giống hệt nhau.",
            "Sáu bước xử lý sự kiện: nhấn bước 1 phải đứng trước bước 2 tại cùng một "
            "thời điểm, nếu không request đến sẽ bị chặn oan.",
            "Bước 5: hoàn lại chỗ đã đặt tạm. Một request H phải đặt chỗ ở peering trước "
            "rồi mới tìm đường; nếu tìm đường thất bại mà không hoàn lại, "
            "peering sẽ rò rỉ dần theo thời gian.",
            "Ba thẻ cuối là ba bất biến được test. Nếu ai hỏi 'làm sao tin con số blocking', "
            "câu trả lời nằm ở đây.",
        ],
        "Đã đủ về cơ chế. Sang kết quả.",
    )

    # ===================================================================== 40
    s = d.section(
        6, "Kết quả",
        "Bốn phương pháp trên cùng một dòng thời gian, cùng một lượng lưu lượng chào, "
        "cùng một bộ mô phỏng.",
        ["Thiết lập thí nghiệm và bốn phương pháp so sánh",
         "Bảng kết quả chính",
         "Dòng thời gian và so sánh theo slot",
         "Quét ngân sách ρ — ba vùng hành vi",
         "Quét biên an toàn — mặt Pareto",
         "GA so với SA"],
        accent=BLOCK)
    d.notes(
        s, "Chuyển sang kết quả.",
        ["Câu dẫn: 'Tất cả những gì vừa trình bày quy về bốn đường trên một biểu đồ.'"],
        "Trước hết là thiết lập.",
    )

    # ===================================================================== 41
    s = d.page("KẾT QUẢ", "Thiết lập thí nghiệm")
    cw2 = (CW - 0.40) / 2
    methods = [
        ("y⁰ đóng băng", Y0, "Đối chứng «không tối ưu»",
         "Giữ nguyên 175 lightpath của cấu hình gốc suốt 24 giờ. Vẫn gieo lại định tuyến "
         "cho tập request sống ở mỗi mốc, nếu không thì request đến sau t=126 không có "
         "đường nào. Khác GA đúng một điểm: lp_count không bao giờ đổi."),
        ("Tham lam tăng dần", GREEDY, "Đối chứng heuristic",
         "Mở thêm lightpath khi cần, không bao giờ tháo. Đơn điệu không giảm. "
         "Tôn trọng transceiver và bước sóng. Viết lại trên cùng mô hình arc của ta "
         "để ba đường cùng một cách hạch toán."),
        ("SA", SA, "Thuật toán của paper",
         "Mô phỏng luyện kim, chạy qua bộ chuyển đổi sang cùng mô hình. SA từ chối "
         "khởi đầu từ cấu hình không khả thi, nên phải dùng CHUNG cấu hình bootstrap "
         "với GA thì mới so được."),
        ("GA", GA, "Phương pháp đề xuất",
         "20 cá thể × 8 000 đánh giá mỗi slot, profile «complete», warm start từ slot "
         "trước, ba hạt giống 42/43/44."),
    ]
    for i, (name, col, tag, desc) in enumerate(methods):
        r, c = divmod(i, 2)
        bx = M + c * (cw2 + 0.40)
        by = BODY_Y + 0.05 + r * 1.52
        rect(s, bx, by, cw2, 1.36, fill=WHITE, line=LINE, line_w=0.75, radius=0.06,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, by, 0.08, 1.36, fill=col)
        tf = textbox(s, bx + 0.26, by + 0.13, cw2 - 0.45, 1.15)
        p = para(tf, "", size=13, first=True, space_after=4, line=1.0)
        runs(p, [(name, col, True), ("     " + tag, MUTED, False)], size=13)
        para(tf, desc, size=10.5, color=MUTED, space_after=0, line=1.05)
    y = BODY_Y + 3.20
    params = [
        ("Mốc đo", "slot 1–11 (slot 0 bootstrap bị loại cho cả 4 phương pháp)"),
        ("Lưu lượng chào", "125 150 Gbps·giờ — giống hệt nhau ở cả 4 phương pháp"),
        ("Cấu hình chính", "r = 0,15 · s = 0 · kiểm tra MBB-transceiver TẮT"),
        ("Hạt giống", "GA và SA là ngẫu nhiên ⇒ quét 3 hạt; y⁰ và tham lam tất định ⇒ 1"),
    ]
    rows = [["Hạng mục", "Giá trị"]] + [list(p) for p in params]
    table(s, M, y, CW, rows, [2.6, 9.5], font=11.5, row_h=0.36,
          aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    d.notes(
        s,
        "Đặt đúng phạm vi kết luận TRƯỚC khi đưa số, để không ai đọc quá điều dữ liệu "
        "cho phép.",
        [
            "Bốn thẻ: giới thiệu từng phương pháp bằng một câu về vai trò của nó.",
            "y⁰ là mốc dưới: nó trả lời câu hỏi 'nếu không làm gì thì sao'. "
            "Chi tiết tinh tế: nó VẪN định tuyến lại demand ở mỗi mốc, chỉ là không "
            "đổi số lightpath. Nếu không làm vậy thì nó không phải mốc so sánh công bằng.",
            "Tham lam là mốc trên thực dụng: đây là thứ một kỹ sư vận hành sẽ làm nếu "
            "không có thuật toán tối ưu.",
            "SA là thuật toán của paper gốc. Nói rõ chi tiết bootstrap dùng chung — "
            "nếu không SA sẽ từ chối chạy ngay slot đầu.",
            "Bảng dưới: nhấn dòng 'Lưu lượng chào'. Cả bốn đều 125 150 Gbps·giờ. "
            "Đây là bằng chứng so sánh công bằng.",
            "Nói trước dòng 'kiểm tra MBB-transceiver TẮT' và hứa sẽ giải thích ở phần 07.",
        ],
        "Bảng kết quả chính.",
    )

    # ===================================================================== 42
    s = d.page("KẾT QUẢ", "Bảng kết quả chính — r = 0,15 · s = 0 · slot 1–11")
    rows = [
        ["Phương pháp", "LP trung bình", "Lưu lượng bị chặn", "LP-giờ",
         "Tái cấu hình", "Slot held", "Số hạt giống"],
        ["y⁰ đóng băng", "175,0", "54,84 %", "3 850", "0", "0", "1"],
        ["Tham lam tăng dần", "302,9", "6,93 %", "6 664", "0", "0", "1"],
        ["SA", "250,0", "18,56 %", "5 500", "0", "11", "1"],
        ["GA", "272,6", "5,17 %", "5 997", "283", "1,0", "3"],
    ]
    table(s, M, BODY_Y + 0.05, CW, rows, [2.7, 1.8, 2.0, 1.4, 1.7, 1.4, 1.6],
          font=12, row_h=0.46, head_h=0.52, bold_rows=(4,))
    y = BODY_Y + 2.45
    gains = [
        ("54,84 % → 5,17 %", "lưu lượng bị chặn, so với trạng thái không tối ưu", BLOCK),
        ("−10,0 %", "số lightpath so với tham lam, mà vẫn chặn ít hơn", OK),
        ("+55,8 %", "lightpath-giờ so với y⁰ — cái giá phải trả", GA),
        ("283", "lần thêm/tháo lightpath trên cả 11 slot", SA),
    ]
    for i, (v, lbl, col) in enumerate(gains):
        stat(s, M + i * (CW / 4), y, CW / 4 - 0.25, v, lbl, color=col, vsize=24,
             lsize=10.5)
    callout(s, M, y + 1.18, CW,
            "Đọc đúng bảng: GA KHÔNG phải phương pháp dùng ít lightpath nhất — SA dùng ít "
            "hơn (250 so với 272,6). Nhưng SA đạt con số đó bằng cách giữ nguyên cấu hình "
            "ở 11/11 slot, tức là nó đã bỏ cuộc. GA là phương pháp duy nhất vừa giữ được "
            "tỉ lệ chặn thấp nhất, vừa thực sự tái cấu hình mạng trong ngân sách cho phép.",
            accent=GA, icon="◆", h=0.78)
    callout(s, M, y + 2.06, CW,
            "Tham lam dùng NHIỀU lightpath hơn GA (302,9 so với 272,6) mà vẫn chặn nhiều hơn "
            "(6,93 % so với 5,17 %). Vì nó không bao giờ tháo lightpath, nên tài nguyên "
            "bị kẹt ở những nơi lưu lượng đã rời đi.",
            accent=GREEDY, icon="▸", h=0.62, fill=rgb_soft(GREEDY))
    d.notes(
        s,
        "Đưa bảng kết quả chính và hướng dẫn đọc nó đúng — kể cả những chỗ bất lợi "
        "cho phương pháp đề xuất.",
        [
            "Đọc bảng theo hàng, từ trên xuống, mỗi hàng một câu.",
            "y⁰: 175 lightpath, chặn 54,84 %. Hơn một nửa lưu lượng không được phục vụ. "
            "Đây là cái giá của việc không tái tối ưu.",
            "Tham lam: 302,9 lightpath, chặn 6,93 %. Cải thiện rất lớn, nhưng tốn tài nguyên.",
            "SA: 250 lightpath, chặn 18,56 %, và cột 'slot held' bằng 11. Nói thẳng: "
            "SA giữ nguyên cấu hình ở tất cả 11 slot. Con số lightpath thấp không phải "
            "vì nó tối ưu giỏi, mà vì nó không đổi gì cả.",
            "GA: 272,6 lightpath, chặn 5,17 %, tái cấu hình 283 lần. Đây là phương pháp "
            "duy nhất thực sự làm việc.",
            "Khung xanh: chủ động chỉ ra chỗ GA thua về số lightpath thuần. "
            "Đây là cách xây dựng lòng tin — nếu ta tự nêu điểm yếu, người nghe tin "
            "những điểm mạnh ta nêu.",
            "Khung cam: giải thích nghịch lý của tham lam. Nhiều lightpath hơn mà chặn "
            "nhiều hơn, vì tài nguyên nằm sai chỗ. Đây chính là lý do cần tháo lightpath, "
            "tức là cần ngân sách ρ.",
        ],
        "Xem bức tranh này trên dòng thời gian.",
    )

    # ===================================================================== 43
    s = d.page("KẾT QUẢ", "Dòng thời gian của GA trên 24 giờ")
    px, py, pw, ph = picture(s, fig("dynamic_paper_timeline.png"),
                             M, BODY_Y + 0.02, 8.25, 4.85, 1.70)
    bx = M + 8.45
    bw = W - M - bx
    bullets(s, bx, BODY_Y + 0.05, bw, 4.4, [
        ("Panel trên: lưu lượng chào (xám) và lưu lượng chở được (xanh). "
         "Vùng đỏ giữa hai đường là lưu lượng bị chặn.", 0),
        ("Panel dưới: hàm bậc thang số lightpath. Nó NHẢY tại mỗi mốc tái tối ưu "
         "rồi đứng yên cho tới mốc sau.", 0),
        ("12 nét đứt dọc trên cả hai panel là 12 mốc tái tối ưu.", 0),
        ("Đường ngang tham chiếu y⁰ = 175 cho thấy GA luôn chạy trên mức cấu hình gốc.", 0),
        ("Vùng đỏ rộng nhất nằm ngay trước mỗi mốc — đúng như dự đoán: "
         "cấu hình càng cũ thì càng lệch với nhu cầu hiện tại.", 0, True),
        ("Slot 0 được ghi nhãn «khởi tạo, không tính vào kết quả» chứ không bị giấu đi.", 0),
    ], size=11.5)
    d.notes(
        s,
        "Đây là hình chủ lực — nó tái hiện đúng bức tranh mà bài toán được mô tả "
        "lần đầu.",
        [
            "Dành thời gian cho hình này, đừng vội. Chỉ vào từng thành phần.",
            "Panel trên trước: hai đường và vùng đỏ giữa chúng. Vùng đỏ chính là thứ "
            "ta muốn thu nhỏ.",
            "Panel dưới: giải thích hàm bậc thang. Nó chỉ đổi tại nét đứt, giữa hai nét "
            "thì phẳng tuyệt đối. Đó là hình ảnh trực quan của 'cấu hình đóng băng'.",
            "Chỉ vào chỗ vùng đỏ phình ra ngay trước mỗi nét đứt, và giải thích: "
            "trong 2 giờ, lưu lượng dịch chuyển dần khỏi nơi lightpath đang nằm. "
            "Càng gần cuối cửa sổ, cấu hình càng lệch.",
            "Nói về slot 0: nó có trong hình nhưng được ghi nhãn rõ. Chúng tôi không "
            "cắt nó đi, vì giấu dữ liệu là cách nhanh nhất để mất tin cậy.",
            "Nếu có người hỏi 'sao không tối ưu dày hơn, 30 phút một lần': "
            "đó là câu hỏi đúng, và câu trả lời là chi phí tái cấu hình thật — "
            "mỗi lần đổi lightpath là một thao tác trên phần cứng.",
        ],
        "So ba phương pháp trên cùng một trục.",
    )

    # ===================================================================== 44
    s = d.page("KẾT QUẢ", "Ba phương pháp trên cùng một trục thời gian")
    picture(s, fig("dynamic_timeline_methods.png"), M, BODY_Y + 0.02, 8.25, 4.85, 1.67)
    bx = M + 8.45
    bw = W - M - bx
    legend(s, bx, BODY_Y + 0.02, [("GA", GA), ("tham lam", GREEDY), ("y⁰", Y0)],
           size=10.5)
    bullets(s, bx, BODY_Y + 0.38, bw, 4.1, [
        ("y⁰ phẳng tuyệt đối ở 175 lightpath, vùng đỏ cực lớn suốt 24 giờ.", 0,
         False, INK),
        ("Tham lam bò lên đơn điệu — nó chỉ mở, không bao giờ tháo — và kết thúc "
         "ở mức cao nhất.", 0, False, INK),
        ("GA răng cưa quanh một mức thấp hơn hẳn tham lam: nó vừa mở vừa tháo, "
         "giữ tài nguyên đúng chỗ đang cần.", 0, True, GA),
        ("Khoảng đỏ của GA nhỏ nhất, dù GA dùng ít lightpath hơn tham lam. "
         "Đây là toàn bộ luận điểm của phương pháp.", 0, True, GA),
        ("Hình này trả lời câu hỏi «tối ưu để làm gì» rõ hơn mọi bảng số: "
         "không phải để có ít lightpath, mà để lightpath nằm đúng chỗ.", 0),
    ], size=11.5)
    d.notes(
        s,
        "So sánh trực quan ba phương pháp — đây là hình thuyết phục nhất với "
        "khán giả không chuyên.",
        [
            "Chỉ ba đường theo chú giải màu. Mô tả hình dạng của từng đường trước, "
            "rồi mới giải thích ý nghĩa.",
            "y⁰ phẳng: không làm gì thì không đổi gì, và vùng đỏ khổng lồ.",
            "Tham lam bò lên: hình dạng đơn điệu tăng là dấu hiệu nhận biết ngay. "
            "Giải thích vì sao: nó không có cơ chế tháo.",
            "GA răng cưa: lên xuống quanh một mức. Đây là hành vi của một thuật toán "
            "đang thực sự điều phối tài nguyên.",
            "Kết bằng câu ở dòng cuối: mục tiêu không phải ít lightpath, mà đặt đúng chỗ. "
            "Nếu chỉ muốn ít lightpath thì y⁰ đã thắng rồi — nó chỉ có 175.",
        ],
        "Nhìn từng slot một.",
    )

    # ===================================================================== 45
    s = d.page("KẾT QUẢ", "So sánh theo từng slot")
    picture(s, fig("dynamic_method_comparison.png"), M, BODY_Y + 0.02, 8.0, 4.85, 1.60)
    bx = M + 8.20
    bw = W - M - bx
    bullets(s, bx, BODY_Y + 0.05, bw, 4.4, [
        ("Bốn panel, trục hoành là slot 1 → 11.", 0),
        ("Số lightpath: GA nằm giữa SA (thấp nhưng bỏ cuộc) và tham lam "
         "(cao và tăng dần).", 0),
        ("Tỉ lệ chặn: GA thấp nhất ở gần như mọi slot, và không có slot nào "
         "đột biến xấu.", 0, True, GA),
        ("Tỉ lệ chở được / chào: GA tiệm cận 95 % và ổn định.", 0),
        ("Mức dùng arc cao nhất: cho thấy GA không đạt kết quả bằng cách đẩy "
         "một vài arc tới sát trần.", 0),
        ("Tính ổn định giữa các slot quan trọng ngang giá trị trung bình: "
         "một phương pháp tốt trung bình nhưng tệ ở vài slot thì không dùng được "
         "trong vận hành.", 0, True),
    ], size=11.5)
    d.notes(
        s,
        "Chuyển từ giá trị trung bình sang hành vi theo thời gian — cho thấy "
        "kết quả tốt không đến từ một vài slot may mắn.",
        [
            "Giới thiệu bốn panel trước khi đi vào chi tiết.",
            "Panel tỉ lệ chặn là panel quan trọng nhất: chỉ ra rằng đường GA nằm thấp "
            "ở gần như mọi slot, không chỉ trung bình thấp.",
            "Panel mức dùng arc cao nhất dùng để phản bác một nghi ngờ hợp lý: "
            "liệu GA có đạt kết quả bằng cách nhồi vài arc tới sát trần không? Không.",
            "Nhấn dòng cuối: với người vận hành mạng, một phương pháp có phương sai lớn "
            "giữa các chu kỳ là không dùng được, dù trung bình đẹp.",
        ],
        "Đo trực tiếp mức cải thiện so với trạng thái không tối ưu.",
    )

    # ===================================================================== 46
    s = d.page("KẾT QUẢ", "Cải thiện so với trạng thái không tối ưu")
    picture(s, fig("dynamic_gain_vs_initial.png"), M, BODY_Y + 0.02, 7.7, 4.35, 1.81)
    bx = M + 7.90
    bw = W - M - bx
    bullets(s, bx, BODY_Y + 0.05, bw, 3.0, [
        ("Chuẩn hoá về y⁰ = 100 %: mỗi cột cho biết phương pháp đó tốt hơn hay "
         "tệ hơn trạng thái không tối ưu bao nhiêu.", 0),
        ("Lưu lượng chở được: GA tăng mạnh nhất.", 0),
        ("Lưu lượng bị chặn: GA giảm còn khoảng một phần mười.", 0, True, OK),
        ("Lightpath-giờ: GA tốn nhiều hơn y⁰ — đây là cái giá, trình bày sòng phẳng.", 0),
    ], size=11.5)
    y = BODY_Y + 3.22
    rows = [
        ["Đại lượng", "y⁰", "Tham lam", "GA"],
        ["Lưu lượng chở (Gbps·giờ)", "56 513", "116 483", "118 682"],
        ["Lưu lượng bị chặn", "100 %", "12,6 %", "9,4 %"],
        ["Lightpath-giờ", "3 850", "6 664", "5 997"],
    ]
    table(s, bx, y, bw, rows, [2.7, 1.2, 1.4, 1.2], font=10.5, row_h=0.34)
    callout(s, M, BODY_Y + 4.45, 7.7,
            "Cột tái cấu hình không được chuẩn hoá về y⁰: y⁰ có 0 lần tái cấu hình, "
            "và chia cho 0 thì mọi phương pháp khác đều ra vô cực. Hình vẽ số tuyệt đối "
            "cho cột đó.",
            accent=MUTED, icon="▸", h=0.58, fill=PANEL, size=11)
    d.notes(
        s,
        "Trả lời trực tiếp yêu cầu «so sánh với trạng thái không tối ưu».",
        [
            "Giải thích cách chuẩn hoá: y⁰ là 100 %, mọi cột khác đọc tương đối so với nó.",
            "Đi ba cột đầu: chở được, bị chặn, lightpath-giờ.",
            "Nhấn cột bị chặn: còn khoảng một phần mười. Đây là con số dễ nhớ nhất "
            "của cả bản trình bày.",
            "Chủ động nêu cột lightpath-giờ: GA tốn hơn y⁰ 56 %. Đây là chi phí. "
            "Nói rõ để không ai cảm thấy bị giấu.",
            "Khối xám cuối là một ghi chú kỹ thuật về cách vẽ hình, nhưng đáng nói "
            "vì ban đầu chúng tôi đã chuẩn hoá cột đó và biểu đồ trở nên vô nghĩa.",
        ],
        "Ngân sách ρ ảnh hưởng thế nào — đây là hình mà paper còn thiếu.",
    )

    # ===================================================================== 47
    s = d.page("KẾT QUẢ", "Quét ngân sách ρ — ba vùng hành vi rõ rệt")
    picture(s, fig("dynamic_rho_sweep.png", "rho_sweep"), M, BODY_Y + 0.02, 6.5, 4.0, 1.60)
    bx = M + 6.70
    bw = W - M - bx
    rows = [
        ["r", "LP TB", "Chặn", "Khoảng", "Tái cấu hình", "Slot held"],
        ["0,05", "251,3", "18,37 %", "18,21–18,56", "0", "[11, 11, 11]"],
        ["0,10", "262,3", "10,94 %", "3,91–14,88", "126", "[0, 9, 9]"],
        ["0,15", "274,8", "4,15 %", "4,10–4,17", "317", "[0, 0, 0]"],
        ["0,20", "276,8", "4,20 %", "4,18–4,21", "328", "[0, 0, 0]"],
        ["0,30", "276,8", "4,20 %", "4,18–4,21", "328", "[0, 0, 0]"],
    ]
    table(s, bx, BODY_Y + 0.05, bw, rows, [0.8, 1.1, 1.1, 1.6, 1.5, 1.6], font=10.5,
          row_h=0.33, bold_rows=(3,))
    zones = [
        ("Đóng băng", "r ≤ 0,05", BLOCK,
         "ρ quá chặt: GA không tìm được nghiệm nào khả thi, cả 11 slot đều rơi về hold. "
         "Kết quả bằng đúng SA."),
        ("Chuyển pha", "r ≈ 0,10", GREEDY,
         "Phương sai rất lớn giữa các hạt giống: 3,91 % đến 14,88 %. Một hạt thành công "
         "hoàn toàn, hai hạt kẹt ở 9/11 slot. Vùng không nên vận hành."),
        ("Bão hoà", "r ≥ 0,15", OK,
         "ρ không còn ràng buộc. r = 0,20 và r = 0,30 cho kết quả GIỐNG NHAU "
         "đến từng chữ số — GA hội tụ về cùng một điểm bất kể ngân sách."),
    ]
    y = BODY_Y + 2.22
    for i, (name, rng, col, desc) in enumerate(zones):
        by = y + i * 0.92
        rect(s, bx, by, bw, 0.84, fill=rgb_soft(col), radius=0.06,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, by, 0.07, 0.84, fill=col)
        tf = textbox(s, bx + 0.22, by + 0.09, bw - 0.4, 0.70)
        p = para(tf, "", size=11.5, first=True, space_after=3, line=1.0)
        runs(p, [(name, col, True), ("   " + rng, MUTED, False)], size=11.5)
        para(tf, desc, size=10, color=INK, space_after=0, line=1.03)
    callout(s, M, BODY_Y + 4.18, 6.5,
            "Đây chính là hình mà paper gốc còn thiếu: «cho thấy tăng ρ ảnh hưởng tới "
            "cải thiện như thế nào».",
            accent=GA, icon="◆", h=0.62, size=11.5)
    d.notes(
        s,
        "Trình bày phép quét tham số quan trọng nhất, và chỉ ra ba chế độ hành vi "
        "khác hẳn nhau.",
        [
            "Đọc bảng theo hàng r tăng dần, chú ý ba cột: tỉ lệ chặn, tái cấu hình, "
            "và slot held.",
            "Vùng 1 — r = 0,05: cột held là [11, 11, 11], tức cả ba hạt giống đều giữ "
            "nguyên cấu hình ở toàn bộ 11 slot. Tái cấu hình bằng 0. GA ở đây không "
            "làm gì cả, và kết quả trùng khít với SA.",
            "Vùng 2 — r = 0,10: nhìn cột 'Khoảng'. Từ 3,91 % tới 14,88 % giữa ba hạt giống "
            "cùng một cấu hình. Đây là dấu hiệu kinh điển của vùng chuyển pha. "
            "Khuyến nghị vận hành: tránh.",
            "Vùng 3 — r ≥ 0,15: r = 0,20 và r = 0,30 cho kết quả giống nhau tới từng "
            "chữ số thập phân. Nghĩa là ở mức này ρ không còn là ràng buộc nữa.",
            "Một giả thuyết đã bị bác bỏ, nên kể: ban đầu chúng tôi nghĩ ρ lớn làm "
            "tìm kiếm lan man nên kết quả không đơn điệu. Sai — GA hội tụ về cùng một "
            "điểm bất kể ρ. Sự không đơn điệu nhỏ giữa 0,15 và 0,20 chỉ là nhiễu "
            "của hạt giống.",
            "Khuyến nghị thực tế: r = 0,15 là điểm vận hành, vì nó là giá trị nhỏ nhất "
            "nằm trong vùng bão hoà.",
        ],
        "Tham số thứ hai, và là đóng góp mới của nghiên cứu này.",
    )

    # ===================================================================== 48
    s = d.page("KẾT QUẢ", "Quét biên an toàn s — mặt đánh đổi và vách đứng")
    picture(s, fig("dynamic_safety_pareto.png", "safety_sweep"), M, BODY_Y + 0.02,
            5.9, 4.1, 1.52)
    bx = M + 6.10
    bw = W - M - bx
    rows = [
        ["s", "LP TB", "Lưu lượng bị chặn", "Slot held", "Vùng"],
        ["0", "274,8", "4,15 %", "[0, 0, 0]", "cơ sở"],
        ["0,05", "294,2", "2,03 %", "[0, 0, 0]", "lãi lớn"],
        ["0,10", "310,5", "1,13 %", "[0, 0, 1]", "lãi giảm dần"],
        ["0,15", "329,9", "0,43 %", "[0, 0, 0]", "tốt nhất"],
        ["0,20", "291,1", "18,65 %", "[12, 1, 0]", "lưỡi dao"],
        ["0,30", "175,0", "55,15 %", "[12, 12, 12]", "sụp đổ"],
    ]
    table(s, bx, BODY_Y + 0.05, bw, rows, [0.7, 1.1, 1.8, 1.5, 1.5], font=10.5,
          row_h=0.325, bold_rows=(2, 4))
    y = BODY_Y + 2.45
    callout(s, bx, y, bw,
            "Thêm 7 % lightpath (s = 0,05) cắt một nửa lưu lượng bị chặn. "
            "Cực tiểu chính xác số lightpath — đúng hàm mục tiêu của paper — "
            "là hàm mục tiêu SAI trong bối cảnh động.",
            accent=OK, icon="◆", h=0.90, fill=rgb_soft(OK), size=11.5)
    callout(s, bx, y + 1.00, bw,
            "Nhưng s ≥ 0,20 là vách đứng: repair đòi nhiều lightpath hơn mức ρ cho phép "
            "thay đổi, nên GA không chạm tới được và chuỗi rơi về hold. "
            "Tại s = 0,20 kết quả là [12, 1, 0] slot held — một lưỡi dao, không phải "
            "một điểm vận hành.",
            accent=BLOCK, icon="⚠", h=1.05, fill=rgb_soft(BLOCK), size=11.5)
    callout(s, M, BODY_Y + 4.28, 5.9,
            "Các điểm sụp đổ được vẽ bằng dấu ✗ riêng, KHÔNG nối vào mặt Pareto — "
            "nối chúng vào sẽ gợi ý sai rằng đó là một đánh đổi hợp lệ.",
            accent=MUTED, icon="▸", h=0.62, fill=PANEL, size=11)
    d.notes(
        s,
        "Trình bày đóng góp nghiên cứu mới, kèm giới hạn của nó.",
        [
            "Nhắc lại biên an toàn là gì: hệ số nhân vào tải khi tính số lightpath "
            "bắt buộc, để chừa chỗ cho request đến trong cửa sổ.",
            "Đọc bảng từ trên xuống. Từ s = 0 tới s = 0,15, đổi lightpath lấy giảm chặn, "
            "và tỉ lệ đổi rất có lợi: s = 0,05 thêm 7 % lightpath, cắt một nửa chặn.",
            "Nhấn khung xanh — đây là phát biểu nghiên cứu, không phải tinh chỉnh tham số. "
            "Hàm mục tiêu của paper là cực tiểu số lightpath. Trong bối cảnh động, "
            "hàm mục tiêu đó dẫn tới nghiệm tệ.",
            "Chuyển sang khung đỏ, nêu giới hạn: s ≥ 0,20 thì sụp. Giải thích cơ chế: "
            "repair đòi nhiều lightpath tới mức khoảng cách từ z⁰ vượt ρ, nên GA "
            "không có nghiệm khả thi nào trong ngân sách, và chuỗi rơi về hold.",
            "Một tự đính chính nên kể: ban đầu chúng tôi nói 'có vách đứng ở s ≥ 0,20'. "
            "Chạy ba hạt giống cho thấy s = 0,20 là lưỡi dao — cột held là [12, 1, 0], "
            "tức một hạt sụp hoàn toàn, một hạt gần như không sao, một hạt hoàn toàn ổn. "
            "Vách đứng thật nằm ở s = 0,30.",
            "Bài học phương pháp: một hạt giống không đủ để kết luận về một điểm tham số.",
        ],
        "So sánh với thuật toán của paper.",
    )

    # ===================================================================== 49
    s = d.page("KẾT QUẢ", "GA so với SA trên cùng bài toán động")
    cw2 = (CW - 0.40) / 2
    rows = [
        ["", "SA", "GA"],
        ["LP trung bình", "250,0", "272,6"],
        ["Lưu lượng bị chặn", "18,56 %", "5,17 %"],
        ["Lightpath-giờ", "5 500", "5 997"],
        ["Tái cấu hình", "0", "283"],
        ["Slot held / 11", "11", "1,0"],
    ]
    table(s, M, BODY_Y + 0.05, cw2 * 0.86, rows, [2.4, 1.5, 1.5], font=12,
          row_h=0.42, bold_rows=(5,))
    bullets(s, M + cw2 * 0.86 + 0.35, BODY_Y + 0.02, CW - cw2 * 0.86 - 0.35, 2.45, [
        ("SA dùng ít lightpath hơn — nhưng cột cuối giải thích tại sao: "
         "nó giữ nguyên cấu hình ở 11/11 slot.", 0),
        ("Nói cách khác, 250 lightpath của SA chính là cấu hình bootstrap chưa từng "
         "được cải thiện. Nó không tìm được bước đi nào trong ngân sách ρ.", 0, True),
        ("Hệ quả: tỉ lệ chặn của SA cao gấp 3,6 lần GA.", 0, True, BLOCK),
        ("Đây không phải kết luận rằng SA kém hơn về bản chất. Nó là quan sát rằng "
         "trên bài toán cuốn chiếu có ngân sách ρ chặt, cơ chế láng giềng của SA "
         "khó tìm được bước đi vừa khả thi vừa cải thiện.", 0),
    ], size=11.5)
    y = BODY_Y + 2.70
    rect(s, M, y, CW, 1.25, fill=rgb_soft(SA), radius=0.06,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, y, 0.08, 1.25, fill=SA)
    tf = textbox(s, M + 0.30, y + 0.14, CW - 0.6, 1.0)
    para(tf, "Vì sao SA cần dùng chung cấu hình bootstrap với GA", size=13, bold=True,
         color=SA, font=HEAD, first=True, space_after=6, line=1.0)
    para(tf, "SA từ chối bắt đầu từ một cấu hình không khả thi. Mà y⁰ (175 lightpath) "
             "KHÔNG khả thi so với nhu cầu ~5,4 Tbps của slot 0 — nó thiếu dung lượng "
             "trầm trọng. Nếu để SA tự xoay xở, nó dừng ngay ở slot đầu và không có gì "
             "để so sánh. Vì vậy ta tính cấu hình bootstrap MỘT LẦN và giao cho cả hai "
             "thuật toán cùng xuất phát từ đó.",
         size=11.5, color=INK, space_after=0, line=1.07)
    callout(s, M, y + 1.42, CW,
            "Nhận xét công bằng: ở r = 0,05, GA cũng cho đúng kết quả của SA "
            "(251,3 lightpath, 18,37 % chặn, 11 slot held). Khác biệt không nằm ở "
            "chất lượng thuật toán nói chung, mà ở khả năng tận dụng ngân sách ρ khi "
            "ngân sách đó đủ rộng.",
            accent=MUTED, icon="▸", h=0.70, fill=PANEL)
    d.notes(
        s,
        "So sánh với thuật toán của paper một cách công bằng, không overclaim.",
        [
            "Đọc bảng. Dừng ở hai hàng cuối — chúng giải thích toàn bộ phần còn lại.",
            "Nói rõ: nếu chỉ nhìn hàng đầu, SA thắng. Nhưng hàng 'slot held' bằng 11 "
            "nghĩa là SA chưa bao giờ thay đổi cấu hình. Con số lightpath của nó là "
            "con số của cấu hình bootstrap.",
            "Khung tím: chi tiết kỹ thuật phải nói, vì nếu không người nghe sẽ hỏi "
            "'sao không để SA chạy độc lập hoàn toàn'. Câu trả lời: nó không chạy được, "
            "vì y⁰ không khả thi và SA từ chối khởi đầu từ cấu hình không khả thi.",
            "Khung xám cuối là phần quan trọng nhất về mặt liêm chính học thuật: "
            "ở ρ chặt, GA cũng hành xử y hệt SA. Nên kết luận đúng không phải "
            "'GA tốt hơn SA', mà 'GA tận dụng được ngân sách ρ rộng, SA thì không'.",
            "Nếu có người hỏi về ngân sách tính toán: GA dùng 8 000 đánh giá mỗi slot, "
            "nhiều hơn SA đáng kể. Đây chưa phải so sánh cùng ngân sách, và nên nói thẳng.",
        ],
        "Những gì học được trong quá trình triển khai.",
    )

    # ===================================================================== 50
    s = d.section(
        7, "Phát hiện và kết luận",
        "Ba lỗi mô hình phải sửa trước khi có bất kỳ con số nào đáng tin, "
        "và những gì bộ kiểm thử bảo đảm.",
        ["Ba lỗi mô hình phát hiện khi chạy dữ liệu thật",
         "Một lựa chọn mô hình của chúng tôi, không có trong paper",
         "304 test và nguyên tắc bảo toàn hành vi",
         "Cách chạy lại toàn bộ nghiên cứu",
         "Kết luận và hướng tiếp theo"],
        accent=TEAL)
    d.notes(
        s, "Chuyển sang phần đúc kết.",
        ["Câu dẫn: 'Phần này nói về những gì đã sai trước khi đúng — "
         "thường hữu ích hơn phần kết quả.'"],
        "Ba lỗi mô hình.",
    )

    # ===================================================================== 51
    s = d.page("PHÁT HIỆN", "Ba lỗi mô hình phải sửa trước khi có số đáng tin")
    findings = [
        ("1 · Lightpath nội bộ PoP không decode được", BLOCK,
         "Triệu chứng", "Mọi nghiệm đều không khả thi, không rõ nguyên nhân.",
         "Nguyên nhân", "11/70 IP link nối hai router trong cùng một PoP ⇒ danh sách "
         "cạnh quang rỗng ⇒ hàm gán bước sóng trả None ⇒ decode thất bại.",
         "Cách sửa", "LOCAL_SLOT = −1: bỏ qua kiểm tra phổ, giữ nguyên mọi phép đếm khác."),
        ("2 · Không có ràng buộc transceiver", BLOCK,
         "Triệu chứng", "GA cho nghiệm «đẹp» nhưng không tồn tại được trên phần cứng.",
         "Nguyên nhân", "Nhánh strict chỉ kiểm flow, capacity, mapping, spectrum, MBB, ρ. "
         "Định tuyến ngắn nhất ngây thơ cần 113 bộ thu phát ở ip_14 trong khi chỉ có 100.",
         "Cách sửa", "Thêm ràng buộc cứng, VÀ ba chỗ khác: hàm ước lượng nhanh, "
         "hàm chọn arc mục tiêu, và điểm vi phạm phải theo độ lớn chứ không chỉ đếm."),
        ("3 · Hai chiều của một sợi rơi vào hai khoá chiếm dụng", BLOCK,
         "Triệu chứng", "147 vi phạm ánh xạ trên dữ liệu thật.",
         "Nguyên nhân", "Hàm lấy cạnh quang trả về hop thô, nên hai lightpath ngược chiều "
         "trên cùng một sợi được ghi vào hai khoá khác nhau — xung đột bước sóng thật "
         "nhưng validator không thấy.",
         "Cách sửa", "Chính tắc hoá ngay trong hàm đó và dùng lại nó ở hàm kiểm ánh xạ."),
    ]
    y = BODY_Y + 0.02
    for i, (title, col, l1, t1, l2, t2, l3, t3) in enumerate(findings):
        by = y + i * 1.46
        rect(s, M, by, CW, 1.34, fill=WHITE, line=LINE, line_w=0.75, radius=0.06,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, M, by, 0.08, 1.34, fill=col)
        tf = textbox(s, M + 0.28, by + 0.12, 3.1, 1.1)
        para(tf, title, size=12.5, bold=True, color=INK, first=True, space_after=0,
             line=1.04)
        for j, (lab, txt, c) in enumerate([(l1, t1, MUTED), (l2, t2, INK),
                                           (l3, t3, OK)]):
            tx = M + 3.55 + j * 2.95
            tf2 = textbox(s, tx, by + 0.12, 2.80, 1.1)
            para(tf2, lab, size=9.5, bold=True, color=col if j < 2 else OK,
                 first=True, space_after=3, line=1.0)
            para(tf2, txt, size=10, color=c, space_after=0, line=1.04)
    callout(s, M, y + 3 * 1.46 + 0.02, CW,
            "Điểm chung của cả ba: không lỗi nào làm chương trình báo lỗi. "
            "Chúng chỉ làm chương trình giải đúng một bài toán khác. "
            "Đó là lý do mọi con số trong bản trình bày này đều kèm một khẳng định "
            "có thể kiểm chứng được.",
            accent=BLOCK, icon="⚠", h=0.70, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Kể ba câu chuyện gỡ lỗi — phần này thường được người nghe kỹ thuật "
        "đánh giá cao nhất.",
        [
            "Mỗi lỗi kể theo ba nhịp: triệu chứng, nguyên nhân, cách sửa. "
            "Đừng nhảy thẳng vào nguyên nhân.",
            "Lỗi 1: đáng nhớ vì thông tin đã có sẵn trong dữ liệu — bộ sinh đánh dấu "
            "'local_collocation' — chỉ là ta chưa đọc tới.",
            "Lỗi 2: đáng nhớ vì nó cho thấy một ràng buộc thiếu không làm chương trình "
            "sai, mà làm nó tối ưu quá mức. GA rất giỏi tìm ra những lỗ hổng như vậy.",
            "Thêm chi tiết về lỗi 2 nếu còn thời gian: thêm ràng buộc vào validator là "
            "chưa đủ. Phải sửa ba chỗ nữa, vì nếu hàm ước lượng nhanh không biết về "
            "transceiver thì GA không có tín hiệu nào để đi về phía nghiệm khả thi.",
            "Lỗi 3: 147 vi phạm trên dữ liệu thật, phát hiện khi chạy lần đầu trên "
            "topology đầy đủ. Nhấn rằng đây là lỗi im lặng — validator báo khả thi "
            "cho một cấu hình có xung đột bước sóng thật.",
            "Kết bằng khối đỏ: đó là lý do của toàn bộ công sức làm test.",
        ],
        "Còn một lựa chọn mô hình của chúng tôi cần nói rõ.",
    )

    # ===================================================================== 52
    s = d.page("PHÁT HIỆN", "Một lựa chọn mô hình của chúng tôi — và vì sao nó tuỳ chọn")
    cw2 = (CW - 0.40) / 2
    rect(s, M, BODY_Y + 0.02, CW, 1.45, fill=rgb_soft(GREEDY), radius=0.06,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, M, BODY_Y + 0.02, 0.08, 1.45, fill=GREEDY)
    tf = textbox(s, M + 0.30, BODY_Y + 0.16, CW - 0.6, 1.2)
    para(tf, "Kiểm tra transceiver ở trạng thái chuyển tiếp (MBB-transceiver)",
         size=13.5, bold=True, color=AMBER, font=HEAD, first=True, space_after=6,
         line=1.0)
    para(tf, "Paper ràng buộc make-before-break CHỈ trên phổ: z⁰ ∪ q⁺ không được chồng "
             "lấn bước sóng. Chúng tôi mở rộng thêm: trạng thái z⁰ ∪ q⁺ cũng phải thoả "
             "giới hạn transceiver — vì trong pha chuyển tiếp, lightpath cũ và mới "
             "cùng tồn tại nên cùng chiếm bộ thu phát. Về mặt vật lý điều này hợp lý. "
             "Nhưng nó KHÔNG có trong paper, và nó khắt khe hơn đáng kể.",
         size=11.5, color=INK, space_after=0, line=1.07)
    y = BODY_Y + 1.68
    tf2 = textbox(s, M, y, CW, 0.3)
    para(tf2, "Cách chúng tôi tìm ra nguyên nhân thật của hiện tượng «slot bị giữ nguyên»",
         size=12.5, bold=True, color=INK, first=True, space_after=0, line=1.0)
    hyp = [
        ("Giả thuyết 1", "ρ quá chặt", BLOCK,
         "Chạy slot 4 ở ρ = 55 / 110 / 300 / 100 000 → kết quả GIỐNG HỆT NHAU. "
         "Bác bỏ: ρ không phải nguyên nhân."),
        ("Giả thuyết 2", "GA chưa đủ ngân sách tìm kiếm", BLOCK,
         "Tăng ngân sách đánh giá không đổi kết quả. Bác bỏ."),
        ("Nguyên nhân thật", "chính lựa chọn mô hình của chúng tôi", OK,
         "Tắt kiểm tra MBB-transceiver → slot giải được ngay. "
         "Ràng buộc do chúng tôi thêm vào chính là thứ chặn đường."),
    ]
    bw = (CW - 0.28 * 2) / 3
    for i, (lab, name, col, desc) in enumerate(hyp):
        bx = M + i * (bw + 0.28)
        rect(s, bx, y + 0.34, bw, 1.28, fill=WHITE, line=col, line_w=1.2, radius=0.07,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        rect(s, bx, y + 0.34, bw, 0.065, fill=col)
        tf3 = textbox(s, bx + 0.16, y + 0.52, bw - 0.32, 1.05)
        para(tf3, lab, size=9.5, bold=True, color=col, first=True, space_after=3,
             line=1.0)
        para(tf3, name, size=12, bold=True, color=INK, space_after=5, line=1.0)
        para(tf3, desc, size=10, color=MUTED, space_after=0, line=1.04)
        if i < 2:
            rect(s, bx + bw + 0.05, y + 0.90, 0.18, 0.18, fill=MUTED,
                 shape=MSO_SHAPE.RIGHT_ARROW)
    callout(s, M, y + 1.78, CW,
            "Quyết định: giữ ràng buộc trong mã nhưng làm nó TUỲ CHỌN "
            "(cờ --no-mbb-transceivers). Kết quả chính được chạy với mô hình của paper "
            "để so sánh được; mô hình khắt khe hơn vẫn chạy được cho ai cần.",
            accent=OK, icon="✓", h=0.66, fill=rgb_soft(OK))
    callout(s, M, y + 2.56, CW,
            "Một tự đính chính: chúng tôi từng kết luận «biên an toàn hầu như không mua "
            "được gì». Kết luận đó sai — nó bị nhiễu bởi chính ràng buộc này đang bật. "
            "Với mô hình của paper, s = 0,05 cắt 53 % lưu lượng bị chặn.",
            accent=BLOCK, icon="⚠", h=0.66, fill=rgb_soft(BLOCK))
    d.notes(
        s,
        "Trình bày một lựa chọn mô hình của chính mình một cách minh bạch, "
        "kèm quá trình chẩn đoán.",
        [
            "Bắt đầu bằng việc phân biệt rõ: paper ràng buộc MBB chỉ trên phổ. "
            "Phần mở rộng sang transceiver là của chúng tôi.",
            "Lập luận vật lý ủng hộ nó: trong pha chuyển tiếp, lightpath cũ chưa tháo "
            "và lightpath mới đã dựng, nên cả hai cùng chiếm bộ thu phát.",
            "Nhưng nó gây hậu quả. Kể quá trình chẩn đoán theo ba bước trong hình.",
            "Bước quan trọng nhất về mặt phương pháp là giả thuyết 1: chạy cùng một slot "
            "ở bốn mức ρ chênh nhau ba bậc độ lớn, và nhận kết quả GIỐNG HỆT NHAU. "
            "Kết quả giống hệt nhau là tín hiệu rất mạnh rằng ρ không phải biến ràng buộc.",
            "Kết luận: thủ phạm là chính ràng buộc mình thêm vào. Đây là loại kết luận "
            "khó chấp nhận nhưng phải nói.",
            "Khối đỏ cuối: tự đính chính. Nói thẳng rằng một kết luận trước đó của "
            "chúng tôi sai, và sai vì bị nhiễu bởi ràng buộc này. "
            "Nêu ra chủ động thì đáng tin hơn là để người khác tìm thấy.",
        ],
        "Những gì bộ kiểm thử bảo đảm.",
    )

    # ===================================================================== 53
    s = d.page("PHÁT HIỆN", "Kiểm thử: 304 test và nguyên tắc bảo toàn hành vi")
    y = BODY_Y + 0.02
    cats = [
        ("Ảnh chụp vàng", OK,
         "Chụp TRƯỚC khi sửa bất kỳ dòng nào, commit riêng. Lưu cả chromosome tốt nhất, "
         "báo cáo ràng buộc, số lần đánh giá, lịch sử thứ hạng, VÀ digest trạng thái bộ "
         "sinh số ngẫu nhiên. Digest này gãy khi có BẤT KỲ lần rút ngẫu nhiên thừa hoặc thiếu."),
        ("Đồng nhất hàm mục tiêu", GA,
         "So objective_cost với biểu thức cũ chép nguyên văn trên ~500 tổ hợp ngẫu nhiên, "
         "khẳng định cả == lẫn repr() giống nhau — tức giống tới từng bit."),
        ("Ổn định hash dataset", SA,
         "Quét toàn bộ datasets/ và results/instances/, khẳng định hash được tái tạo "
         "đúng như đã lưu. Đây là test duy nhất chứng minh mẹo giữ schema v2 hoạt động."),
        ("Nối chuỗi rolling", BLOCK,
         "Dựng cố ý một nghiệm chứa gene slot_hint = None, khẳng định tổng chữ ký baseline "
         "của slot sau bằng đúng tổng số lightpath của slot trước."),
        ("Bảo toàn lưu lượng", TEAL,
         "offered = carried + blocked tới 1e-6 ở mọi cửa sổ và trên tổng; "
         "nhận-rồi-rời khôi phục chính xác trạng thái; lp_count bất biến trong cửa sổ."),
        ("Tất định", GREEDY,
         "Hai lần chạy cùng hạt giống cho CSV giống hệt từng byte (trừ cột thời gian chạy). "
         "Digest trạng thái ngẫu nhiên toàn cục không đổi ⇒ không module nào chạm RNG chung."),
    ]
    cw3 = (CW - 0.28 * 2) / 3
    for i, (name, col, desc) in enumerate(cats):
        r, c = divmod(i, 3)
        bx = M + c * (cw3 + 0.28)
        by = y + r * 1.52
        card(s, bx, by, cw3, 1.38, name, desc, accent=col, title_size=12.5,
             body_size=10.5)
    y2 = y + 3.12
    stats_row = [
        ("304", "test, chạy trong vài giây", OK),
        ("≈ 2 s", "toàn pipeline trên fixture tí hon", TEAL),
        ("0", "test cần tới bộ dữ liệu thật", GA),
        ("1", "fixture tổng hợp 5 PoP / 6 router / 40 request", SA),
    ]
    for i, (v, lbl, col) in enumerate(stats_row):
        stat(s, M + i * (CW / 4), y2, CW / 4 - 0.25, v, lbl, color=col, vsize=26,
             lsize=10.5)
    callout(s, M, y2 + 1.10, CW,
            "Nguyên tắc: mọi tính năng mới mặc định TẮT, và khi tắt thì hành vi phải "
            "giống hệt bản cũ tới từng bit. Bộ test chạy xanh KỂ CẢ khi không có bộ dữ "
            "liệu thật — một fixture tổng hợp tí hon gánh toàn bộ pipeline.",
            accent=OK, icon="✓", h=0.66, fill=rgb_soft(OK))
    d.notes(
        s,
        "Trả lời câu hỏi «làm sao tin được những con số này» bằng cơ chế cụ thể, "
        "không bằng lời cam đoan.",
        [
            "Sáu thẻ, mỗi thẻ một câu. Không cần đọc hết chi tiết.",
            "Dừng ở thẻ 'Ảnh chụp vàng'. Nhấn hai điểm: chụp TRƯỚC khi sửa, và chụp cả "
            "trạng thái bộ sinh số ngẫu nhiên. Cái thứ hai là công cụ sắc nhất — "
            "nó gãy khi có bất kỳ lần rút ngẫu nhiên thừa hoặc thiếu, kể cả khi "
            "kết quả cuối vẫn giống nhau một cách tình cờ.",
            "Thẻ 'Nối chuỗi rolling' là test giá trị nhất của cả bộ: nó bắt đúng cái bẫy "
            "đã nói ở phần 05.",
            "Nhấn con số 0 trong hàng thống kê: không test nào cần bộ dữ liệu thật. "
            "Nghĩa là ai clone repo về cũng chạy được toàn bộ bộ test ngay.",
            "Nếu có người hỏi về thời gian chạy: toàn bộ 304 test dưới mười giây, "
            "vì fixture được thiết kế tí hon có chủ đích.",
        ],
        "Cách chạy lại toàn bộ nghiên cứu.",
    )

    # ===================================================================== 54
    s = d.page("PHÁT HIỆN", "Cách chạy lại toàn bộ nghiên cứu")
    cmds = [
        ("Chạy bộ kiểm thử", "pytest -q", OK),
        ("Kết quả chính — bốn phương pháp",
         "python run_dynamic_study.py \\\n"
         "    --methods ga,sa,greedy,y0 --seeds 42,43,44 \\\n"
         "    --rho-ratios 0.15 --safety-margins 0.0 \\\n"
         "    --no-mbb-transceivers \\\n"
         "    --study-dir figures/dynamic_study/ga_vs_sa", GA),
        ("Quét ngân sách ρ",
         "python run_dynamic_study.py --resume \\\n"
         "    --rho-ratios 0.05,0.10,0.15,0.20,0.30 \\\n"
         "    --seeds 42,43,44 --no-mbb-transceivers \\\n"
         "    --study-dir figures/dynamic_study/rho_sweep", SA),
        ("Quét biên an toàn",
         "python run_dynamic_study.py --resume \\\n"
         "    --safety-margins 0.0,0.05,0.10,0.15,0.20,0.30 \\\n"
         "    --rho-ratios 0.15 --seeds 42,43,44 \\\n"
         "    --no-mbb-transceivers \\\n"
         "    --study-dir figures/dynamic_study/safety_sweep", GREEDY),
        ("Sinh toàn bộ hình",
         "python plot_dynamic_study.py \\\n"
         "    --study-dir figures/dynamic_study/ga_vs_sa", TEAL),
    ]
    cw2 = (CW - 0.40) / 2
    cols = [(M, cmds[:3]), (M + cw2 + 0.40, cmds[3:])]
    bottom = BODY_Y
    for cx, group in cols:
        y = BODY_Y + 0.02
        for label, cmd, col in group:
            lines = cmd.split("\n")
            h = 0.26 + 0.20 * len(lines)
            tf = textbox(s, cx, y, cw2, 0.26)
            para(tf, label, size=11.5, bold=True, color=col, first=True,
                 space_after=0, line=1.0)
            code(s, cx, y + 0.28, cw2, h, lines, size=9.5)
            y += 0.28 + h + 0.22
        bottom = max(bottom, y)
    y = bottom + 0.10
    callout(s, M, y, CW * 0.62,
            "Cờ --resume bỏ qua mọi tổ hợp đã chạy xong, nên một lần chạy bị ngắt "
            "có thể tiếp tục mà không mất công.",
            accent=OK, icon="✓", h=0.58, fill=rgb_soft(OK), size=11.5)
    callout(s, M + CW * 0.645, y, CW * 0.355,
            "Vị trí bộ dữ liệu: --dataset-root, hoặc biến môi trường, hoặc "
            "configs/dynamic_study.json.",
            accent=MUTED, icon="▸", h=0.58, fill=PANEL, size=11.5)
    d.notes(
        s,
        "Để người nghe có thể tự tái lập — đây là yêu cầu tối thiểu của một kết quả "
        "nghiên cứu.",
        [
            "Không đọc to từng lệnh. Chỉ nói: 'tất cả nằm trên một slide, và đây là "
            "đúng những lệnh đã tạo ra mọi hình trong bản trình bày này.'",
            "Nhấn cờ --no-mbb-transceivers xuất hiện trong cả ba lệnh chạy nghiên cứu — "
            "nhắc lại lựa chọn mô hình đã giải thích ở slide trước.",
            "Nhấn --resume: nghiên cứu này chạy nhiều giờ, nên khả năng tiếp tục sau khi "
            "ngắt là bắt buộc chứ không phải tiện nghi.",
            "Nếu ai hỏi thời gian: toàn bộ lưới tham số mất vài giờ trên một máy. "
            "Chi phí decode thuần chỉ khoảng 13 phút; phần còn lại là repair và các toán tử.",
        ],
        "Kết luận.",
    )

    # ===================================================================== 55
    s = d.page("KẾT LUẬN", "Kết luận và hướng tiếp theo")
    cw2 = (CW - 0.40) / 2
    tf = textbox(s, M, BODY_Y + 0.02, cw2, 0.3)
    para(tf, "Đã làm được", size=13, bold=True, color=OK, font=HEAD, first=True,
         space_after=0, line=1.0)
    bullets(s, M, BODY_Y + 0.36, cw2, 2.85, [
        ("Đưa GA từ bài toán tĩnh một lần giải sang vòng lặp cuốn chiếu 12 slot "
         "trên dòng thời gian 24 giờ, với z⁰ nối chuỗi nhất quán về mặt vật lý.", 0),
        ("Giảm lưu lượng bị chặn từ 54,84 % (không tối ưu) xuống 5,17 %, "
         "dùng ít lightpath hơn phương pháp tham lam 10,0 %.", 0, True, OK),
        ("Vẽ được hình ảnh hưởng của ρ — hình mà paper gốc còn thiếu — và chỉ ra "
         "ba vùng hành vi rõ rệt.", 0),
        ("Chỉ ra rằng cực tiểu chính xác số lightpath là hàm mục tiêu SAI trong bối cảnh "
         "động: thêm 7 % lightpath cắt một nửa lưu lượng bị chặn.", 0, True, OK),
        ("Phát hiện và sửa ba lỗi mô hình mà không lỗi nào làm chương trình báo lỗi.", 0),
        ("304 test, chạy được không cần bộ dữ liệu thật; mọi tính năng mới mặc định tắt "
         "và khi tắt thì hành vi giống bản cũ tới từng bit.", 0),
    ], size=11.5, gcolor=OK)
    tf2 = textbox(s, M + cw2 + 0.40, BODY_Y + 0.02, cw2, 0.3)
    para(tf2, "Hướng tiếp theo", size=13, bold=True, color=GA, font=HEAD, first=True,
         space_after=0, line=1.0)
    bullets(s, M + cw2 + 0.40, BODY_Y + 0.36, cw2, 2.85, [
        ("So sánh cùng ngân sách tính toán với SA — hiện GA dùng nhiều lần đánh giá "
         "hơn đáng kể, nên chưa kết luận được về tốc độ.", 0),
        ("Thử khoảng tái tối ưu khác 2 giờ: 1 giờ và 4 giờ, để thấy đánh đổi giữa "
         "chi phí tái cấu hình và lưu lượng bị chặn.", 0),
        ("Đưa biên an toàn thành biến quyết định của GA thay vì tham số cố định — "
         "để nó tự chọn arc nào cần chừa chỗ.", 0),
        ("Bật trọng số γ và δ (tái cấu hình, đổi đường) và khảo sát mặt Pareto ba chiều.", 0),
        ("Dự báo nhu cầu: hiện GA chỉ nhìn tập request đang sống tại tₙ. "
         "Nếu dự báo được cửa sổ tới, biên an toàn có thể thay bằng dự phòng có định hướng.", 0),
        ("Đưa tầng user–CDN vào GA thay vì giải tham lam, để có tối ưu toàn cục "
         "ba tầng.", 0),
    ], size=11.5, gcolor=GA)
    y = BODY_Y + 3.38
    final = [
        ("54,84 % → 5,17 %", "lưu lượng bị chặn", BLOCK),
        ("272,6", "lightpath trung bình", GA),
        ("r = 0,15", "điểm vận hành khuyến nghị", OK),
        ("304", "test", TEAL),
    ]
    for i, (v, lbl, col) in enumerate(final):
        stat(s, M + i * (CW / 4), y, CW / 4 - 0.25, v, lbl, color=col, vsize=26,
             lsize=11)
    callout(s, M, y + 1.12, CW,
            "Thông điệp mang về: trong mạng có demand động, mục tiêu không phải là ít "
            "lightpath nhất, mà là lightpath nằm đúng chỗ tại đúng thời điểm — và ngân "
            "sách tái cấu hình ρ chính là thứ quyết định ta làm được điều đó tới đâu.",
            accent=GA, icon="◆", h=0.68)
    d.notes(
        s,
        "Chốt lại bằng những gì đã chứng minh được và những gì còn mở, không overclaim.",
        [
            "Cột trái: đọc sáu gạch đầu dòng, dừng ở hai dòng in đậm.",
            "Cột phải: sáu hướng tiếp theo. Dừng ở dòng đầu — so sánh cùng ngân sách "
            "tính toán — vì đó là giới hạn lớn nhất của kết quả hiện tại và nên "
            "chủ động nêu.",
            "Bốn con số cuối là thứ người nghe nên nhớ nếu quên hết phần còn lại.",
            "Đọc to câu trong khung xanh cuối cùng và dừng lại. Đó là một câu, "
            "và nó tóm được cả bài.",
            "Nếu còn thời gian, mời câu hỏi về ba điểm: lựa chọn mô hình MBB-transceiver, "
            "vùng chuyển pha ở r = 0,10, và vách đứng của biên an toàn.",
        ],
        "Kết thúc. Mời câu hỏi.",
    )
