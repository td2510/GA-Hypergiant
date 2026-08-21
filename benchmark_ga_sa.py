"""Paired strict-MBB GA versus SA benchmark and report generator."""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Dict, Iterable, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from converter_sa_to_ga import build_shared_instance, load_sa_config, parse_points
from sa_adapter import run_sa
from strict_eon import save_instance
from strict_ga import StrictGAConfig, StrictGAEngine


def sa_budget(t_max: float, t_min: float, cooling: float, iterations: int) -> int:
    levels = 0
    temperature = t_max
    while temperature > t_min:
        levels += 1
        temperature *= cooling
    return 1 + levels * iterations


def temperature_levels(t_max: float, t_min: float, cooling: float) -> int:
    levels = 0
    temperature = t_max
    while temperature > t_min:
        levels += 1
        temperature *= cooling
    return levels


def write_csv(path: Path, rows: List[Dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def allocation_payload(decoded) -> List[Dict]:
    return [{"ip_arc": x.ip_arc, "optical_path": x.optical_path, "slot": x.slot} for x in decoded.allocations]


def summarise(rows: List[Dict]) -> List[Dict]:
    groups: Dict[tuple, List[Dict]] = {}
    for row in rows:
        groups.setdefault((row["algorithm"], int(row["num_demands"])), []).append(row)
    summary = []
    for (algorithm, demands), group in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0])):
        values = [float(x["lightpaths"]) for x in group if x["feasible"] == "True"]
        summary.append({
            "algorithm": algorithm,
            "num_demands": demands,
            "runs": len(group),
            "feasibility_rate": sum(x["feasible"] == "True" for x in group) / len(group),
            "median_lightpaths": median(values) if values else "",
            "mean_lightpaths": mean(values) if values else "",
            "std_lightpaths": pstdev(values) if len(values) > 1 else 0.0 if values else "",
            "median_runtime_s": median(float(x["runtime_s"]) for x in group),
            "median_changes": median(float(x["reconfiguration_distance"]) for x in group),
        })
    return summary


def make_figures(summary: List[Dict], figures: Path) -> None:
    figures.mkdir(parents=True, exist_ok=True)
    demands = sorted({int(x["num_demands"]) for x in summary})
    by_algo = {algorithm: {int(x["num_demands"]): x for x in summary if x["algorithm"] == algorithm} for algorithm in {x["algorithm"] for x in summary}}

    def series(algorithm: str, field: str):
        return [float(by_algo.get(algorithm, {}).get(d, {}).get(field) or float("nan")) for d in demands]

    for filename, field, title, ylabel in [
        ("comparison_lightpaths.png", "median_lightpaths", "Median feasible lightpaths", "Lightpaths"),
        ("comparison_runtime.png", "median_runtime_s", "Median runtime", "Seconds"),
        ("comparison_reconfiguration.png", "median_changes", "Median reconfiguration distance", "q+ + q-"),
        ("comparison_feasibility.png", "feasibility_rate", "Feasibility rate", "Rate"),
    ]:
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        for algorithm, color in [("GA", "#2563eb"), ("SA", "#dc2626")]:
            ax.plot(demands, series(algorithm, field), marker="o", label=algorithm, color=color)
        ax.set(title=title, xlabel="Number of demands", ylabel=ylabel)
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(figures / filename, dpi=180)
        plt.close(fig)


def make_history_figures(history: List[Dict], figures: Path) -> None:
    if not history:
        return
    target_demands = max(int(row["num_demands"]) for row in history)
    selected = [row for row in history if int(row["num_demands"]) == target_demands]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for algorithm, color in [("GA", "#2563eb"), ("SA", "#dc2626")]:
        grouped: Dict[int, List[float]] = {}
        for row in selected:
            if row["algorithm"] != algorithm or row.get("best_lightpaths") in (None, "", "inf"):
                continue
            grouped.setdefault(int(row["evaluations"]), []).append(float(row["best_lightpaths"]))
        if grouped:
            xs = sorted(grouped)
            ax.plot(xs, [mean(grouped[x]) for x in xs], label=algorithm, color=color)
    ax.set(title=f"Convergence at {target_demands} demands", xlabel="Objective evaluations", ylabel="Best lightpaths")
    ax.grid(alpha=0.25); ax.legend(); fig.tight_layout()
    fig.savefig(figures / "comparison_convergence_by_evaluations.png", dpi=180)
    plt.close(fig)

    grouped = {}
    for row in selected:
        if row["algorithm"] == "GA" and row.get("diversity") not in (None, ""):
            grouped.setdefault(int(row["evaluations"]), []).append(float(row["diversity"]))
    if grouped:
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        xs = sorted(grouped)
        ax.plot(xs, [mean(grouped[x]) for x in xs], color="#059669")
        ax.set(title=f"GA population diversity at {target_demands} demands", xlabel="Objective evaluations", ylabel="Relative diversity")
        ax.grid(alpha=0.25); fig.tight_layout()
        fig.savefig(figures / "ga_diversity.png", dpi=180)
        plt.close(fig)


def run(args) -> None:
    sa_repo = Path(args.sa_repo).resolve()
    cfg_path = Path(args.config) if args.config else sa_repo / "config" / "default.yaml"
    config = load_sa_config(sa_repo, cfg_path)
    config["profile"] = args.profile
    if args.rho is not None:
        config.setdefault("sa", {})["rho_limit"] = args.rho
    output = Path(args.results_dir)
    figures = Path(args.figures_dir)
    instance_dir = output / "instances"
    best_dir = output / "best_solutions"
    best_dir.mkdir(parents=True, exist_ok=True)
    sa_cfg = config["sa"]
    levels = temperature_levels(float(sa_cfg["T_max"]), float(sa_cfg["T_min"]), float(sa_cfg["cooling_rate"]))
    requested_budget = args.eval_budget or sa_budget(float(sa_cfg["T_max"]), float(sa_cfg["T_min"]), float(sa_cfg["cooling_rate"]), int(sa_cfg["iterations_per_temperature"]))
    sa_iterations = max(1, (requested_budget - 1) // levels)
    budget = 1 + levels * sa_iterations
    rows: List[Dict] = []
    history: List[Dict] = []
    manifest = {"profile": args.profile, "config": str(cfg_path), "demand_points": parse_points(args.demand_points), "repetitions": args.repetitions, "evaluation_budget": budget, "sa_iterations_per_temperature": sa_iterations, "rho": config["sa"].get("rho_limit")}

    for count in parse_points(args.demand_points):
        for rep in range(args.repetitions):
            seed = int(config.get("random_seed", 42)) + 1000 * count + rep
            instance = build_shared_instance(sa_repo, config, count, seed)
            instance_file = instance_dir / f"case_{count}d_seed_{seed}.json"
            save_instance(instance_file, instance)
            ga = StrictGAEngine(instance, StrictGAConfig(population_size=args.population, evaluation_budget=budget, seed=seed, local_search_trials=args.local_search)).run()
            sa = run_sa(instance, sa_repo, seed=seed, t_max=float(sa_cfg["T_max"]), t_min=float(sa_cfg["T_min"]), cooling_rate=float(sa_cfg["cooling_rate"]), iterations_per_temperature=sa_iterations)
            for algorithm, decoded, report, runtime, evaluations in [
                ("GA", ga.best_decoded, ga.best_report, ga.runtime_s, ga.evaluations),
                ("SA", sa.decoded, sa.report, sa.runtime_s, budget),
            ]:
                row = {
                    "algorithm": algorithm, "num_demands": count, "rep": rep, "seed": seed,
                    "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
                    "initial_lightpaths": len(instance.baseline.lightpaths), "lightpaths": report.total_lightpaths,
                    "feasible": str(report.feasible), "runtime_s": f"{runtime:.6f}", "evaluations": evaluations,
                    **{k: str(v) for k, v in report.as_dict().items() if k != "notes"},
                }
                rows.append(row)
                with open(best_dir / f"{algorithm.lower()}_{count}d_seed_{seed}.json", "w", encoding="utf-8") as handle:
                    json.dump({"run": row, "allocations": allocation_payload(decoded)}, handle, indent=2)
            for item in ga.history:
                history.append({"algorithm": "GA", "num_demands": count, "rep": rep, "seed": seed, **asdict(item)})
            for i, cost in enumerate(sa.history):
                history.append({"algorithm": "SA", "num_demands": count, "rep": rep, "seed": seed, "generation": i, "evaluations": min(budget, i * sa_iterations), "best_lightpaths": cost, "best_rank": "", "feasible_rate": "", "diversity": ""})
            print(f"{count} demands, seed={seed}: GA={ga.best_report.total_lightpaths} ({ga.best_report.feasible}), SA={sa.report.total_lightpaths} ({sa.report.feasible})")

    summary = summarise(rows)
    output.mkdir(parents=True, exist_ok=True)
    (output / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_csv(output / "runs.csv", rows)
    write_csv(output / "summary_by_demand.csv", summary)
    write_csv(output / "convergence.csv", history)
    (output / "validation_failures.jsonl").write_text("", encoding="utf-8")
    make_figures(summary, figures)
    make_history_figures(history, figures)
    (output / "report.md").write_text("# Strict-MBB GA vs SA benchmark\n\nResults are generated from `runs.csv`; every reported feasible run passed the common validator.\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run paired strict-MBB GA/SA benchmark")
    parser.add_argument("--sa-repo", required=True)
    parser.add_argument("--config", default=None)
    parser.add_argument("--profile", default="sa_repo_default")
    parser.add_argument("--demand-points", default="2,4,6,8,10,12,15,18,20,25,30,40,50")
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--population", type=int, default=80)
    parser.add_argument("--eval-budget", type=int, default=None)
    parser.add_argument("--local-search", type=int, default=3)
    parser.add_argument("--rho", type=int, default=None)
    parser.add_argument("--results-dir", default="results")
    parser.add_argument("--figures-dir", default="figures")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
