"""Bộ dựng slide tối giản trên python-pptx (không có node ⇒ không dùng pptxgenjs).

Mọi slide được vẽ tay trên layout trống để kiểm soát hoàn toàn bố cục.
Dùng chung một bảng màu khớp với màu của các hình trong figures/dynamic_study
để slide và biểu đồ đọc liền mạch.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

# --------------------------------------------------------------------------- màu

NAVY = RGBColor(0x10, 0x20, 0x3A)        # nền tối
NAVY2 = RGBColor(0x1B, 0x2B, 0x4B)       # khối mã / nền phụ tối
PAPER = RGBColor(0xF6, 0xF8, 0xFB)       # nền sáng
PANEL = RGBColor(0xEC, 0xF1, 0xF8)       # thẻ nền sáng
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x17, 0x23, 0x3A)         # chữ chính
MUTED = RGBColor(0x5A, 0x6B, 0x85)       # chữ phụ
LINE = RGBColor(0xD3, 0xDD, 0xEA)        # viền nhạt

GA = RGBColor(0x25, 0x63, 0xEB)          # xanh GA — khớp hình
SA = RGBColor(0x7C, 0x3A, 0xED)          # tím SA
GREEDY = RGBColor(0xD9, 0x77, 0x06)      # cam tham lam
Y0 = RGBColor(0x6B, 0x72, 0x80)          # xám y0
BLOCK = RGBColor(0xDC, 0x26, 0x26)       # đỏ blocking
OK = RGBColor(0x05, 0x96, 0x69)          # xanh lá lightpath
TEAL = RGBColor(0x0E, 0x74, 0x90)
AMBER = RGBColor(0xB4, 0x5B, 0x04)

HEAD = "Cambria"
BODY = "Calibri"
MONO = "Consolas"

# ------------------------------------------------------------------------ hình học

W, H = 13.333, 7.5
M = 0.62
CW = W - 2 * M
KICKER_Y = 0.38
TITLE_Y = 0.66
RULE_Y = 1.42
BODY_Y = 1.68
BODY_H = 5.20
FOOTER_Y = 6.98

FOOTER_TEXT = "HUST · IP-over-EON · GA tái tối ưu cuốn chiếu trên demand động"


# ------------------------------------------------------------------------- cơ bản

def _solid(shape, color):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def _noline(shape):
    shape.line.fill.background()


def rect(slide, x, y, w, h, fill=None, line=None, line_w=1.0, radius=None,
         shape=MSO_SHAPE.RECTANGLE, adj=None):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sp.fill.background()
    else:
        _solid(sp, fill)
    if line is None:
        _noline(sp)
    else:
        sp.line.color.rgb = line
        sp.line.width = Pt(line_w)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sp.adjustments[0] = radius
    if adj is not None:
        for i, v in enumerate(adj):
            sp.adjustments[i] = v
    sp.shadow.inherit = False
    sp.text_frame.word_wrap = True
    return sp


def textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    return tf


def para(tf, text="", size=13.5, color=INK, bold=False, italic=False, font=BODY,
         align=PP_ALIGN.LEFT, space_before=0, space_after=5, line=1.02,
         first=False, indent=0.0, hanging=0.0):
    p = tf.paragraphs[0] if (first and not tf.paragraphs[0].runs) else tf.add_paragraph()
    p.alignment = align
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    p.line_spacing = line
    if indent or hanging:
        pPr = p._p.get_or_add_pPr()
        if indent:
            pPr.set("marL", str(int(Inches(indent))))
        if hanging:
            pPr.set("indent", str(int(Inches(-hanging))))
    if text:
        r = p.add_run()
        r.text = text
        f = r.font
        f.size = Pt(size)
        f.bold = bold
        f.italic = italic
        f.name = font
        f.color.rgb = color
    return p


def runs(p, parts, size=13.5, font=BODY):
    """parts = [(text, color, bold) | (text, color) | text]"""
    for part in parts:
        if isinstance(part, str):
            text, color, bold = part, INK, False
        elif len(part) == 2:
            (text, color), bold = part, False
        else:
            text, color, bold = part
        r = p.add_run()
        r.text = text
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = font
        r.font.color.rgb = color
    return p


def bullets(slide, x, y, w, h, items, size=13.5, color=INK, glyph="•",
            gcolor=GA, space_after=7, line=1.03):
    """items: str | (text, level) | (text, level, bold) | (text, level, bold, color)"""
    tf = textbox(slide, x, y, w, h)
    first = True
    for item in items:
        if isinstance(item, str):
            text, level, bold, col = item, 0, False, color
        else:
            text = item[0]
            level = item[1] if len(item) > 1 else 0
            bold = item[2] if len(item) > 2 else False
            col = item[3] if len(item) > 3 else color
        if text == "":
            # phải có run, nếu không PowerPoint dùng cỡ chữ mặc định 18pt
            para(tf, " ", size=5, space_after=0, first=first)
            first = False
            continue
        p = para(tf, "", size=size, space_after=space_after, line=line, first=first,
                 indent=0.26 + 0.30 * level, hanging=0.26)
        first = False
        g = p.add_run()
        g.text = (glyph if level == 0 else "–") + "  "
        g.font.size = Pt(size)
        g.font.name = BODY
        g.font.bold = True
        g.font.color.rgb = gcolor if level == 0 else MUTED
        r = p.add_run()
        r.text = text
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = BODY
        r.font.color.rgb = col
    return tf


def code(slide, x, y, w, h, lines, size=11.0, fill=NAVY2, color=RGBColor(0xDC, 0xE6, 0xF5),
         accents=None):
    """accents: dict {chỉ số dòng: màu}.  Khung tự giãn nếu h quá thấp."""
    needed = 0.23 + len(lines) * (size * 1.06 * 1.22 / 72.0 + 1.5 / 72.0)
    h = max(h, needed)
    box = rect(slide, x, y, w, h, fill=fill, radius=0.04,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tf = box.text_frame
    tf.margin_left = Inches(0.17)
    tf.margin_right = Inches(0.12)
    tf.margin_top = Inches(0.13)
    tf.margin_bottom = Inches(0.10)
    accents = accents or {}
    for i, text in enumerate(lines):
        # dòng trống vẫn phải có run, nếu không nó render ở cỡ mặc định 18pt
        para(tf, text or " ", size=size, font=MONO, color=accents.get(i, color),
             space_after=1.5, line=1.06, first=(i == 0))
    return box


def card(slide, x, y, w, h, title, body=None, accent=GA, fill=WHITE, title_size=13.5,
         body_size=12.0, bar=True, body_color=MUTED, items=None):
    sp = rect(slide, x, y, w, h, fill=fill, line=LINE, line_w=0.75, radius=0.06,
              shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    if bar:
        rect(slide, x, y, 0.075, h, fill=accent)
    tx = x + (0.26 if bar else 0.16)
    tw = w - (0.42 if bar else 0.32)
    tf = textbox(slide, tx, y + 0.15, tw, h - 0.26)
    para(tf, title, size=title_size, bold=True, color=INK, first=True, space_after=4)
    if body:
        para(tf, body, size=body_size, color=body_color, line=1.05, space_after=3)
    if items:
        for it in items:
            p = para(tf, "", size=body_size, space_after=2.5, line=1.04,
                     indent=0.2, hanging=0.2)
            g = p.add_run()
            g.text = "– "
            g.font.size = Pt(body_size)
            g.font.name = BODY
            g.font.color.rgb = accent
            r = p.add_run()
            r.text = it
            r.font.size = Pt(body_size)
            r.font.name = BODY
            r.font.color.rgb = body_color
    return sp


def stat(slide, x, y, w, value, label, color=GA, vsize=34, lsize=11.5, sub=None):
    tf = textbox(slide, x, y, w, 1.3)
    para(tf, value, size=vsize, bold=True, color=color, font=HEAD, first=True,
         space_after=1, line=0.95)
    para(tf, label, size=lsize, color=MUTED, space_after=1, line=1.0)
    if sub:
        para(tf, sub, size=10, color=MUTED, italic=True, line=1.0)
    return tf


def table(slide, x, y, w, rows, col_w, font=11.0, row_h=0.31, head_h=0.34,
          head_fill=NAVY, head_color=WHITE, zebra=PANEL, aligns=None,
          bold_rows=(), accent_col=None, accent_color=GA):
    n_rows, n_cols = len(rows), len(rows[0])
    total = sum(col_w)
    scale = w / total
    shape = slide.shapes.add_table(
        n_rows, n_cols, Inches(x), Inches(y), Inches(w),
        Inches(head_h + row_h * (n_rows - 1)))
    tbl = shape.table
    tbl.first_row = True
    tbl.horz_banding = False
    for j, cwid in enumerate(col_w):
        tbl.columns[j].width = Emu(int(Inches(cwid * scale)))
    tbl.rows[0].height = Inches(head_h)
    for i in range(1, n_rows):
        tbl.rows[i].height = Inches(row_h)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = head_fill
            elif zebra is not None and i % 2 == 0:
                cell.fill.fore_color.rgb = zebra
            else:
                cell.fill.fore_color.rgb = WHITE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if aligns:
                p.alignment = aligns[j]
            else:
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(font)
            r.font.name = BODY
            if i == 0:
                r.font.bold = True
                r.font.color.rgb = head_color
            else:
                r.font.bold = (i in bold_rows)
                if accent_col is not None and j == accent_col:
                    r.font.color.rgb = accent_color
                    r.font.bold = True
                else:
                    r.font.color.rgb = INK if i in bold_rows else RGBColor(0x2C, 0x3A, 0x52)
    return tbl


def picture(slide, path, x, y, w, h, ar, border=True):
    """Đặt ảnh vừa khít hộp (x, y, w, h), giữ tỉ lệ ar = rộng/cao."""
    if w / h > ar:
        ph, pw = h, h * ar
    else:
        pw, ph = w, w / ar
    px = x + (w - pw) / 2
    py = y + (h - ph) / 2
    if border:
        rect(slide, px - 0.055, py - 0.055, pw + 0.11, ph + 0.11, fill=WHITE,
             line=LINE, line_w=0.75)
    slide.shapes.add_picture(path, Inches(px), Inches(py), Inches(pw), Inches(ph))
    return px, py, pw, ph


def chevrons(slide, x, y, w, h, steps, fill=GA, color=WHITE, size=11.5, gap=0.04,
             fills=None):
    """Dải mũi tên ngang."""
    n = len(steps)
    sw = (w - gap * (n - 1)) / n
    for i, text in enumerate(steps):
        sx = x + i * (sw + gap)
        shp = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        sp = rect(slide, sx, y, sw, h, fill=(fills[i] if fills else fill),
                  shape=shp)
        tf = sp.text_frame
        tf.margin_left = tf.margin_right = Inches(0.06)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        para(tf, text, size=size, bold=True, color=color, align=PP_ALIGN.CENTER,
             first=True, space_after=0, line=1.0)
    return sw


def arrow(slide, x, y, w, h=0.16, color=MUTED, down=False):
    shape = MSO_SHAPE.DOWN_ARROW if down else MSO_SHAPE.RIGHT_ARROW
    sp = rect(slide, x, y, w, h, fill=color, shape=shape)
    return sp


def numbered_steps(slide, x, y, w, items, cols=2, box_h=0.80, gap_x=0.22, gap_y=0.14,
                   accent=GA, size=12.0, num_size=13.0):
    """items: [(nhãn, mô tả)] — lưới ô có số thứ tự."""
    n = len(items)
    rows_n = (n + cols - 1) // cols
    bw = (w - gap_x * (cols - 1)) / cols
    for i, (label, desc) in enumerate(items):
        r, c = divmod(i, cols)
        bx = x + c * (bw + gap_x)
        by = y + r * (box_h + gap_y)
        rect(slide, bx, by, bw, box_h, fill=WHITE, line=LINE, line_w=0.75,
             radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        badge = rect(slide, bx + 0.12, by + 0.14, 0.34, 0.34, fill=accent,
                     shape=MSO_SHAPE.OVAL)
        btf = badge.text_frame
        btf.margin_left = btf.margin_right = 0
        btf.margin_top = btf.margin_bottom = 0
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        para(btf, f"{i + 1:02d}", size=9.5, bold=True, color=WHITE,
             align=PP_ALIGN.CENTER, first=True, space_after=0, line=1.0)
        tf = textbox(slide, bx + 0.55, by + 0.11, bw - 0.70, box_h - 0.18)
        para(tf, label, size=size, bold=True, color=INK, first=True, space_after=2,
             line=1.0)
        para(tf, desc, size=size - 1.4, color=MUTED, line=1.03, space_after=0)
    return y + rows_n * (box_h + gap_y) - gap_y


def callout(slide, x, y, w, text, accent=GA, size=12.0, h=0.50, icon="→",
            fill=None, bold_prefix=None):
    bg = fill if fill is not None else RGBColor(0xEA, 0xF1, 0xFE)
    rect(slide, x, y, w, h, fill=bg, radius=0.10,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(slide, x, y, 0.07, h, fill=accent)
    tf = textbox(slide, x + 0.24, y, w - 0.44, h, anchor=MSO_ANCHOR.MIDDLE)
    p = para(tf, "", size=size, first=True, space_after=0, line=1.03)
    if icon:
        g = p.add_run()
        g.text = icon + "  "
        g.font.size = Pt(size)
        g.font.bold = True
        g.font.name = BODY
        g.font.color.rgb = accent
    if bold_prefix:
        b = p.add_run()
        b.text = bold_prefix
        b.font.size = Pt(size)
        b.font.bold = True
        b.font.name = BODY
        b.font.color.rgb = accent
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.name = BODY
    r.font.color.rgb = INK
    return tf


def legend(slide, x, y, entries, size=10.5, gap=0.16, swatch=0.14):
    """entries: [(nhãn, màu)] — chú giải một hàng."""
    cx = x
    for label, color in entries:
        rect(slide, cx, y + 0.045, swatch, swatch, fill=color, radius=0.3,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        wid = 0.085 * len(label) + 0.1
        tf = textbox(slide, cx + swatch + 0.07, y, wid, 0.25)
        para(tf, label, size=size, color=MUTED, first=True, space_after=0, line=1.0)
        cx += swatch + 0.07 + wid + gap
    return cx


# --------------------------------------------------------------------------- deck

@dataclass
class Deck:
    path: str

    def __post_init__(self):
        self.prs = Presentation()
        self.prs.slide_width = Inches(W)
        self.prs.slide_height = Inches(H)
        self.n = 0

    # -- khung slide --------------------------------------------------------

    def _blank(self, dark=False):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        rect(slide, 0, 0, W, H, fill=NAVY if dark else PAPER)
        return slide

    def _footer(self, slide, dark=False, number=True):
        col = RGBColor(0x8C, 0x9C, 0xB4) if dark else MUTED
        tf = textbox(slide, M, FOOTER_Y + 0.02, CW - 0.8, 0.26)
        para(tf, FOOTER_TEXT, size=9, color=col, first=True, space_after=0, line=1.0)
        if number:
            tf2 = textbox(slide, W - M - 0.7, FOOTER_Y + 0.02, 0.7, 0.26)
            para(tf2, str(self.n), size=9.5, bold=True, color=col,
                 align=PP_ALIGN.RIGHT, first=True, space_after=0, line=1.0)

    def page(self, kicker, title, dark=False, sub=None):
        """Slide nội dung chuẩn. Vùng nội dung bắt đầu tại BODY_Y."""
        self.n += 1
        slide = self._blank(dark)
        kcol = RGBColor(0x7D, 0xA9, 0xF5) if dark else GA
        tcol = WHITE if dark else INK
        tf = textbox(slide, M, KICKER_Y, CW, 0.26)
        para(tf, kicker.upper(), size=10.5, bold=True, color=kcol, first=True,
             space_after=0, line=1.0)
        tf2 = textbox(slide, M, TITLE_Y, CW, 0.72)
        para(tf2, title, size=25, bold=True, color=tcol, font=HEAD, first=True,
             space_after=0, line=1.0)
        rect(slide, M, RULE_Y, 1.25, 0.05, fill=kcol)
        if sub:
            tf3 = textbox(slide, M + 1.45, RULE_Y - 0.10, CW - 1.45, 0.3)
            para(tf3, sub, size=11.5, italic=True,
                 color=RGBColor(0x9F, 0xB2, 0xCC) if dark else MUTED,
                 first=True, space_after=0, line=1.0)
        self._footer(slide, dark)
        return slide

    def title_slide(self, title, subtitle, bullets_text, meta):
        self.n += 1
        slide = self._blank(dark=True)
        # dải màu trang trí
        for i, c in enumerate([GA, TEAL, OK, GREEDY, SA]):
            rect(slide, 0, 0.0 + i * 0.09, W, 0.09, fill=c)
        rect(slide, W - 4.9, 0.45, 4.3, 6.4, fill=RGBColor(0x16, 0x2A, 0x4C),
             radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        tf = textbox(slide, M, 1.55, 7.3, 0.4)
        para(tf, "BÁO CÁO KỸ THUẬT", size=11.5, bold=True, color=RGBColor(0x7D, 0xA9, 0xF5),
             first=True, space_after=0, line=1.0)
        t = textbox(slide, M, 2.00, 7.4, 2.3)
        para(t, title, size=37, bold=True, color=WHITE, font=HEAD, first=True,
             space_after=8, line=0.98)
        s = textbox(slide, M, 4.05, 7.3, 0.8)
        para(s, subtitle, size=15, color=RGBColor(0xB8, 0xCA, 0xE4), first=True,
             space_after=0, line=1.12)
        rect(slide, M, 5.05, 1.25, 0.05, fill=GA)
        m = textbox(slide, M, 5.35, 7.3, 1.0)
        para(m, meta, size=11.5, color=RGBColor(0x8C, 0x9C, 0xB4), first=True,
             space_after=0, line=1.25)
        # bảng điểm nhấn bên phải
        y = 0.95
        tfh = textbox(slide, W - 4.55, y, 3.6, 0.3)
        para(tfh, "NỘI DUNG CHÍNH", size=10.5, bold=True,
             color=RGBColor(0x7D, 0xA9, 0xF5), first=True, space_after=0, line=1.0)
        y += 0.45
        for label, value, col in bullets_text:
            tfx = textbox(slide, W - 4.55, y, 3.7, 0.9)
            para(tfx, value, size=20, bold=True, color=col, font=HEAD, first=True,
                 space_after=1, line=0.95)
            para(tfx, label, size=10.5, color=RGBColor(0x9F, 0xB2, 0xCC),
                 space_after=0, line=1.05)
            y += 1.06
        self._footer(slide, dark=True, number=False)
        return slide

    def section(self, number, title, lead, items=None, accent=GA):
        self.n += 1
        slide = self._blank(dark=True)
        rect(slide, 0, 0, 0.26, H, fill=accent)
        tf = textbox(slide, 1.35, 2.05, 2.2, 1.6)
        para(tf, f"{number:02d}", size=78, bold=True, color=accent, font=HEAD,
             first=True, space_after=0, line=0.9)
        t = textbox(slide, 3.45, 2.20, 8.6, 1.0)
        para(t, title, size=32, bold=True, color=WHITE, font=HEAD, first=True,
             space_after=10, line=1.0)
        para(t, lead, size=14, color=RGBColor(0xA8, 0xBC, 0xD8), line=1.15,
             space_after=0)
        if items:
            y = 4.20
            for it in items:
                p = textbox(slide, 3.45, y, 8.6, 0.3)
                pp = para(p, "", size=12, first=True, space_after=0, line=1.0)
                g = pp.add_run()
                g.text = "▸  "
                g.font.size = Pt(12)
                g.font.bold = True
                g.font.name = BODY
                g.font.color.rgb = accent
                r = pp.add_run()
                r.text = it
                r.font.size = Pt(12)
                r.font.name = BODY
                r.font.color.rgb = RGBColor(0xC8, 0xD6, 0xE8)
                y += 0.33
        self._footer(slide, dark=True)
        return slide

    # -- ghi chú ------------------------------------------------------------

    @staticmethod
    def notes(slide, goal, how, bridge):
        text = "MỤC TIÊU SLIDE\n" + goal.strip() + "\n\nCÁCH TRÌNH BÀY\n"
        text += "\n".join("- " + line.strip() for line in how)
        text += "\n\nCHUYỂN Ý\n" + bridge.strip()
        slide.notes_slide.notes_text_frame.text = text
        return slide

    def save(self):
        self.prs.save(self.path)
        return self.path
