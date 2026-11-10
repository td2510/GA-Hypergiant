"""Build the Vietnamese-from-Section-V variant of the GA report."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
import zipfile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.shared import Pt

HERE = Path(__file__).resolve().parent
PRESENT = HERE.parent
REPO = PRESENT.parent
SOURCE = PRESENT / "paper_GA.docx"
OUT = PRESENT / "paper_GA_VI.docx"
sys.path.insert(0, str(HERE))
from build_report import audit_results, selected, mean, sha


def table_vi(rows):
    lines = [r"\begin{table*}[t]", r"\centering", r"\small",
             r"\caption{Giá trị trung bình của pilot đã hoàn thành trên ba seed thuật toán. Runtime là thời gian tối ưu tính bằng giây.}",
             r"\label{tab:ga-pilot}", r"\begin{tabular}{llrrrrrr}", r"\toprule",
             r"Baseline & Traffic & Demand & $N_0$ & LP của GA & LP của SA & Thời gian GA & Thời gian SA \\",
             r"\midrule"]
    for baseline in ("random-k-shortest", "shortest-path"):
        for traffic in ("uniform", "hotspot"):
            for demand in (20, 60, 100):
                ga = selected(rows, baseline, traffic, demand, "GA")
                sa = selected(rows, baseline, traffic, demand, "SA")
                lines.append(
                    f"{baseline} & {traffic} & {demand} & {mean(ga, 'initial_lightpaths'):.0f} & "
                    f"{mean(ga, 'lightpaths'):.2f} & {mean(sa, 'lightpaths'):.2f} & "
                    f"{mean(ga, 'optimization_runtime_s'):.2f} & "
                    f"{mean(sa, 'optimization_runtime_s'):.2f} " + r"\\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}", r"\end{table*}"])


def figures_vi(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    directory = HERE / "figures"
    directory.mkdir(exist_ok=True)
    specifications = (
        ("lightpaths", "ga_comparison_lightpaths_vi", "Số lightpath", False),
        ("optimization_runtime_s", "ga_comparison_runtime_vi", "Thời gian tối ưu (giây)", True),
        ("full_evaluations", "ga_comparison_full_evaluations_vi", "Số full evaluation", True),
        ("gap_to_lower_bound", "ga_comparison_gap_to_bound_vi", "Gap tới cận dưới", False),
    )
    for field, stem, ylabel, log_y in specifications:
        fig, axes = plt.subplots(2, 2, figsize=(11, 7))
        for i, baseline in enumerate(("random-k-shortest", "shortest-path")):
            for j, traffic in enumerate(("uniform", "hotspot")):
                ax = axes[i, j]
                for algorithm, color, marker in (("GA", "#2563eb", "o"), ("SA", "#dc2626", "s")):
                    groups = [
                        [float(row[field]) for row in selected(rows, baseline, traffic, demand, algorithm)]
                        for demand in (20, 60, 100)
                    ]
                    ax.plot((20, 60, 100), [statistics.mean(group) for group in groups],
                            label=algorithm, color=color, marker=marker, linewidth=2)
                    ax.fill_between((20, 60, 100), [min(group) for group in groups],
                                    [max(group) for group in groups], color=color, alpha=0.12)
                ax.set_title(f"{baseline} / {traffic}", fontsize=11)
                ax.set_xlabel("Số demand")
                ax.set_ylabel(ylabel)
                ax.set_xticks((20, 60, 100))
                ax.grid(alpha=0.25)
                if log_y:
                    ax.set_yscale("log")
        fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2,
                   bbox_to_anchor=(0.5, 0.97), frameon=False)
        fig.suptitle("Pilot đã hoàn thành: trung bình và min--max trên ba seed thuật toán",
                     fontsize=13, y=1.0)
        note = "Instance thực tế: C = 80 Gbps, W = 70, rho = 35; ngân sách dừng hiệu dụng khác nhau."
        if field == "optimization_runtime_s":
            note += " Chạy đồng thời hai process case."
        fig.text(0.5, 0.008, note, ha="center", fontsize=8)
        fig.tight_layout(rect=(0, 0.035, 1, 0.92))
        fig.savefig(directory / f"{stem}.png", dpi=220, bbox_inches="tight")
        fig.savefig(directory / f"{stem}.pdf", bbox_inches="tight")
        plt.close(fig)


def validate_latex(text):
    clean = re.sub(r"(?<!\\)%[^\n]*", "", text)
    clean = re.sub(r"\\begin\{verbatim\}.*?\\end\{verbatim\}", "", clean, flags=re.S)
    stack = []
    for match in re.finditer(r"\\(begin|end)\{([^}]+)\}", clean):
        direction, environment = match.groups()
        if direction == "begin":
            stack.append(environment)
        else:
            assert stack and stack.pop() == environment, environment
    assert not stack
    depth = 0
    for match in re.finditer(r"(?<!\\)[{}]", clean):
        depth += 1 if match.group() == "{" else -1
        assert depth >= 0
    assert depth == 0
    labels = re.findall(r"\\label\{([^}]+)\}", clean)
    references = re.findall(r"\\(?:eqref|ref)\{([^}]+)\}", clean)
    assert len(labels) == len(set(labels))
    assert not (set(references) - set(labels))
    sections = re.findall(r"\\section\{([^}]+)\}", clean)
    assert sections == ["Introduction", "Related Works", "System Settings and Problem Statement",
                        "Mathematical Formulation", "Thuật toán di truyền cho tái tối ưu đa tầng",
                        "Đánh giá thực nghiệm", "Kết luận"]
    return {"sections": sections, "labels": len(labels), "references": len(references),
            "balanced_environments_and_braces": True}


def insert_after(paragraph, text):
    new = OxmlElement("w:p")
    run = OxmlElement("w:r")
    content = OxmlElement("w:t")
    content.text = text
    run.append(content)
    new.append(run)
    paragraph._p.addnext(new)
    return new


def main():
    before = sha(SOURCE)
    source = Document(SOURCE)
    source_lines = [paragraph.text for paragraph in source.paragraphs]
    boundary = source_lines.index(r"\section{Genetic Algorithm for Multilayer Reoptimization}")
    rows, hashes, audit = audit_results()
    section_v = (HERE / "section_v_ga_vi.tex").read_text(encoding="utf-8").rstrip()
    section_vi = (HERE / "section_vi_vii_ga_vi.tex").read_text(encoding="utf-8")
    section_vi = section_vi.replace("% REPORT_PILOT_TABLE", table_vi(rows)).rstrip()
    ending = """\\section*{Lời cảm ơn}

Nghiên cứu này được tài trợ bởi Đại học Bách khoa Hà Nội (HUST) theo đề tài số T2025-PC-018.

% Bibliography
\\bibliographystyle{IEEEtran}
\\bibliography{Biblio/ILP,Biblio/lp,Biblio/5G,Biblio/cross_layer_opti}

\\end{document}
"""
    prefix_lines = source_lines[:boundary]
    # Minimal pdfLaTeX support for Vietnamese. Section I--IV content remains unchanged.
    package_marker = r"\usepackage{verbatim}"
    package_index = prefix_lines.index(package_marker) + 1
    package_lines = [r"\usepackage[utf8]{inputenc}", r"\usepackage[T5]{fontenc}"]
    prefix_lines = prefix_lines[:package_index] + package_lines + prefix_lines[package_index:]
    text = "\n".join(prefix_lines) + "\n" + section_v + "\n\n" + section_vi + "\n\n" + ending
    structure = validate_latex(text)
    tex_path = HERE / "paper_GA_VI.tex"
    tex_path.write_text(text, encoding="utf-8", newline="\n")

    doc = Document(SOURCE)
    for paragraph in list(doc.paragraphs[boundary:]):
        paragraph._p.getparent().remove(paragraph._p)
    marker = next(paragraph for paragraph in doc.paragraphs if paragraph.text == package_marker)
    inserted = insert_after(marker, package_lines[1])
    # Insert in reverse XML order so inputenc precedes fontenc in the resulting document.
    input_node = OxmlElement("w:p")
    input_run = OxmlElement("w:r")
    input_text = OxmlElement("w:t")
    input_text.text = package_lines[0]
    input_run.append(input_text)
    input_node.append(input_run)
    marker._p.addnext(input_node)
    style_name = "GA LaTeX Source VI"
    style = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
    style.font.name = "Consolas"
    style.font.size = Pt(9)
    style.paragraph_format.space_before = Pt(0)
    style.paragraph_format.space_after = Pt(0)
    for line in (section_v + "\n\n" + section_vi + "\n\n" + ending.rstrip()).split("\n"):
        doc.add_paragraph(line, style=style_name)
    doc.core_properties.title = "Báo cáo GA: bản tiếng Việt từ Phần V"
    doc.core_properties.subject = "Mã LaTeX cho Overleaf; Phần I-IV giữ nội dung nguồn"
    doc.save(OUT)

    check = Document(OUT)
    check_lines = [paragraph.text for paragraph in check.paragraphs]
    expected_prefix = prefix_lines
    translated_boundary = check_lines.index(r"\section{Thuật toán di truyền cho tái tối ưu đa tầng}")
    assert check_lines[:translated_boundary] == expected_prefix
    assert "\n".join(check_lines) + "\n" == text
    assert sha(SOURCE) == before
    figures_vi(rows)

    checks = {
        "source_docx_unchanged": True,
        "source_prefix_paragraphs_before_section_v": boundary,
        "section_I_to_IV_text_preserved": True,
        "added_preamble_lines_for_vietnamese": package_lines,
        "docx_text_equals_tex": True,
        "structure": structure,
        "actual_pilot_parameters": {"capacity_gbps": 80, "spectrum_slots": 70, "rho": 35},
        "audit": audit,
        "latex_compilation": "Not executed: no local LaTeX engine was found.",
        "source_hashes": hashes,
    }
    checks_path = HERE / "report_checks_vi.json"
    checks_path.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")

    archive = PRESENT / "paper_GA_VI_overleaf.zip"
    package_paths = [tex_path, HERE / "section_v_ga_vi.tex", HERE / "section_vi_vii_ga_vi.tex",
                     HERE / "figures/ga_comparison_lightpaths_vi.png",
                     HERE / "figures/ga_comparison_lightpaths_vi.pdf",
                     HERE / "figures/ga_comparison_runtime_vi.png",
                     HERE / "figures/ga_comparison_runtime_vi.pdf",
                     HERE / "figures/ga_comparison_full_evaluations_vi.png",
                     HERE / "figures/ga_comparison_full_evaluations_vi.pdf",
                     HERE / "figures/ga_comparison_gap_to_bound_vi.png",
                     HERE / "figures/ga_comparison_gap_to_bound_vi.pdf",
                     checks_path, HERE / "README_VI.md"]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for path in package_paths:
            output.write(path, path.relative_to(HERE))
    print(json.dumps({"docx": str(OUT), "tex": str(tex_path), "overleaf_zip": str(archive),
                      "translated_from_paragraph": boundary, "sections": structure["sections"],
                      "revalidated_solutions": audit["saved_solutions_revalidated"]},
                     ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
