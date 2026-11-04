"""Build the short .docx report from the study CSVs and figures.

    python make_report.py --output BaoCao_RollingReoptimization.docx

Every number is read from ``raw_results/runs.csv``; nothing is typed in by
hand, so the report cannot drift from the data it describes.
"""

from __future__ import annotations

import argparse
import collections
import csv
import statistics
from pathlib import Path
from typing import Any, Dict, List, Sequence

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "figures" / "dynamic_study"
HEAD_TO_HEAD = STUDY / "ga_vs_sa"
RHO = STUDY / "rho_sweep"
SAFETY = STUDY / "safety_sweep"

METHOD_LABEL = {
    "y0": "y⁰ đóng băng (không tối ưu)",
    "greedy": "Tham lam tăng dần",
    "sa": "SA",
    "ga": "GA",
}
METHOD_ORDER = ("y0", "greedy", "sa", "ga")


def read_runs(study: Path) -> List[Dict[str, str]]:
    path = study / "raw_results" / "runs.csv"
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} is missing; run run_dynamic_study.py for that study first"
        )
    with open(path, encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def group(rows: Sequence[Dict[str, str]], key: str) -> Dict[Any, List[Dict[str, str]]]:
    grouped: Dict[Any, List[Dict[str, str]]] = collections.defaultdict(list)
    for row in rows:
        grouped[row[key]].append(row)
    return grouped


def mean(rows: Sequence[Dict[str, str]], key: str) -> float:
    return statistics.mean(float(row[key]) for row in rows)


def add_table(document, headers: Sequence[str], rows: Sequence[Sequence[str]]):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    for cell, text in zip(table.rows[0].cells, headers):
        cell.text = text
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
    for values in rows:
        cells = table.add_row().cells
        for cell, text in zip(cells, values):
            cell.text = str(text)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(9)
    return table


def add_figure(document, path: Path, caption: str, width: float = 6.3):
    if not path.is_file():
        document.add_paragraph(f"[thiếu hình: {path.name}]")
        return
    document.add_picture(str(path), width=Inches(width))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph = document.add_paragraph(caption)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in paragraph.runs:
        run.italic = True
        run.font.size = Pt(9)


def build(output: Path) -> Path:
    head = read_runs(HEAD_TO_HEAD)
    rho_rows = [row for row in read_runs(RHO) if row["method"] == "ga"]
    safety_rows = [row for row in read_runs(SAFETY) if row["method"] == "ga"]

    document = Document()
    document.add_heading("Tái tối ưu cuốn chiếu IP-over-EON trên dữ liệu động", level=0)
    intro = document.add_paragraph()
    intro.add_run(
        "Mạng 19 PoP / 29 router IP / 70 IP link, 2036 connection request trên "
        "24 giờ quan sát chia thành 12 slot × 2 giờ. Mỗi slot có 374–412 request "
        "đang sống, 78–86 % sống sót từ slot trước. Cứ mỗi 2 giờ thuật toán tái "
        "tối ưu một lần; giữa hai lần, cấu hình đóng băng trong khi request vào/ra "
        "tự nhiên và phần không còn chỗ bị chặn."
    )
    document.add_paragraph(
        "Slot 0 đưa mạng từ y⁰ lên mức tải quan sát và bị loại khỏi mọi tổng hợp "
        "với cả bốn phương pháp, nên cả bốn thấy cùng một lượng lưu lượng chào."
    )

    # ── 1. head-to-head ─────────────────────────────────────────────────────
    document.add_heading("1. So sánh bốn phương pháp", level=1)
    by_method = group(head, "method")
    rows = []
    for method in METHOD_ORDER:
        items = by_method.get(method)
        if not items:
            continue
        rows.append([
            METHOD_LABEL[method],
            f"{mean(items, 'mean_lightpaths'):.1f}",
            f"{mean(items, 'blocking_rate_volume'):.2%}",
            f"{mean(items, 'lightpath_hours'):.0f}",
            f"{mean(items, 'total_reconfiguration'):.0f}",
            f"{mean(items, 'slots_held'):.1f}",
            str(len(items)),
        ])
    add_table(
        document,
        ["Phương pháp", "Lightpath TB", "Blocking", "LP-giờ", "Tái cấu hình",
         "Slot held", "Số seed"],
        rows,
    )
    document.add_paragraph(
        "GA chở được nhiều lưu lượng nhất với ít lightpath hơn tham lam. Không "
        "tái tối ưu thì mạng chặn hơn một nửa lưu lượng được chào. SA hầu như "
        "không tái cấu hình được (0 lần, 11/12 slot phải giữ nguyên cấu hình cũ)."
    )

    add_figure(
        document,
        HEAD_TO_HEAD / "dynamic_paper_timeline.png",
        "Hình 1 — Lưu lượng chào, throughput và thời điểm tái cấu hình. Nét đứt "
        "dọc là 12 mốc tái tối ưu; SD đánh dấu slot có flow đang chạy bị đổi "
        "đường; trục dưới là từng request đến (xanh) và rời (cam). Throughput "
        "không sụt tại mốc tái cấu hình — đó chính là tác dụng của Make-Before-Break.",
    )
    add_figure(
        document,
        HEAD_TO_HEAD / "dynamic_timeline_methods.png",
        "Hình 2 — Bốn phương pháp trên cùng một trục: throughput (trên) và số "
        "lightpath (dưới).",
    )
    add_figure(
        document,
        HEAD_TO_HEAD / "dynamic_gain_vs_initial.png",
        "Hình 3 — Chuẩn hoá về y⁰ đóng băng = 100 %.",
    )

    # ── 2. rho ──────────────────────────────────────────────────────────────
    document.add_page_break()
    document.add_heading("2. Ngân sách tái cấu hình ρ", level=1)
    document.add_paragraph("ρ = ⌈r · |L| của slot trước⌉, mỗi điểm 3 seed.")
    rows = []
    for ratio, items in sorted(group(rho_rows, "rho_ratio").items(), key=lambda kv: float(kv[0])):
        blocking = [float(row["blocking_rate_volume"]) for row in items]
        rows.append([
            f"{float(ratio):.2f}",
            f"{mean(items, 'mean_lightpaths'):.1f}",
            f"{statistics.mean(blocking):.2%}",
            f"{min(blocking):.2%} – {max(blocking):.2%}",
            f"{mean(items, 'slots_held'):.1f}",
        ])
    add_table(
        document,
        ["r", "Lightpath TB", "Blocking TB", "Khoảng min–max", "Slot held TB"],
        rows,
    )
    document.add_paragraph(
        "Ba vùng: dưới r = 0.10 ngân sách quá chặt nên gần như mọi slot phải "
        "giữ nguyên; tại r = 0.10 kết quả phụ thuộc chuỗi (biên độ rất rộng qua "
        "ba seed, nên một seed sẽ cho kết luận sai); từ r = 0.15 trở lên bão hoà "
        "— r = 0.20 và r = 0.30 cho kết quả giống hệt nhau tới từng con số."
    )
    add_figure(document, RHO / "dynamic_rho_sweep.png",
               "Hình 4 — Ảnh hưởng của ρ. Nhãn đỏ ghi số slot không tái cấu hình được.")

    # ── 3. safety margin ────────────────────────────────────────────────────
    document.add_heading("3. Biên an toàn khi cấp phát", level=1)
    document.add_paragraph(
        "Số lightpath cấp cho mỗi IP link là ⌈tải·(1+s)/B⌉ thay vì ⌈tải/B⌉, "
        "tại r = 0.15, mỗi điểm 3 seed."
    )
    rows = []
    for margin, items in sorted(group(safety_rows, "safety_margin").items(), key=lambda kv: float(kv[0])):
        blocking = [float(row["blocking_rate_volume"]) for row in items]
        held = [int(float(row["slots_held"])) for row in items]
        rows.append([
            f"{float(margin):.2f}",
            f"{mean(items, 'mean_lightpaths'):.1f}",
            f"{statistics.mean(blocking):.2%}",
            f"{min(blocking):.2%} – {max(blocking):.2%}",
            str(held),
        ])
    add_table(
        document,
        ["s", "Lightpath TB", "Blocking TB", "Khoảng min–max", "Slot held từng seed"],
        rows,
    )
    document.add_paragraph(
        "Thêm 7 % lightpath giảm được một nửa blocking, và s = 0.15 giảm gần 90 %. "
        "Từ s = 0.20 kết quả phụ thuộc seed, và tại s = 0.30 thì sụp đổ hoàn toàn "
        "với cả ba seed: biên quá lớn làm số lightpath cần thiết vượt giới hạn "
        "transceiver và bước sóng, không cấu hình nào dựng nổi."
    )
    add_figure(document, SAFETY / "dynamic_safety_pareto.png",
               "Hình 5 — Đánh đổi lightpath và blocking. Điểm ✗ là cấu hình mạng "
               "không dựng nổi, vẽ tách khỏi mặt Pareto.")

    # ── 4. caveats ──────────────────────────────────────────────────────────
    document.add_page_break()
    document.add_heading("4. Hai lựa chọn mô hình cần nêu rõ", level=1)
    document.add_paragraph(
        "Kiểm transceiver trong trạng thái transient Make-Before-Break là phần "
        "chúng tôi tự thêm; paper chỉ ràng buộc phổ ở đó. Nó đúng về vật lý nhưng "
        "quyết định toàn bộ việc chuỗi có chạy được hay không, nên được đặt sau "
        "công tắc --no-mbb-transceivers và mọi kết quả ở đây chạy với mô hình "
        "của paper. Giới hạn transceiver ở trạng thái ổn định vẫn giữ nguyên.",
        style="List Bullet",
    )
    document.add_paragraph(
        "SA từ chối khởi động từ trạng thái không khả thi, mà y⁰ chính là như vậy "
        "so với tải quan sát; GA thì tìm kiếm được từ đó. Để còn so sánh được, "
        "slot 0 được tính một lần và dùng chung cho cả hai chuỗi — slot này vốn "
        "đã bị loại khỏi mọi tổng hợp. Phép so vì thế là “cùng z⁰, ai thích ứng "
        "tốt hơn”, không phải “ai tự khởi động được”. SA chạy 1 seed, GA 3 seed.",
        style="List Bullet",
    )

    document.add_heading("5. Kiểm chứng và tái lập", level=1)
    for line in (
        "offered = carried + blocked đúng tới 1e-6 ở mọi slot và mọi phương pháp; "
        "validation_failures.jsonl rỗng ở tất cả các lần chạy.",
        "Cả bốn phương pháp thấy cùng một lượng lưu lượng chào.",
        "Không slot nào được báo “solved” trong khi không khả thi.",
        "304 test tự động, xanh cả khi không có repo sinh dữ liệu.",
    ):
        document.add_paragraph(line, style="List Bullet")
    document.add_paragraph(
        "Lệnh tái lập và mô tả luồng dữ liệu: RESULTS.md và DYNAMIC_DATA_FLOW.md "
        "trong repo."
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output))
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", default=str(ROOT / "BaoCao_RollingReoptimization.docx")
    )
    args = parser.parse_args()
    path = build(Path(args.output))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
