"""Build a DOCX containing copyable LaTeX, preserving the supplied prefix.

This script reads algorithms and results; it does not execute GA or SA.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import statistics
import sys
import zipfile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt

HERE = Path(__file__).resolve().parent
PRESENT = HERE.parent
REPO = PRESENT.parent
STUDY = REPO / "figures/ga_lightpath_study"
SOURCE = PRESENT / "paper_SA.docx"
OUT = PRESENT / "paper_GA.docx"
sys.path.insert(0, str(REPO))
from strict_eon import (DecodedSolution, LightpathAllocation, LightpathGene,
                        StrictChromosome, load_instance)
from strict_decoder import StrictValidator


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_latex_structure(text: str) -> dict:
    # Ignore commented text and verbatim payloads for this structural check.
    clean = re.sub(r"(?<!\\)%[^\n]*", "", text)
    clean = re.sub(r"\\begin\{verbatim\}.*?\\end\{verbatim\}", "", clean, flags=re.S)
    stack = []
    for match in re.finditer(r"\\(begin|end)\{([^}]+)\}", clean):
        direction, env = match.groups()
        if direction == "begin":
            stack.append(env)
        else:
            assert stack and stack.pop() == env, ("Unbalanced environment", env)
    assert not stack, stack
    brace_depth = 0
    for match in re.finditer(r"(?<!\\)[{}]", clean):
        brace_depth += 1 if match.group() == "{" else -1
        assert brace_depth >= 0, "Unexpected closing brace"
    assert brace_depth == 0, "Unclosed brace"
    labels = re.findall(r"\\label\{([^}]+)\}", clean)
    assert len(labels) == len(set(labels)), "Duplicate labels"
    refs = re.findall(r"\\(?:eqref|ref)\{([^}]+)\}", clean)
    assert not (set(refs) - set(labels)), ("Unresolved references", set(refs) - set(labels))
    assert clean.count(r"\begin{document}") == clean.count(r"\end{document}") == 1
    sections = re.findall(r"\\section\{([^}]+)\}", clean)
    assert len(sections) == 7, sections
    assert sections[4] == "Genetic Algorithm for Multilayer Reoptimization"
    return {"sections": sections, "labels": len(labels), "references": len(refs),
            "balanced_environments_and_braces": True}


def audit_results():
    csv_path = STUDY / "raw_results/pilot_runs.csv"
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8", newline="")))
    assert Counter(row["algorithm"] for row in rows) == {
        "GA": 36, "SA": 36, "GA_REFERENCE": 36, "GA_MOVE": 36}
    assert all(row["status"] == "ok" for row in rows)
    source_hashes = {str(csv_path.relative_to(REPO)): sha(csv_path)}
    instances = {}
    audited = []
    for row in rows:
        case = row["case_id"]
        ip = STUDY / f"instances/pilot/{case}.json"
        if case not in instances:
            instance = load_instance(ip)
            assert (instance.capacity, instance.slots, instance.rho) == (80, 70, 35)
            assert StrictValidator(instance).evaluate(
                DecodedSolution(instance.baseline, [
                    LightpathAllocation(g.ip_arc, g.optical_path, g.slot_hint)
                    for g in instance.baseline.lightpaths])).feasible
            instances[case] = instance
            source_hashes[str(ip.relative_to(REPO))] = sha(ip)
        instance = instances[case]
        assert instance.instance_hash == row["instance_hash"]
        assert instance.initial_state_hash == row["initial_state_hash"]
        sp = STUDY / (f"raw_results/best_solutions/pilot/{case}"
                      f"_seed{row['algorithm_seed']}_{row['algorithm']}.json")
        payload = json.loads(sp.read_text(encoding="utf-8"))
        assert payload["run"]["instance_hash"] == row["instance_hash"]
        assert payload["run"]["initial_state_hash"] == row["initial_state_hash"]
        assert int(payload["run"]["algorithm_seed"]) == int(row["algorithm_seed"])
        chrom = StrictChromosome(payload["routing_genes"], [
            LightpathGene(**g) for g in payload["lightpath_genes"]])
        # Use saved allocations, not a fresh spectrum decoding or a new run.
        decoded = DecodedSolution(chrom, [LightpathAllocation(**a) for a in payload["allocations"]])
        report = StrictValidator(instance).evaluate(decoded)
        assert report.feasible and row["feasible"].lower() == "true", sp
        for field, actual in (("lightpaths", report.total_lightpaths),
                              ("added_lightpaths", report.added_lightpaths),
                              ("removed_lightpaths", report.removed_lightpaths),
                              ("reconfiguration_distance", report.reconfiguration_distance)):
            assert int(row[field]) == actual, (sp, field)
        assert report.total_lightpaths == len(instance.baseline.lightpaths) + report.added_lightpaths - report.removed_lightpaths
        assert report.total_lightpaths >= max(0, len(instance.baseline.lightpaths) - instance.rho)
        audited.append({"case_id": case, "seed": row["algorithm_seed"],
                        "algorithm": row["algorithm"], "feasible": True,
                        "lightpaths": report.total_lightpaths})
        source_hashes[str(sp.relative_to(REPO))] = sha(sp)
    groups = {}
    for row in rows:
        key = row["case_id"], row["algorithm_seed"]
        groups.setdefault(key, {})[row["algorithm"]] = row
    wins = ties = losses = random_ties = 0
    for pair in groups.values():
        ga, sa = pair["GA"], pair["SA"]
        assert ga["instance_hash"] == sa["instance_hash"]
        assert ga["initial_state_hash"] == sa["initial_state_hash"]
        delta = int(ga["lightpaths"]) - int(sa["lightpaths"])
        wins += delta < 0
        ties += delta == 0
        losses += delta > 0
        if ga["baseline_strategy"] == "random-k-shortest":
            random_ties += ga["lightpaths"] == pair["GA_REFERENCE"]["lightpaths"]
    assert (wins, ties, losses, random_ties) == (36, 0, 0, 18)
    return rows, source_hashes, {"saved_solutions_revalidated": len(audited),
                               "baselines_revalidated": len(instances),
                               "GA_vs_SA": {"wins": wins, "ties": ties, "losses": losses},
                               "random_GA_vs_complete_ties": random_ties,
                               "allocation_checks": audited}


def selected(rows, baseline, traffic, demand, algorithm):
    values = [r for r in rows if r["baseline_strategy"] == baseline
              and r["traffic_profile"] == traffic and int(r["num_demands"]) == demand
              and r["algorithm"] == algorithm]
    assert len(values) == 3
    return values


def mean(rows, field):
    return statistics.mean(float(r[field]) for r in rows)


def make_table(rows):
    lines = [r"\begin{table*}[t]", r"\centering", r"\small",
             r"\caption{Completed pilot means over three algorithm seeds. Runtime is optimization time in seconds.}",
             r"\label{tab:ga-pilot}", r"\begin{tabular}{llrrrrrr}", r"\toprule",
             r"Baseline & Traffic & Demands & $N_0$ & GA LP & SA LP & GA time & SA time \\",
             r"\midrule"]
    for b in ("random-k-shortest", "shortest-path"):
        for t in ("uniform", "hotspot"):
            for n in (20, 60, 100):
                ga, sa = [selected(rows, b, t, n, a) for a in ("GA", "SA")]
                lines.append(f"{b} & {t} & {n} & {mean(ga, 'initial_lightpaths'):.0f} & "
                             f"{mean(ga, 'lightpaths'):.2f} & {mean(sa, 'lightpaths'):.2f} & "
                             f"{mean(ga, 'optimization_runtime_s'):.2f} & "
                             f"{mean(sa, 'optimization_runtime_s'):.2f} " + r"\\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}", r"\end{table*}"])


def make_figures(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    directory = HERE / "figures"
    directory.mkdir(exist_ok=True)
    specifications = (
        ("lightpaths", "ga_comparison_lightpaths", "Lightpaths", False),
        ("optimization_runtime_s", "ga_comparison_runtime", "Optimization time (s)", True),
        ("full_evaluations", "ga_comparison_full_evaluations", "Full evaluations", True),
        ("gap_to_lower_bound", "ga_comparison_gap_to_bound", "Gap to lower bound", False),
    )
    for field, stem, ylabel, log_y in specifications:
        fig, axes = plt.subplots(2, 2, figsize=(11, 7))
        for i, baseline in enumerate(("random-k-shortest", "shortest-path")):
            for j, traffic in enumerate(("uniform", "hotspot")):
                ax = axes[i, j]
                for algorithm, color, marker in (("GA", "#2563eb", "o"), ("SA", "#dc2626", "s")):
                    sets = [[float(r[field]) for r in selected(rows, baseline, traffic, n, algorithm)]
                            for n in (20, 60, 100)]
                    ax.plot([20, 60, 100], [statistics.mean(s) for s in sets], label=algorithm,
                            color=color, marker=marker, linewidth=2)
                    ax.fill_between([20, 60, 100], [min(s) for s in sets], [max(s) for s in sets],
                                    color=color, alpha=0.12)
                ax.set_title(f"{baseline} / {traffic}", fontsize=11)
                ax.set_xlabel("Number of demands")
                ax.set_ylabel(ylabel)
                ax.set_xticks([20, 60, 100])
                ax.grid(alpha=0.25)
                if log_y:
                    ax.set_yscale("log")
        fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2,
                   bbox_to_anchor=(0.5, 0.97), frameon=False)
        fig.suptitle("Completed pilot: mean and min--max over three algorithm seeds", fontsize=13, y=1.0)
        note = "Actual instances: C = 80 Gbps, W = 70, rho = 35; effective stopping budgets differ."
        if field == "optimization_runtime_s":
            note += " Two case processes."
        fig.text(0.5, 0.008, note, ha="center", fontsize=8)
        fig.tight_layout(rect=(0, 0.035, 1, 0.92))
        fig.savefig(directory / (stem + ".png"), dpi=220, bbox_inches="tight")
        fig.savefig(directory / (stem + ".pdf"), bbox_inches="tight")
        plt.close(fig)


def main():
    before = sha(SOURCE)
    source = Document(SOURCE)
    texts = [p.text for p in source.paragraphs]
    boundary = texts.index(r"\section{Simulated Annealing Algorithm}")
    tail = texts.index(r"\section*{Acknowledgment}")
    prefix = "\n".join(texts[:boundary]) + "\n"
    v = (HERE / "section_v_ga.tex").read_text(encoding="utf-8").rstrip()
    rows, hashes, audit = audit_results()
    vi = (HERE / "section_vi_vii_ga.tex").read_text(encoding="utf-8")
    vi = vi.replace("% REPORT_PILOT_TABLE", make_table(rows)).rstrip()
    ending = "\n".join(texts[tail:])
    text = prefix + v + "\n\n" + vi + "\n\n" + ending + "\n"
    structure = assert_latex_structure(text)
    (HERE / "paper_GA.tex").write_text(text, encoding="utf-8", newline="\n")
    # Original paragraph XML up to Section V is retained without retyping.
    doc = Document(SOURCE)
    original_xml = [deepcopy(p._p) for p in doc.paragraphs[:boundary]]
    for paragraph in list(doc.paragraphs[boundary:]):
        paragraph._p.getparent().remove(paragraph._p)
    style_name = "GA LaTeX Source"
    style = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
    style.font.name = "Consolas"
    style.font.size = Pt(9)
    style.paragraph_format.space_after = Pt(0)
    style.paragraph_format.space_before = Pt(0)
    for line in (v + "\n\n" + vi + "\n\n" + ending).split("\n"):
        doc.add_paragraph(line, style=style_name)
    doc.core_properties.title = "GA report: LaTeX source for Overleaf"
    doc.core_properties.subject = "Source through Section IV preserved; GA lightpath_beam in Section V"
    doc.save(OUT)
    check = Document(OUT)
    assert [p.text for p in check.paragraphs[:boundary]] == texts[:boundary]
    from lxml import etree
    for original, copied in zip(original_xml, check.paragraphs[:boundary]):
        assert etree.tostring(original, method="c14n", exclusive=True) == etree.tostring(copied._p, method="c14n", exclusive=True)
    assert "\n".join(p.text for p in check.paragraphs) + "\n" == text
    assert sha(SOURCE) == before
    make_figures(rows)
    # The supplied DOCX refers to the user's existing Overleaf bibliography.
    # Nearby historical .bib files do not contain those cited entries: do not
    # substitute them or invent references in the report package.
    bibliography = REPO.parent / "Cross-Layer-Optimization_Hung_HUST/Biblio"
    bibtext = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in bibliography.glob("*.bib"))
    keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)", bibtext))
    clean = re.sub(r"(?<!\\)%[^\n]*", "", text)
    cites = {key.strip() for group in re.findall(r"\\cite\{([^}]+)\}", clean) for key in group.split(",")}
    missing_citations = sorted(cites - keys)
    for path in [SOURCE, HERE / "section_v_ga.tex", HERE / "section_vi_vii_ga.tex",
                 REPO / "strict_ga.py", REPO / "strict_eon.py", REPO / "strict_decoder.py",
                 REPO / "lightpath_study.py", PRESENT / "Feedback_RL_2026_09_11.pdf"]:
        hashes[str(path.relative_to(REPO))] = sha(path)
    result = {
        "prefix_paragraphs_preserved": boundary, "prefix_XML_equal": True,
        "prefix_text_sha256": hashlib.sha256(prefix.encode()).hexdigest(),
        "source_docx_unchanged": sha(SOURCE) == before,
        "docx_text_equals_tex": True, "structure": structure,
        "unresolved_citation_keys": missing_citations,
        "latex_compilation": "Not executed: no local LaTeX engine was found. Structural checks are not compilation.",
        "actual_pilot_parameters": {"capacity_gbps": 80, "spectrum_slots": 70, "rho": 35},
        "audit": audit, "source_hashes": hashes,
    }
    (HERE / "report_checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    archive = PRESENT / "paper_GA_overleaf.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(HERE.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and "Biblio" not in path.parts and path.suffix != ".py":
                z.write(path, path.relative_to(HERE))
    print(json.dumps({"docx": str(OUT), "overleaf_zip": str(archive),
                      "preserved_paragraphs": boundary, "revalidated_solutions": len(audit["allocation_checks"]),
                      "sections": structure["sections"], "prefix_xml_equal": True}, indent=2))


if __name__ == "__main__":
    main()
