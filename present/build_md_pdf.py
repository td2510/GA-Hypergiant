"""Render GA_DEMAND_DONG_CHI_TIET.md to a phone-friendly PDF.

Strategy:
  markdown -> HTML (tables, fenced code, pygments, GitHub-compatible anchors)
  -> narrow @page CSS -> Edge headless --print-to-pdf.

Each code block gets its own font-size so its widest line fits the text
column exactly: 52 of the 56 blocks are under 100 columns and read large,
while the four wide ASCII diagrams shrink instead of being clipped or
wrapped (wrapping would destroy the box-drawing alignment).
"""

import io
import os
import re
import shutil
import subprocess
import time
import sys
import unicodedata

import markdown
from markdown.extensions.codehilite import CodeHiliteExtension
from markdown.extensions.toc import TocExtension
from pygments.formatters import HtmlFormatter

SRC = sys.argv[1]
OUT_PDF = sys.argv[2]
WORK = os.path.dirname(os.path.abspath(__file__))

# ── page geometry (mm) ──────────────────────────────────────────────────────
PAGE_W, PAGE_H = 140.0, 210.0
MARGIN_X, MARGIN_TOP, MARGIN_BOT = 8.0, 10.0, 10.0
PX_PER_MM = 96.0 / 25.4
TEXT_PX = (PAGE_W - 2 * MARGIN_X) * PX_PER_MM
PRE_PAD = 16.0                      # 6px padding + 1px border, both sides, + slack
CODE_PX = TEXT_PX - PRE_PAD
CONSOLAS_ADVANCE = 1126.0 / 2048.0  # em per character
CODE_MAX, CODE_MIN = 9.4, 4.2
WRAP_FLOOR = 6.6                    # below this a tagged block wraps instead

# DejaVu Sans Mono covers the six glyphs Consolas lacks; size-adjust pulls its
# advance width (0.6021em) onto Consolas' (0.5498em) so alignment survives.
SIZE_ADJUST = CONSOLAS_ADVANCE / (1233.0 / 2048.0)
FALLBACK_RANGE = "U+2099, U+21D2, U+2208, U+222A, U+2713, U+2717"


def github_slug(value, separator="-"):
    """Reproduce GitHub's anchor slugs so the hand-written TOC links resolve."""
    value = unicodedata.normalize("NFC", value).lower()
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    # One dash per whitespace character, not per run: a heading such as
    # "4. Vong ngoai - `x.y`" loses its punctuation and keeps the two spaces
    # that flanked it, so GitHub's anchor has a double dash there.
    return re.sub(r"\s", separator, value.strip())


def code_block_widths(text):
    """(max columns, line count, language) for every fenced block, in order."""
    blocks, inside, cur, lines, lang = [], False, 0, 0, ""
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            if inside:
                blocks.append((cur, lines, lang))
            else:
                lang = line.strip()[3:].strip()
            inside, cur, lines = not inside, 0, 0
            continue
        if inside:
            cur = max(cur, len(line))
            lines += 1
    return blocks


def main():
    text = io.open(SRC, encoding="utf-8").read()
    widths = code_block_widths(text)

    md = markdown.Markdown(
        extensions=[
            "tables",
            "fenced_code",
            "sane_lists",
            "attr_list",
            "md_in_html",
            CodeHiliteExtension(guess_lang=False, linenums=False),
            TocExtension(slugify=github_slug, toc_depth="2-4"),
        ]
    )
    body = md.convert(text)
    headings = flatten_toc(getattr(md, "toc_tokens", []))

    # Give every <pre> the font-size that makes its widest line fit.
    pres = list(re.finditer(r"<pre>", body))
    if len(pres) != len(widths):
        print(
            f"WARNING: {len(pres)} <pre> vs {len(widths)} fenced blocks — "
            "falling back to a uniform size",
            file=sys.stderr,
        )
    out, last = [], 0
    for i, m in enumerate(pres):
        cols, nlines, lang = widths[i] if i < len(widths) else (90, 10, "")
        size = CODE_PX / (CONSOLAS_ADVANCE * max(cols, 1))
        classes = ["tight"] if nlines <= 24 else []
        if size < WRAP_FLOOR and lang:
            # A tagged block is real source, so a soft wrap is readable; only
            # the untagged ASCII diagrams depend on column alignment and must
            # shrink instead.  In this document that is the three long shell
            # commands, which would otherwise render at ~4 px.
            size = CODE_MAX
            classes.append("wrap")
        size = max(CODE_MIN, min(CODE_MAX, size))
        klass = f' class="{" ".join(classes)}"' if classes else ""
        out.append(body[last:m.start()])
        out.append(f'<pre style="font-size:{size:.2f}px"{klass}>')
        last = m.end()
    out.append(body[last:])
    body = "".join(out)

    pyg = HtmlFormatter(style="friendly").get_style_defs(".codehilite")

    html = TEMPLATE.format(
        page_w=PAGE_W,
        page_h=PAGE_H,
        mx=MARGIN_X,
        mt=MARGIN_TOP,
        mb=MARGIN_BOT,
        size_adjust=SIZE_ADJUST * 100.0,
        frange=FALLBACK_RANGE,
        pygments=pyg,
        body=body,
    )
    html_path = os.path.join(WORK, "doc.html")
    io.open(html_path, "w", encoding="utf-8").write(html)
    print(f"html -> {html_path}  ({len(html)} bytes, {len(pres)} code blocks)")

    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not os.path.exists(edge):
        raise SystemExit("msedge.exe not found")
    profile = os.path.join(WORK, "edge-profile")
    shutil.rmtree(profile, ignore_errors=True)
    cmd = [
        edge,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-pdf-header-footer",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=20000",
        f"--user-data-dir={profile}",
        f"--print-to-pdf={OUT_PDF}",
        "file:///" + html_path.replace("\\", "/"),
    ]
    stamp = os.path.getmtime(OUT_PDF) if os.path.exists(OUT_PDF) else 0.0
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    # msedge.exe returns before the child that actually renders has finished
    # writing, so without this wait the post-processing below — and any check
    # of the result — silently runs against the PREVIOUS build.
    if not _wait_for_pdf(OUT_PDF, stamp):
        print(res.stdout, res.stderr)
        raise SystemExit("Edge produced no PDF")
    add_navigation(OUT_PDF, headings)
    print(f"pdf  -> {OUT_PDF}  ({os.path.getsize(OUT_PDF):,} bytes)")


def _wait_for_pdf(path, older_than, timeout=180.0):
    """Block until `path` is newer than `older_than` and has stopped growing."""
    deadline = time.time() + timeout
    stable_size, stable_since = -1, None
    while time.time() < deadline:
        if os.path.exists(path) and os.path.getmtime(path) > older_than:
            size = os.path.getsize(path)
            if size > 0 and size == stable_size:
                if stable_since and time.time() - stable_since > 1.0:
                    return True
            else:
                stable_size, stable_since = size, time.time()
        time.sleep(0.25)
    return False


def flatten_toc(tokens, out=None):
    out = [] if out is None else out
    for t in tokens:
        out.append((t["level"], t["name"], t["id"]))
        flatten_toc(t.get("children", []), out)
    return out


def add_navigation(pdf_path, headings):
    """Give the PDF a bookmark outline and turn Chrome's unresolved named
    anchors into real internal jumps.

    Chrome emits same-document anchors as named destinations it never
    defines, so in a phone viewer they do nothing.  Locating each heading by
    its own text is the only handle available after rasterising to PDF.
    """
    import fitz

    doc = fitz.open(pdf_path)
    page_of, cursor = {}, 0
    for level, name, slug in headings:
        for pno in range(cursor, doc.page_count):
            if doc[pno].search_for(name, quads=False):
                page_of[slug] = pno
                cursor = pno
                break

    # set_toc wants a tree that starts at 1 and never skips a level.
    toc, depth = [], 0
    base = min((h[0] for h in headings), default=1)
    for level, name, slug in headings:
        if slug not in page_of or level - base + 1 > 2:
            continue
        lvl = min(level - base + 1, depth + 1)
        toc.append([lvl, name, page_of[slug] + 1])
        depth = lvl
    if toc:
        doc.set_toc(toc)

    # Chrome silently drops the anchor for a TOC entry containing an inline
    # code span, so four of the ten entries arrive as plain text.  Re-create
    # them: an occurrence of a section title on a page *before* that section
    # starts is a table-of-contents entry, never the heading itself.
    added = 0
    for level, name, slug in headings:
        if slug not in page_of or level != base or len(name) < 12:
            continue
        for pno in range(0, page_of[slug]):
            page = doc[pno]
            covered = [fitz.Rect(l["from"]) for l in page.get_links()]
            for rect in page.search_for(name, quads=False):
                if any(r.intersects(rect) for r in covered):
                    continue
                page.insert_link(
                    {
                        "kind": fitz.LINK_GOTO,
                        "from": rect,
                        "page": page_of[slug],
                        "to": fitz.Point(0, 0),
                    }
                )
                added += 1

    fixed = 0
    for page in doc:
        for link in page.get_links():
            target = (link.get("name") or "").lstrip("#")
            if link["kind"] == fitz.LINK_NAMED and target in page_of:
                page.delete_link(link)
                page.insert_link(
                    {
                        "kind": fitz.LINK_GOTO,
                        "from": link["from"],
                        "page": page_of[target],
                        "to": fitz.Point(0, 0),
                    }
                )
                fixed += 1
    doc.save(pdf_path + ".tmp", garbage=3, deflate=True)
    doc.close()
    os.replace(pdf_path + ".tmp", pdf_path)
    print(f"nav  -> {len(toc)} bookmarks, {fixed} resolved, {added} re-created")


TEMPLATE = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<title>GA cho bai toan demand dong</title>
<style>
@font-face {{
  font-family: "MonoFallback";
  src: url("DejaVuSansMono.ttf") format("truetype");
  size-adjust: {size_adjust:.2f}%;
  unicode-range: {frange};
}}
@page {{ size: {page_w}mm {page_h}mm; margin: {mt}mm {mx}mm {mb}mm; }}

html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{
  font-family: "Segoe UI", "Segoe UI Emoji", sans-serif;
  font-size: 10.4px; line-height: 1.58; color: #16181d;
  margin: 0; text-align: left; word-wrap: break-word; overflow-wrap: break-word;
}}

h1, h2, h3, h4 {{
  font-weight: 650; line-height: 1.25; break-after: avoid;
  margin: 1.15em 0 0.5em; color: #0b1220;
}}
h1 {{ font-size: 19px; margin-top: 0; padding-bottom: 6px;
     border-bottom: 2px solid #2563EB; }}
h2 {{ font-size: 15px; break-before: page; padding: 5px 0 4px;
     border-bottom: 1px solid #c9d4e6; color: #1d4ed8; }}
h2:first-of-type {{ break-before: avoid; }}
h3 {{ font-size: 12.4px; color: #1f3a66; }}
h4 {{ font-size: 11px; color: #334155; }}

p {{ margin: 0.52em 0; }}
ul, ol {{ margin: 0.5em 0; padding-left: 1.35em; }}
li {{ margin: 0.2em 0; }}
strong {{ font-weight: 650; color: #0b1220; }}
a {{ color: #1d4ed8; text-decoration: none; }}
hr {{ border: 0; border-top: 1px solid #dde3ec; margin: 1.1em 0; }}

/* ── code ───────────────────────────────────────────────────────────── */
code, kbd, pre {{
  font-family: "MonoFallback", Consolas, "Courier New", monospace;
  font-variant-ligatures: none;
}}
p code, li code, td code, th code, h1 code, h2 code, h3 code, h4 code {{
  font-size: 0.895em; background: #eef1f6; border: 1px solid #dde3ec;
  border-radius: 3px; padding: 0.5px 3px; color: #0f3d6e;
  white-space: nowrap;
}}
div.codehilite {{ margin: 0.62em 0; }}
pre {{
  margin: 0; padding: 6px 7px; background: #f7f9fc;
  border: 1px solid #dde3ec; border-left: 3px solid #2563EB;
  border-radius: 3px; line-height: 1.26;
  white-space: pre; overflow: visible; tab-size: 4;
}}
pre.tight {{ break-inside: avoid; }}
pre.wrap, pre.wrap code {{
  white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word;
}}
pre.wrap code {{ display: block; padding-left: 2.4em; text-indent: -2.4em; }}
pre code {{ background: none; border: 0; padding: 0; font-size: inherit;
            white-space: pre; }}

/* ── tables ─────────────────────────────────────────────────────────── */
table {{
  border-collapse: collapse; width: 100%; margin: 0.65em 0;
  font-size: 8.9px; line-height: 1.38; table-layout: auto;
}}
thead {{ display: table-header-group; }}
tr {{ break-inside: avoid; }}
th, td {{
  border: 1px solid #ccd6e4; padding: 3px 5px;
  text-align: left; vertical-align: top; word-break: break-word;
}}
th {{ background: #e8effa; font-weight: 650; color: #11306b; }}
tbody tr:nth-child(even) td {{ background: #f7f9fc; }}
td code, th code {{ font-size: 0.93em; white-space: normal; }}

blockquote {{
  margin: 0.6em 0; padding: 2px 10px; color: #3f4756;
  border-left: 3px solid #a8bcd8; background: #f7f9fc;
}}
</style>
<style>{pygments}</style>
<style>
/* The Python lexer cannot tokenise the maths glyphs used in the pseudo-code
   (<=, in, union), and the "friendly" style rings every error token in red.
   Those are deliberate notation, not errors. */
.codehilite .err {{ border: 0; background: none; }}
</style>
</head><body>
{body}
</body></html>
"""


if __name__ == "__main__":
    main()
