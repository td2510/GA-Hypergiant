"""Merge parallel equal-budget GA/SA runs and refresh comparison figures."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from run_ga_experiment import HISTORY_FIELDS, RUN_FIELDS, summary_rows, write_csv


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results" / "equal_budget"
FIGURES = ROOT / "figures"
COUNTS = (100, 120, 140, 160, 180, 200)
BUDGET = 33_409


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def validate_pair(count: int, pair: list[dict[str, str]]) -> None:
    if {row["algorithm"] for row in pair} != {"GA", "SA"} or len(pair) != 2:
        raise RuntimeError(f"{count} demands: expected exactly one GA and one SA row")
    if any(int(row["full_evaluations"]) != BUDGET for row in pair):
        observed = [row["full_evaluations"] for row in pair]
        raise RuntimeError(f"{count} demands: expected budget {BUDGET}, got {observed}")
    if any(row["feasible"].lower() != "true" for row in pair):
        raise RuntimeError(f"{count} demands: at least one solution is infeasible")
    if len({row["instance_hash"] for row in pair}) != 1:
        raise RuntimeError(f"{count} demands: instance hashes differ")
    if len({row["initial_state_hash"] for row in pair}) != 1:
        raise RuntimeError(f"{count} demands: baseline hashes differ")


def plot_comparisons(runs: list[dict[str, str]]) -> None:
    by_key = {(row["algorithm"], int(row["num_demands"])): row for row in runs}
    colors = {"GA": "#2563eb", "SA": "#dc2626"}
    markers = {"GA": "o", "SA": "s"}
    output_dirs = (FIGURES, RESULTS / "figures")
    for directory in output_dirs:
        directory.mkdir(parents=True, exist_ok=True)

    def draw(filename: str, field: str, title: str, ylabel: str, log_y: bool = False) -> None:
        fig, ax = plt.subplots(figsize=(8.2, 4.8))
        for algorithm in ("GA", "SA"):
            values = [float(by_key[(algorithm, count)][field]) for count in COUNTS]
            ax.plot(
                COUNTS,
                values,
                color=colors[algorithm],
                marker=markers[algorithm],
                linewidth=2.2,
                markersize=6,
                label=algorithm,
            )
            for count, value in zip(COUNTS, values):
                label = f"{value:.0f}" if field == "lightpaths" else f"{value:.1f}"
                # Lightpath results differ by at most two units, so put GA labels
                # below and SA labels above the points to keep both readable.
                if field == "lightpaths":
                    offset = (0, -11) if algorithm == "GA" else (0, 8)
                    vertical_alignment = "top" if algorithm == "GA" else "bottom"
                else:
                    offset = (0, 7)
                    vertical_alignment = "bottom"
                ax.annotate(
                    label,
                    (count, value),
                    xytext=offset,
                    textcoords="offset points",
                    ha="center",
                    va=vertical_alignment,
                    fontsize=8,
                    color=colors[algorithm],
                )
        ax.set_title(title)
        ax.set_xlabel("Number of demands")
        ax.set_ylabel(ylabel)
        ax.set_xticks(COUNTS)
        if log_y:
            ax.set_yscale("log")
        ax.margins(y=0.12 if log_y else 0.08)
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        for directory in output_dirs:
            fig.savefig(directory / filename, dpi=180)
        plt.close(fig)

    draw(
        "comparison_lightpaths.png",
        "lightpaths",
        f"Equal-budget lightpath comparison ({BUDGET:,} full evaluations each)",
        "Lightpaths",
    )
    draw(
        "comparison_runtime.png",
        "runtime_s",
        f"Runtime comparison ({BUDGET:,} full evaluations each)",
        "Runtime (seconds, log scale)",
        log_y=True,
    )


def main() -> None:
    runs: list[dict[str, str]] = []
    history: list[dict[str, str]] = []
    best_dir = RESULTS / "best_solutions"
    best_dir.mkdir(parents=True, exist_ok=True)

    for count in COUNTS:
        part = RESULTS / "parts" / str(count)
        pair = read_rows(part / "runs.csv")
        validate_pair(count, pair)
        runs.extend(pair)
        history.extend(read_rows(part / "convergence.csv"))
        for solution in (part / "best_solutions").glob("*.json"):
            shutil.copy2(solution, best_dir / solution.name)

    runs.sort(key=lambda row: (int(row["num_demands"]), row["algorithm"]))
    history.sort(key=lambda row: (int(row["num_demands"]), row["algorithm"], int(row["generation"])))
    write_csv(RESULTS / "runs.csv", runs, RUN_FIELDS)
    write_csv(RESULTS / "convergence.csv", history, HISTORY_FIELDS)
    write_csv(
        RESULTS / "summary_by_demand.csv",
        summary_rows(runs, list(COUNTS)),
        ["algorithm", "num_demands", "runs", "feasibility_rate", "lightpaths",
         "runtime_s", "reconfiguration_distance", "full_evaluations"],
    )

    manifest = {
        "algorithms": ["GA", "SA"],
        "demand_points": list(COUNTS),
        "seeds": {str(count): 1000 * count + 42 for count in COUNTS},
        "equal_full_evaluation_budget": BUDGET,
        "ga": {"population": 20, "max_generations": 2500, "local_search_trials": 0},
        "sa": {"T_max": 1500.0, "T_min": 1.0, "cooling_rate": 0.95,
               "iterations_per_temperature": 232},
        "comparison_note": "GA and SA use exactly the same reported full-evaluation budget on every paired instance.",
    }
    (RESULTS / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (RESULTS / "validation_failures.jsonl").write_text("", encoding="utf-8")

    by_key = {(row["algorithm"], int(row["num_demands"])): row for row in runs}
    report = [
        "# Equal-budget GA and SA comparison",
        "",
        f"Both algorithms use exactly {BUDGET:,} reported full evaluations per instance.",
        "",
        "| Demands | GA lightpaths | SA lightpaths | GA runtime (s) | SA runtime (s) |",
        "|---:|---:|---:|---:|---:|",
    ]
    for count in COUNTS:
        ga = by_key[("GA", count)]
        sa = by_key[("SA", count)]
        report.append(
            f"| {count} | {ga['lightpaths']} | {sa['lightpaths']} | "
            f"{float(ga['runtime_s']):.3f} | {float(sa['runtime_s']):.3f} |"
        )
    report.extend(["", "Every solution passed the shared strict-MBB validator.", ""])
    (RESULTS / "report.md").write_text("\n".join(report), encoding="utf-8")
    plot_comparisons(runs)
    print(f"Merged {len(runs)} runs at budget {BUDGET}")
    print(f"Updated {FIGURES / 'comparison_lightpaths.png'}")
    print(f"Updated {FIGURES / 'comparison_runtime.png'}")


if __name__ == "__main__":
    main()
