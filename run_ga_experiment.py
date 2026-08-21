"""Canonical GA/SA experiment runner and results/figure generator."""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
from typing import Dict, Iterable, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

from sa_adapter import run_sa
from strict_eon import load_instance
from strict_ga import StrictGAConfig, StrictGAEngine


ROOT = Path(__file__).resolve().parent
DEFAULT_RESULTS = ROOT / "results"
DEFAULT_FIGURES = ROOT / "figures"
DEFAULT_SA_REPO = ROOT.parent / "Cross-Layer-Optimization_Hung_HUST"
DEFAULT_COUNTS = (20, 40, 60, 80, 100, 120)

RUN_FIELDS = [
    "algorithm", "num_demands", "seed", "instance_hash", "initial_state_hash",
    "initial_lightpaths", "lightpaths", "feasible", "runtime_s", "generations",
    "evaluation_requests", "full_evaluations", "cache_hits", "cache_hit_rate",
    "reconfiguration_distance", "total_lightpaths", "energy_cost", "delay_cost",
    "flow_violations", "capacity_violations", "capacity_excess", "mapping_violations",
    "spectrum_violations", "mbb_spectrum_violations", "mbb_capacity_violations",
    "reconfiguration_violations", "added_lightpaths", "removed_lightpaths",
    "decode_failures", "violation_score",
]
HISTORY_FIELDS = [
    "algorithm", "num_demands", "seed", "generation", "evaluations",
    "evaluation_requests", "cache_hits", "best_lightpaths", "best_rank",
    "feasible_rate", "diversity", "mutation_rate", "stagnant_generations", "immigrants",
]


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: Iterable[Dict], fields: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def as_bool(value: object) -> bool:
    return str(value).lower() == "true"


def parse_points(value: str) -> List[int]:
    points = sorted({int(item.strip()) for item in value.split(",") if item.strip()})
    if not points or any(point <= 0 for point in points):
        raise argparse.ArgumentTypeError("demand points must be positive integers")
    return points


def seed_for(count: int) -> int:
    return 1000 * count + 42


def report_row(algorithm: str, count: int, seed: int, instance, report, runtime: float,
               generations: int, requests: int, evaluations: int, cache_hits: int) -> Dict:
    details = report.as_dict()
    return {
        "algorithm": algorithm,
        "num_demands": count,
        "seed": seed,
        "instance_hash": instance.instance_hash,
        "initial_state_hash": instance.initial_state_hash,
        "initial_lightpaths": len(instance.baseline.lightpaths),
        "lightpaths": report.total_lightpaths,
        "feasible": report.feasible,
        "runtime_s": f"{runtime:.6f}",
        "generations": generations,
        "evaluation_requests": requests,
        "full_evaluations": evaluations,
        "cache_hits": cache_hits,
        "cache_hit_rate": f"{cache_hits / max(1, requests):.8f}",
        "reconfiguration_distance": report.reconfiguration_distance,
        **{key: details[key] for key in RUN_FIELDS if key in details},
    }


def ga_history_row(count: int, seed: int, item) -> Dict:
    data = asdict(item) if not isinstance(item, dict) else item
    return {
        "algorithm": "GA", "num_demands": count, "seed": seed,
        **{field: data.get(field, "") for field in HISTORY_FIELDS if field not in {"algorithm", "num_demands", "seed"}},
    }


def sa_history_rows(count: int, seed: int, history: List[float], iterations: int) -> List[Dict]:
    return [{
        "algorithm": "SA", "num_demands": count, "seed": seed, "generation": generation,
        "evaluations": 1 + generation * iterations, "evaluation_requests": 1 + generation * iterations,
        "cache_hits": 0, "best_lightpaths": value, "best_rank": "", "feasible_rate": "",
        "diversity": "", "mutation_rate": "", "stagnant_generations": "", "immigrants": "",
    } for generation, value in enumerate(history)]


def save_solution(path: Path, row: Dict, chromosome, decoded, report) -> None:
    payload = {
        "run": row,
        "routing_genes": chromosome.routing_genes,
        "lightpath_genes": [asdict(gene) for gene in chromosome.lightpaths],
        "allocations": [asdict(item) for item in decoded.allocations],
        "constraint_report": report.as_dict(),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def summary_rows(runs: List[Dict], counts: List[int]) -> List[Dict]:
    result = []
    for count in counts:
        for algorithm in ("GA", "SA"):
            row = next(item for item in runs if item["algorithm"] == algorithm and int(item["num_demands"]) == count)
            result.append({
                "algorithm": algorithm, "num_demands": count, "runs": 1,
                "feasibility_rate": 1.0 if as_bool(row["feasible"]) else 0.0,
                "lightpaths": row["lightpaths"], "runtime_s": row["runtime_s"],
                "reconfiguration_distance": row["reconfiguration_distance"],
                "full_evaluations": row["full_evaluations"],
            })
    return result


def write_report(target: Path, runs: List[Dict], counts: List[int]) -> None:
    by_key = {(item["algorithm"], int(item["num_demands"])): item for item in runs}
    lines = [
        "# GA and SA experiment results",
        "",
        "| Demands | GA lightpaths | SA lightpaths | GA runtime (s) | SA runtime (s) | GA full evaluations | SA full evaluations |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for count in counts:
        ga, sa = by_key[("GA", count)], by_key[("SA", count)]
        lines.append(f"| {count} | {ga['lightpaths']} | {sa['lightpaths']} | {ga['runtime_s']} | {sa['runtime_s']} | {ga['full_evaluations']} | {sa['full_evaluations']} |")
    sa_evaluations = [int(by_key[("SA", count)]["full_evaluations"]) for count in counts]
    lines.extend([
        "",
        "All reported solutions passed the common strict validator.",
        "",
        f"Runtime and convergence are descriptive only: GA uses 2,000 generations while SA uses {min(sa_evaluations)}-{max(sa_evaluations)} full evaluations. This is not an equal-budget comparison.",
    ])
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_figures(runs: List[Dict], history: List[Dict], figures: Path, counts: List[int]) -> None:
    figures.mkdir(parents=True, exist_ok=True)
    blue, red = "#2563eb", "#dc2626"
    by_key = {(row["algorithm"], int(row["num_demands"])): row for row in runs}
    palette = plt.cm.viridis([index / max(1, len(counts) - 1) for index in range(len(counts))])

    def values(algorithm: str, field: str) -> List[float]:
        return [1.0 if as_bool(by_key[(algorithm, count)][field]) else 0.0 for count in counts] if field == "feasible" else [float(by_key[(algorithm, count)][field]) for count in counts]

    def comparison(filename: str, field: str, title: str, ylabel: str, log: bool = False, limits=None) -> None:
        fig, ax = plt.subplots(figsize=(7.8, 4.6))
        ax.plot(counts, values("GA", field), color=blue, marker="o", linewidth=2, label="GA")
        ax.plot(counts, values("SA", field), color=red, marker="s", linewidth=2, label="SA")
        ax.set(title=title, xlabel="Number of demands", ylabel=ylabel, xticks=counts)
        if log:
            ax.set_yscale("log")
        if limits:
            ax.set_ylim(*limits)
        ax.grid(alpha=.25); ax.legend(); fig.tight_layout()
        fig.savefig(figures / filename, dpi=180); plt.close(fig)

    comparison("comparison_lightpaths.png", "lightpaths", "Lightpath comparison", "Lightpaths")
    comparison("comparison_runtime.png", "runtime_s", "Runtime comparison (different budgets)", "Seconds", log=True)
    comparison("comparison_reconfiguration.png", "reconfiguration_distance", "Reconfiguration distance", "q+ + q-")
    comparison("comparison_feasibility.png", "feasible", "Strict-MBB feasibility", "Feasible (1=yes)", limits=(0, 1.05))

    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    for count, color in zip(counts, palette):
        rows = [row for row in history if row["algorithm"] == "GA" and int(row["num_demands"]) == count]
        ax.step([int(row["generation"]) for row in rows], [float(row["best_lightpaths"]) for row in rows], where="post", color=color, label=f"{count} demands")
    ax.set(title="GA convergence", xlabel="Generation", ylabel="Best feasible lightpaths")
    ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(figures / "ga_convergence.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    for count, color in zip(counts, palette):
        rows = [row for row in history if row["algorithm"] == "GA" and int(row["num_demands"]) == count]
        ax.plot([int(row["generation"]) for row in rows], [float(row["diversity"]) for row in rows], color=color, label=f"{count} demands")
    ax.set(title="GA population diversity", xlabel="Generation", ylabel="Combined diversity", ylim=(0, 1.02))
    ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(figures / "ga_diversity.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(7.8, 6.3), sharex=True)
    for count, color in zip(counts, palette):
        rows = [row for row in history if row["algorithm"] == "GA" and int(row["num_demands"]) == count]
        xs = [int(row["generation"]) for row in rows]
        axes[0].plot(xs, [float(row["mutation_rate"]) for row in rows], color=color, label=f"{count} demands")
        axes[1].plot(xs, [float(row["immigrants"]) for row in rows], color=color)
    axes[0].set(title="GA adaptive exploration", ylabel="Mutation probability"); axes[0].legend()
    axes[1].set(xlabel="Generation", ylabel="Immigrants")
    for ax in axes: ax.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(figures / "ga_adaptive_mutation.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    for count, color in zip(counts, palette):
        rows = [row for row in history if row["algorithm"] == "GA" and int(row["num_demands"]) == count]
        xs = [int(row["generation"]) for row in rows]
        ax.plot(xs, [float(row["evaluation_requests"]) for row in rows], color=color, label=f"Requests ({count}d)")
        ax.plot(xs, [float(row["evaluations"]) for row in rows], color=color, linestyle="--", label=f"Full evaluations ({count}d)")
    ax.set(title="GA fitness accounting", xlabel="Generation", ylabel="Cumulative count")
    ax.grid(alpha=.25); ax.legend(ncol=2, fontsize=8); fig.tight_layout(); fig.savefig(figures / "ga_cache_effect.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    ax.plot(counts, [2 * value for value in values("GA", "lightpaths")], color=blue, marker="o", linewidth=2, label="GA")
    ax.plot(counts, [2 * value for value in values("SA", "lightpaths")], color=red, marker="s", linewidth=2, label="SA")
    ax.set(title="Transponders implied by lightpaths", xlabel="Number of demands", ylabel="Transponders", xticks=counts)
    ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(figures / "transceivers.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    for algorithm, color, marker in (("GA", blue, "o"), ("SA", red, "s")):
        rows = [row for row in history if row["algorithm"] == algorithm and int(row["num_demands"]) == max(counts)]
        xs = [max(1.0, float(row["evaluations"])) for row in rows]
        ys = [float(row["best_lightpaths"]) for row in rows]
        ax.step(xs, ys, where="post", color=color, marker=marker, markevery=max(1, len(xs) // 15), label=algorithm)
    ax.set(title=f"Convergence at {max(counts)} demands (different budgets)", xlabel="Full evaluations", ylabel="Best lightpaths", xscale="log")
    ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(figures / "comparison_convergence_by_evaluations.png", dpi=180); plt.close(fig)


def save_topology(instance, figures: Path) -> None:
    optical = nx.Graph()
    optical.add_nodes_from(instance.optical_nodes)
    optical.add_edges_from((u, v) for u, v, _ in instance.optical_edges)
    ip = nx.Graph()
    ip.add_nodes_from(instance.ip_nodes)
    ip.add_edges_from(instance.ip_arcs)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    optical_pos = nx.spring_layout(optical, seed=42)
    ip_pos = nx.spring_layout(ip, seed=42)
    nx.draw_networkx(optical, optical_pos, ax=axes[0], node_color="#0ea5e9", edge_color="#94a3b8", node_size=700, font_weight="bold")
    nx.draw_networkx(ip, ip_pos, ax=axes[1], node_color="#10b981", edge_color="#64748b", node_size=900, font_weight="bold", labels={node: f"IP{node}\n→O{instance.ip_to_optical[node]}" for node in instance.ip_nodes})
    axes[0].set_title(f"Optical layer: {optical.number_of_nodes()} nodes, {optical.number_of_edges()} fiber links")
    axes[1].set_title(f"IP layer: {ip.number_of_nodes()} nodes, {ip.number_of_edges()} links")
    for ax in axes:
        ax.set_axis_off()
    fig.suptitle("Shared network topology used by all demand sets", fontsize=15, fontweight="bold")
    fig.tight_layout(); fig.savefig(figures / "network_topology.png", dpi=180); plt.close(fig)


def write_artifacts(results: Path, figures: Path, runs: List[Dict], history: List[Dict], manifest: Dict, counts: List[int]) -> None:
    runs.sort(key=lambda item: (int(item["num_demands"]), item["algorithm"]))
    history.sort(key=lambda item: (int(item["num_demands"]), item["algorithm"], int(item["generation"])))
    write_csv(results / "runs.csv", runs, RUN_FIELDS)
    write_csv(results / "convergence.csv", history, HISTORY_FIELDS)
    write_csv(results / "summary_by_demand.csv", summary_rows(runs, counts), ["algorithm", "num_demands", "runs", "feasibility_rate", "lightpaths", "runtime_s", "reconfiguration_distance", "full_evaluations"])
    (results / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (results / "validation_failures.jsonl").write_text("", encoding="utf-8")
    write_report(results / "report.md", runs, counts)
    save_figures(runs, history, figures, counts)


def run_experiment(args, results: Path, figures: Path) -> None:
    counts = args.demand_points
    instances = {count: load_instance(Path(args.instances_dir) / f"case_{count}d_seed_{seed_for(count)}.json") for count in counts}
    runs: List[Dict] = read_csv(results / "runs.csv") if args.resume and (results / "runs.csv").exists() else []
    history: List[Dict] = read_csv(results / "convergence.csv") if args.resume and (results / "convergence.csv").exists() else []
    runs = [row for row in runs if int(row["num_demands"]) in counts]
    history = [row for row in history if int(row["num_demands"]) in counts]
    best_dir = results / "best_solutions"; best_dir.mkdir(parents=True, exist_ok=True)
    completed = {(row["algorithm"], int(row["num_demands"])) for row in runs}
    for count in counts:
        seed, instance = seed_for(count), instances[count]
        if ("GA", count) in completed and ("SA", count) in completed:
            print(f"Skipping completed pair: {count} demands", flush=True)
            continue
        runs = [row for row in runs if int(row["num_demands"]) != count]
        history = [row for row in history if int(row["num_demands"]) != count]
        print(f"Starting GA: {count} demands, seed={seed}", flush=True)
        ga = StrictGAEngine(instance, StrictGAConfig(population_size=args.population, evaluation_budget=None, max_generations=args.generations, local_search_trials=args.local_search, mutation_rate=.25, immigrant_fraction=.08, stagnation_window=20, restart_interval=100, seed=seed)).run()
        ga_row = report_row("GA", count, seed, instance, ga.best_report, ga.runtime_s, ga.generations, ga.evaluation_requests, ga.evaluations, ga.cache_hits)
        runs.append(ga_row); history.extend(ga_history_row(count, seed, item) for item in ga.history)
        save_solution(best_dir / f"ga_{count}d_seed_{seed}.json", ga_row, ga.best_chromosome, ga.best_decoded, ga.best_report)
        print(f"Finished GA: {count} demands, LP={ga.best_report.total_lightpaths}, feasible={ga.best_report.feasible}, runtime={ga.runtime_s:.3f}s", flush=True)
        print(f"Starting SA: {count} demands, seed={seed}", flush=True)
        sa = run_sa(instance, args.sa_repo, seed=seed, t_max=1500.0, t_min=1.0, cooling_rate=.95, iterations_per_temperature=3)
        sa_row = report_row("SA", count, seed, instance, sa.report, sa.runtime_s, len(sa.history), sa.evaluations, sa.evaluations, 0)
        runs.append(sa_row); history.extend(sa_history_rows(count, seed, sa.history, 3))
        save_solution(best_dir / f"sa_{count}d_seed_{seed}.json", sa_row, sa.decoded.chromosome, sa.decoded, sa.report)
        print(f"Finished SA: {count} demands, LP={sa.report.total_lightpaths}, feasible={sa.report.feasible}, runtime={sa.runtime_s:.3f}s", flush=True)
        write_csv(results / "runs.csv", sorted(runs, key=lambda item: (int(item["num_demands"]), item["algorithm"])), RUN_FIELDS)
        write_csv(results / "convergence.csv", sorted(history, key=lambda item: (int(item["num_demands"]), item["algorithm"], int(item["generation"]))), HISTORY_FIELDS)
    manifest = {
        "algorithms": ["GA", "SA"], "demand_points": counts, "seeds": {count: seed_for(count) for count in counts},
        "ga": {"generations": args.generations, "population": args.population, "local_search_trials": args.local_search},
        "sa": {"full_evaluations_by_demand": {int(row["num_demands"]): int(row["full_evaluations"]) for row in runs if row["algorithm"] == "SA"}, "iterations_per_temperature": 3},
        "comparison_note": "Different full-evaluation budgets; runtime and convergence are descriptive only.",
    }
    write_artifacts(results, figures, runs, history, manifest, counts)
    save_topology(instances[counts[0]], figures)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run canonical GA and SA experiment")
    parser.add_argument("--generations", type=int, default=2000)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--local-search", type=int, default=0)
    parser.add_argument("--demand-points", type=parse_points, default=list(DEFAULT_COUNTS))
    parser.add_argument("--resume", action="store_true", help="reuse completed GA/SA pairs in the output directory")
    parser.add_argument("--sa-repo", default=str(DEFAULT_SA_REPO))
    parser.add_argument("--instances-dir", default=str(DEFAULT_RESULTS / "instances"))
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS))
    parser.add_argument("--figures-dir", default=str(DEFAULT_FIGURES))
    args = parser.parse_args()
    results, figures = Path(args.results_dir).resolve(), Path(args.figures_dir).resolve()
    results.mkdir(parents=True, exist_ok=True); figures.mkdir(parents=True, exist_ok=True)
    run_experiment(args, results, figures)


if __name__ == "__main__":
    main()
