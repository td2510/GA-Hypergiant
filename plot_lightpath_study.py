"""Generate paired GA-vs-SA figures for the lightpath study.

``auto`` intentionally uses validation only when all 216 validation runs are
present; otherwise it falls back to the complete 144-run pilot.  This prevents
partially completed demand points from producing visually biased curves.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


BASELINES = ("random-k-shortest", "shortest-path")
TRAFFICS = ("uniform", "hotspot")
COLORS = {"GA": "#2563eb", "SA": "#dc2626"}
MARKERS = {"GA": "o", "SA": "s"}
EXPECTED = {"pilot": 144, "validation": 216}


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def choose_phase(raw: Path, requested: str) -> Tuple[str, List[Dict[str, str]]]:
    candidates = ("validation", "pilot") if requested == "auto" else (requested,)
    for phase in candidates:
        path = raw / f"{phase}_runs.csv"
        if not path.exists():
            continue
        rows = read_csv(path)
        good = [row for row in rows if row.get("status") == "ok"]
        if requested != "auto" or len(good) == EXPECTED[phase]:
            return phase, good
    raise FileNotFoundError("No complete pilot/validation runs.csv is available")


def newest_pairs(rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    return [row for row in rows if row["algorithm"] in {"GA", "SA"}]


def demands_in(rows: Sequence[Dict[str, str]]) -> List[int]:
    return sorted({int(row["num_demands"]) for row in rows})


def as_number(row: Dict[str, str], field: str) -> float:
    value = row.get(field, "")
    if field == "feasible":
        return 1.0 if str(value).lower() == "true" else 0.0
    return float(value) if value not in ("", None) else math.nan


def aggregate(rows: Sequence[Dict[str, str]], algorithm: str, baseline: str,
              traffic: str, demand: int, field: str) -> Tuple[float, float, float]:
    values = [as_number(row, field) for row in rows
              if row["algorithm"] == algorithm
              and row["baseline_strategy"] == baseline
              and row["traffic_profile"] == traffic
              and int(row["num_demands"]) == demand]
    values = [value for value in values if math.isfinite(value)]
    if not values:
        return math.nan, math.nan, math.nan
    return float(np.mean(values)), min(values), max(values)


def facet_metric(rows: Sequence[Dict[str, str]], demands: Sequence[int], output: Path,
                 filename: str, field: str, ylabel: str, phase: str, *, log_y: bool = False,
                 ylim: Tuple[float, float] | None = None) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), sharex=True)
    for baseline_index, baseline in enumerate(BASELINES):
        for traffic_index, traffic in enumerate(TRAFFICS):
            ax = axes[baseline_index, traffic_index]
            for algorithm in ("GA", "SA"):
                triples = [aggregate(rows, algorithm, baseline, traffic, demand, field) for demand in demands]
                means = np.asarray([item[0] for item in triples], dtype=float)
                minima = np.asarray([item[1] for item in triples], dtype=float)
                maxima = np.asarray([item[2] for item in triples], dtype=float)
                ax.plot(demands, means, color=COLORS[algorithm], marker=MARKERS[algorithm],
                        linewidth=2.2, markersize=5.5, label=algorithm)
                ax.fill_between(demands, minima, maxima, color=COLORS[algorithm], alpha=0.14)
            ax.set_title(f"{baseline} · {traffic}", fontsize=10)
            ax.set_xticks(demands)
            ax.grid(alpha=0.25)
            if log_y:
                ax.set_yscale("log")
            if ylim:
                ax.set_ylim(*ylim)
            if baseline_index == 1:
                ax.set_xlabel("Số demand")
            if traffic_index == 0:
                ax.set_ylabel(ylabel)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=2, frameon=False)
    fig.suptitle(f"GA mới nhất và SA — {phase} (trung bình và min–max của 3 seed)", y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.savefig(output / filename, dpi=190)
    plt.close(fig)


def paired_deltas(rows: Sequence[Dict[str, str]], demands: Sequence[int], output: Path, phase: str) -> None:
    keyed = {(row["case_id"], row["algorithm_seed"], row["algorithm"]): row for row in rows}
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), sharex=True, sharey=True)
    for baseline_index, baseline in enumerate(BASELINES):
        for traffic_index, traffic in enumerate(TRAFFICS):
            ax = axes[baseline_index, traffic_index]
            means, minima, maxima = [], [], []
            for demand in demands:
                differences = []
                ga_rows = [row for row in rows if row["algorithm"] == "GA"
                           and row["baseline_strategy"] == baseline
                           and row["traffic_profile"] == traffic
                           and int(row["num_demands"]) == demand]
                for ga in ga_rows:
                    sa = keyed.get((ga["case_id"], ga["algorithm_seed"], "SA"))
                    if sa:
                        differences.append(float(ga["lightpaths"]) - float(sa["lightpaths"]))
                means.append(float(np.mean(differences))); minima.append(min(differences)); maxima.append(max(differences))
            ax.axhline(0, color=COLORS["SA"], linewidth=1.2, linestyle="--", label="Hòa")
            ax.plot(demands, means, color=COLORS["GA"], marker=MARKERS["GA"], linewidth=2.2,
                    label="GA − SA")
            ax.fill_between(demands, minima, maxima, color=COLORS["GA"], alpha=0.16)
            ax.set_title(f"{baseline} · {traffic}", fontsize=10); ax.set_xticks(demands); ax.grid(alpha=0.25)
            if baseline_index == 1: ax.set_xlabel("Số demand")
            if traffic_index == 0: ax.set_ylabel("Chênh lệch lightpath")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=2, frameon=False)
    fig.suptitle(f"Chênh lệch ghép cặp GA − SA — {phase} (âm: GA tốt hơn)", y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.90)); fig.savefig(output / "ga_vs_sa_lightpath_delta.png", dpi=190); plt.close(fig)


def convergence(raw: Path, rows: Sequence[Dict[str, str]], demands: Sequence[int], output: Path, phase: str) -> None:
    history_path = raw / f"{phase}_convergence.csv"
    if not history_path.exists():
        return
    history = [row for row in read_csv(history_path) if row["algorithm"] in {"GA", "SA"}]
    target_demand = max(demands)
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), sharex=False)
    for baseline_index, baseline in enumerate(BASELINES):
        for traffic_index, traffic in enumerate(TRAFFICS):
            ax = axes[baseline_index, traffic_index]
            for algorithm in ("GA", "SA"):
                curves = []
                subset = [row for row in history if row["algorithm"] == algorithm
                          and row["baseline_strategy"] == baseline and row["traffic_profile"] == traffic
                          and int(row["num_demands"]) == target_demand]
                for seed in sorted({row["algorithm_seed"] for row in subset}):
                    curve = sorted((int(row["evaluations"]), float(row["best_lightpaths"]))
                                   for row in subset if row["algorithm_seed"] == seed
                                   and row.get("best_lightpaths") not in ("", None))
                    if curve:
                        curves.append(curve)
                if not curves:
                    continue
                maximum = min(curve[-1][0] for curve in curves)
                grid = np.unique(np.maximum(1, np.geomspace(1, max(1, maximum), 80).astype(int)))
                sampled = []
                for curve in curves:
                    xs = np.asarray([point[0] for point in curve]); ys = np.asarray([point[1] for point in curve])
                    indices = np.searchsorted(xs, grid, side="right") - 1
                    indices = np.maximum(indices, 0); sampled.append(ys[indices])
                data = np.asarray(sampled)
                ax.plot(grid, np.mean(data, axis=0), color=COLORS[algorithm], linewidth=2.2, label=algorithm)
                ax.fill_between(grid, np.min(data, axis=0), np.max(data, axis=0), color=COLORS[algorithm], alpha=0.14)
            ax.set_xscale("log"); ax.set_title(f"{baseline} · {traffic}", fontsize=10); ax.grid(alpha=0.25)
            if baseline_index == 1: ax.set_xlabel("Full evaluations (log)")
            if traffic_index == 0: ax.set_ylabel("Best lightpaths")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=2, frameon=False)
    fig.suptitle(f"Hội tụ tại {target_demand} demand — {phase} (ngân sách thực của mỗi thuật toán)", y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.90)); fig.savefig(output / "comparison_convergence.png", dpi=190); plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot newest GA against SA from complete study results")
    parser.add_argument("--study-dir", default="figures/ga_lightpath_study")
    parser.add_argument("--phase", choices=("auto", "pilot", "validation"), default="auto")
    args = parser.parse_args()
    output = Path(args.study_dir).resolve(); raw = output / "raw_results"
    phase, all_rows = choose_phase(raw, args.phase)
    rows = newest_pairs(all_rows); demands = demands_in(rows)
    facet_metric(rows, demands, output, "comparison_lightpaths.png", "lightpaths", "Lightpaths", phase)
    facet_metric(rows, demands, output, "comparison_runtime.png", "optimization_runtime_s", "Thời gian tối ưu (giây, log)", phase, log_y=True)
    facet_metric(rows, demands, output, "comparison_wallclock.png", "wall_clock_s", "Wall-clock (giây, log)", phase, log_y=True)
    facet_metric(rows, demands, output, "comparison_gap_to_bound.png", "gap_to_lower_bound", "Gap tới cận dưới", phase)
    facet_metric(rows, demands, output, "comparison_full_evaluations.png", "full_evaluations", "Full evaluations (log)", phase, log_y=True)
    facet_metric(rows, demands, output, "comparison_feasibility.png", "feasible", "Tỷ lệ feasible", phase, ylim=(-0.02, 1.05))
    paired_deltas(rows, demands, output, phase)
    convergence(raw, rows, demands, output, phase)
    print(f"Generated GA-vs-SA figures from complete {phase} data: {len(rows)} paired-algorithm rows")


if __name__ == "__main__":
    main()
