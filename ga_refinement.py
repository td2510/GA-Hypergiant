"""GA refinement experiments with immutable reuse of historical SA results."""

from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import pickle
from typing import Any, Dict, Iterable, List, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from strict_decoder import StrictValidator
from strict_eon import (
    DecodedSolution, LightpathAllocation, LightpathGene, StrictChromosome, StrictInstance,
    lightpath_lower_bound, load_instance,
)
from strict_ga import StrictGAConfig, StrictGAEngine, StrictGAResult


DEMANDS = (100, 120, 140, 160, 180, 200)
MAIN_BUDGET = 33_409
CORRECTED_BUDGET = 33_177
SA_NEIGHBORS = 33_176
PROFILES = ("reference", "budget_repair", "guided", "grouped", "resource_crossover", "complete")
IMPLEMENTATION_FILES = ("strict_ga.py", "strict_decoder.py", "strict_eon.py", "ga_refinement.py")

RUN_FIELDS = [
    "algorithm", "profile", "num_demands", "instance_seed", "algorithm_seed",
    "instance_hash", "initial_state_hash", "initial_lightpaths", "lightpaths", "feasible",
    "runtime_s", "generations", "evaluation_requests", "full_evaluations", "cache_hits",
    "cache_hit_rate", "surrogate_proposals", "reported_evaluations", "neighbor_evaluations",
    "candidate_evaluations", "accounting_basis", "lightpath_lower_bound", "gap_to_lower_bound",
    "optimality_certified", "evaluations_to_bound", "runtime_to_bound_s", "stop_reason",
    "budget_completed", "checkpoint_io_s", "reconfiguration_distance", "total_lightpaths",
    "energy_cost", "delay_cost", "flow_violations", "capacity_violations", "capacity_excess",
    "mapping_violations", "spectrum_violations", "mbb_spectrum_violations",
    "mbb_capacity_violations", "reconfiguration_violations", "added_lightpaths",
    "removed_lightpaths", "decode_failures", "violation_score",
]

HISTORY_FIELDS = [
    "algorithm", "profile", "num_demands", "instance_seed", "algorithm_seed", "generation",
    "evaluations", "evaluation_requests", "cache_hits", "best_lightpaths",
    "lightpath_lower_bound", "gap_to_lower_bound", "feasible_rate", "unique_ratio",
    "routing_diversity", "lightpath_diversity", "diversity", "mutation_rate",
    "stagnant_generations", "immigrants",
]

OPERATOR_FIELDS = [
    "profile", "num_demands", "algorithm_seed", "operator", "calls", "proposals",
    "surrogate_improving", "generated", "feasible", "best_improving",
]


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: Iterable[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def file_hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def implementation_hashes() -> Dict[str, str]:
    """Hash every module that determines strict GA evaluation semantics.

    These hashes are embedded in checkpoint fingerprints.  A checkpoint made
    by older or subsequently edited code is therefore rejected instead of
    silently being treated as a completed run of the current implementation.
    """
    root = Path(__file__).resolve().parent
    return {name: file_hash(root / name) for name in IMPLEMENTATION_FILES}


def atomic_pickle(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(temporary, path)


def fingerprint(instance: StrictInstance, profile: str, seed: int, budget: int,
                population: int, generations: int, checkpoints: Sequence[int]) -> str:
    payload = {
        "instance_hash": instance.instance_hash,
        "initial_state_hash": instance.initial_state_hash,
        "profile": profile,
        "seed": seed,
        "budget": budget,
        "population": population,
        "generations": generations,
        "checkpoints": list(checkpoints),
        "engine_version": 3,
        "implementation_hashes": implementation_hashes(),
    }
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def decoded_from_payload(payload: Dict[str, Any]) -> DecodedSolution:
    chromosome = StrictChromosome(
        [int(value) for value in payload["routing_genes"]],
        [LightpathGene(int(g["ip_arc"]), int(g["optical_path"]),
                       None if g.get("slot_hint") is None else int(g["slot_hint"]))
         for g in payload["lightpath_genes"]],
    )
    allocations = [LightpathAllocation(int(a["ip_arc"]), int(a["optical_path"]), int(a["slot"]))
                   for a in payload["allocations"]]
    return DecodedSolution(chromosome, allocations, int(payload["constraint_report"].get("decode_failures", 0)))


def validate_sa_sources(source: Path, instances: Dict[int, StrictInstance]) -> tuple[Dict[int, Dict[str, str]], Dict[int, Dict[str, Any]], Dict[str, str]]:
    rows = [row for row in read_csv(source / "runs.csv")
            if row["algorithm"] == "SA" and int(row["num_demands"]) in instances]
    by_count = {int(row["num_demands"]): row for row in rows}
    if set(by_count) != set(instances):
        raise ValueError(f"SA source must contain exactly {sorted(instances)}; found {sorted(by_count)}")
    payloads: Dict[int, Dict[str, Any]] = {}
    hashes = {
        str((source / "runs.csv").resolve()): file_hash(source / "runs.csv"),
        str((source / "benchmark_manifest.json").resolve()): file_hash(source / "benchmark_manifest.json"),
    }
    for count, instance in instances.items():
        row = by_count[count]
        seed = 1000 * count + 42
        if row["instance_hash"] != instance.instance_hash or row["initial_state_hash"] != instance.initial_state_hash:
            raise ValueError(f"SA hash mismatch for {count} demands")
        if int(row["seed"]) != seed:
            raise ValueError(f"SA seed mismatch for {count} demands")
        solution = source / "best_solutions" / f"sa_{count}d_seed_{seed}.json"
        payload = json.loads(solution.read_text(encoding="utf-8"))
        report = StrictValidator(instance).evaluate(decoded_from_payload(payload))
        if not report.feasible or report.total_lightpaths != int(row["lightpaths"]):
            raise ValueError(f"Stored SA solution failed strict validation for {count} demands")
        payloads[count] = payload
        hashes[str(solution.resolve())] = file_hash(solution)
    return by_count, payloads, hashes


def result_row(result: StrictGAResult, instance: StrictInstance, count: int, seed: int,
               profile: str, snapshot: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if snapshot is None:
        report = result.best_report
        runtime = result.runtime_s
        evaluations = result.evaluations
        requests = result.evaluation_requests
        cache_hits = result.cache_hits
        surrogate = result.surrogate_proposals
        gap = result.gap_to_lower_bound
        certified = result.optimality_certified
    else:
        report = snapshot["report"]
        runtime = snapshot["runtime_s"]
        evaluations = snapshot["evaluation"]
        requests = snapshot["evaluation_requests"]
        cache_hits = snapshot["cache_hits"]
        surrogate = snapshot["surrogate_proposals"]
        gap = snapshot["gap_to_lower_bound"]
        certified = snapshot["optimality_certified"]
    details = report.as_dict()
    generation = sum(1 for item in result.history if item.evaluations <= evaluations)
    return {
        "algorithm": "GA", "profile": profile, "num_demands": count,
        "instance_seed": 1000 * count + 42, "algorithm_seed": seed,
        "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
        "initial_lightpaths": len(instance.baseline.lightpaths), "lightpaths": report.total_lightpaths,
        "feasible": report.feasible, "runtime_s": f"{runtime:.6f}", "generations": generation,
        "evaluation_requests": requests, "full_evaluations": evaluations, "cache_hits": cache_hits,
        "cache_hit_rate": f"{cache_hits / max(1, requests):.8f}", "surrogate_proposals": surrogate,
        "reported_evaluations": evaluations, "neighbor_evaluations": "",
        "candidate_evaluations": evaluations, "accounting_basis": "instrumented_unique_decode_validate",
        "lightpath_lower_bound": result.lightpath_lower_bound, "gap_to_lower_bound": gap,
        "optimality_certified": certified, "evaluations_to_bound": result.evaluations_to_bound or "",
        "runtime_to_bound_s": "" if result.runtime_to_bound_s is None else f"{result.runtime_to_bound_s:.6f}",
        "stop_reason": result.stop_reason if snapshot is None else "checkpoint",
        "budget_completed": result.budget_completed if snapshot is None else True,
        "checkpoint_io_s": f"{result.checkpoint_io_s:.6f}",
        **details,
    }


def sa_row(source: Dict[str, str], instance: StrictInstance) -> Dict[str, Any]:
    # Shared with the engine: recomputing the formula here let GA and SA rows
    # in one runs.csv carry different bounds for the same instance.
    lower, _ = lightpath_lower_bound(instance)
    lightpaths = int(source["lightpaths"])
    row: Dict[str, Any] = {field: source.get(field, "") for field in RUN_FIELDS}
    row.update({
        "algorithm": "SA", "profile": "historical", "instance_seed": int(source["seed"]),
        "algorithm_seed": int(source["seed"]), "reported_evaluations": int(source["full_evaluations"]),
        "neighbor_evaluations": SA_NEIGHBORS, "candidate_evaluations": CORRECTED_BUDGET,
        "accounting_basis": "reconstructed_from_schedule", "lightpath_lower_bound": lower,
        "gap_to_lower_bound": lightpaths - lower,
        "optimality_certified": str(source["feasible"]).lower() == "true" and lightpaths == lower,
        "evaluations_to_bound": "", "runtime_to_bound_s": "", "stop_reason": "historical_complete",
        "budget_completed": True, "checkpoint_io_s": "", "surrogate_proposals": "",
    })
    return row


def history_rows(result: StrictGAResult, count: int, instance_seed: int, algorithm_seed: int,
                 profile: str) -> List[Dict[str, Any]]:
    rows = []
    for item in result.history:
        data = asdict(item)
        rows.append({
            "algorithm": "GA", "profile": profile, "num_demands": count,
            "instance_seed": instance_seed, "algorithm_seed": algorithm_seed,
            **{field: data.get(field, "") for field in HISTORY_FIELDS
               if field not in {"algorithm", "profile", "num_demands", "instance_seed", "algorithm_seed"}},
        })
    return rows


def save_solution(path: Path, row: Dict[str, Any], chromosome: StrictChromosome,
                  decoded: DecodedSolution, report: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "run": row,
        "routing_genes": chromosome.routing_genes,
        "lightpath_genes": [asdict(gene) for gene in chromosome.lightpaths],
        "allocations": [asdict(allocation) for allocation in decoded.allocations],
        "constraint_report": report.as_dict(),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def run_one(instance: StrictInstance, count: int, algorithm_seed: int, profile: str,
            budget: int, population: int, generations: int, stop_on_bound: bool,
            checkpoints: Sequence[int], checkpoint_dir: Path, resume: bool) -> StrictGAResult:
    run_fingerprint = fingerprint(instance, profile, algorithm_seed, budget, population, generations, checkpoints)
    progress = checkpoint_dir / f"ga_{profile}_{count}d_seed_{algorithm_seed}.pkl"
    completed = checkpoint_dir / f"ga_{profile}_{count}d_seed_{algorithm_seed}.complete.pkl"
    if resume and completed.exists():
        payload = pickle.loads(completed.read_bytes())
        if payload.get("fingerprint") != run_fingerprint:
            raise ValueError(f"Incompatible completed checkpoint: {completed}")
        return payload["result"]

    def save_progress(state: Dict[str, Any]) -> None:
        atomic_pickle(progress, {"fingerprint": run_fingerprint, "state": state})

    config = StrictGAConfig(
        population_size=population, evaluation_budget=budget, max_generations=generations,
        crossover_rate=0.85, mutation_rate=0.25, elite_ratio=0.10, tournament_size=3,
        local_search_trials=0, immigrant_fraction=0.08, stagnation_window=20,
        restart_interval=100, seed=algorithm_seed, profile=profile,
        stop_on_bound=stop_on_bound, checkpoint_evaluations=tuple(checkpoints),
        checkpoint_interval=50, checkpoint_callback=save_progress,
    )
    state = None
    if resume and progress.exists():
        payload = pickle.loads(progress.read_bytes())
        if payload.get("fingerprint") != run_fingerprint:
            raise ValueError(f"Incompatible progress checkpoint: {progress}")
        state = payload["state"]
    result = StrictGAEngine(instance, config).run(state)
    atomic_pickle(completed, {
        "fingerprint": run_fingerprint,
        "implementation_hashes": implementation_hashes(),
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "result": result,
    })
    return result


def plot_pair(rows: List[Dict[str, Any]], counts: Sequence[int], target: Path,
              title_suffix: str, historical_runtime: bool = True) -> None:
    target.mkdir(parents=True, exist_ok=True)
    by_key = {(str(row["algorithm"]), int(row["num_demands"])): row for row in rows}
    colors = {"GA": "#2563eb", "SA": "#dc2626"}
    markers = {"GA": "o", "SA": "s"}
    for filename, field, ylabel, log_y in (
        ("comparison_lightpaths.png", "lightpaths", "Lightpaths", False),
        ("comparison_runtime.png", "runtime_s", "Runtime (seconds, log scale)", True),
    ):
        fig, ax = plt.subplots(figsize=(8.4, 4.9))
        for algorithm in ("GA", "SA"):
            values = [float(by_key[(algorithm, count)][field]) for count in counts]
            ax.plot(counts, values, color=colors[algorithm], marker=markers[algorithm],
                    linewidth=2.2, markersize=6, label=algorithm)
            for count, value in zip(counts, values):
                if field == "lightpaths":
                    offset, va, label = ((0, -11), "top", f"{value:.0f}") if algorithm == "GA" else ((0, 8), "bottom", f"{value:.0f}")
                else:
                    offset, va, label = (0, 7), "bottom", f"{value:.1f}"
                ax.annotate(label, (count, value), xytext=offset, textcoords="offset points",
                            ha="center", va=va, fontsize=8, color=colors[algorithm])
        title = ("Lightpath comparison" if field == "lightpaths" else "Runtime comparison") + title_suffix
        if field == "runtime_s" and historical_runtime:
            title += "\n(SA runtime imported from the historical run)"
        ax.set(title=title, xlabel="Number of demands", ylabel=ylabel, xticks=counts)
        if log_y:
            ax.set_yscale("log")
        ax.margins(y=0.14 if log_y else 0.08)
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(target / filename, dpi=180)
        plt.close(fig)


def plot_ga_diagnostics(history: List[Dict[str, Any]], operator_rows: List[Dict[str, Any]],
                        counts: Sequence[int], figures: Path) -> None:
    palette = plt.cm.viridis([index / max(1, len(counts) - 1) for index in range(len(counts))])
    for filename, field, title, ylabel in (
        ("ga_convergence.png", "best_lightpaths", "GA convergence", "Best feasible lightpaths"),
        ("ga_gap_to_bound.png", "gap_to_lower_bound", "GA gap to certified lower bound", "Lightpath gap"),
        ("ga_diversity.png", "diversity", "GA population diversity", "Combined diversity"),
    ):
        fig, ax = plt.subplots(figsize=(8.4, 4.9))
        for count, color in zip(counts, palette):
            selected = [row for row in history if int(row["num_demands"]) == count]
            xs = [int(row["evaluations"]) for row in selected]
            ys = [float(row[field]) for row in selected if row[field] not in ("", None)]
            xs = xs[:len(ys)]
            draw = ax.step if field != "diversity" else ax.plot
            draw(xs, ys, where="post", color=color, label=f"{count} demands") if field != "diversity" else draw(xs, ys, color=color, label=f"{count} demands")
        ax.set(title=title, xlabel="Full evaluations", ylabel=ylabel)
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(figures / filename, dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.4, 4.9))
    operators = sorted({row["operator"] for row in operator_rows})
    for operator in operators:
        values = []
        for count in counts:
            row = next(item for item in operator_rows if int(item["num_demands"]) == count and item["operator"] == operator)
            calls = int(row["calls"])
            values.append(int(row["surrogate_improving"]) / max(1, calls))
        ax.plot(counts, values, marker="o", label=operator)
    ax.set(title="Operator surrogate-improvement rate", xlabel="Number of demands",
           ylabel="Improving calls / calls", xticks=counts, ylim=(-0.02, 1.02))
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(figures / "operator_effectiveness.png", dpi=180)
    plt.close(fig)


def write_report(path: Path, final_rows: List[Dict[str, Any]], checkpoint_rows: List[Dict[str, Any]],
                 counts: Sequence[int]) -> None:
    final = {(row["algorithm"], int(row["num_demands"])): row for row in final_rows}
    early = {(row["algorithm"], int(row["num_demands"])): row for row in checkpoint_rows}
    lines = [
        "# Báo cáo GA refinement", "",
        "GA được chạy lại; SA được nhập từ kết quả lịch sử đã hash và strict-validate.", "",
        "| Demand | LB | GA@33177 | GA@33409 | SA | Eval GA đạt LB | Runtime GA (s) | Runtime SA lịch sử (s) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for count in counts:
        ga = final[("GA", count)]
        sa = final[("SA", count)]
        ga_early = early[("GA", count)]
        lines.append(
            f"| {count} | {ga['lightpath_lower_bound']} | {ga_early['lightpaths']} | {ga['lightpaths']} | "
            f"{sa['lightpaths']} | {ga['evaluations_to_bound'] or '—'} | {float(ga['runtime_s']):.3f} | {float(sa['runtime_s']):.3f} |"
        )
    lines.extend([
        "", "## Diễn giải", "",
        "Với rho=50, cận dưới là L(z0)-50. Khi GA feasible và đạt cận này, số lightpath đã tối ưu theo constraint hiện tại; operator mới được đánh giá thêm bằng evaluations cần để đạt cận.",
        "",
        "SA lịch sử ghi 33.409 evaluations theo công thức cũ. Lịch nhiệt thực tế tương ứng 33.176 neighbor evaluations và 33.177 candidate evaluations nếu tính thêm trạng thái khởi tạo.",
        "",
        "Runtime SA và GA được đo ở hai đợt chạy khác nhau. Biểu đồ runtime trình bày số đo thực tế, không được dùng như benchmark tốc độ trên tải máy đồng nhất.",
    ])
    ablation_path = path.parent / "ablation" / "summary.csv"
    if ablation_path.exists():
        ablation_rows = read_csv(ablation_path)
        aggregate: Dict[str, Dict[str, float]] = {}
        for row in ablation_rows:
            profile = row["profile"]
            item = aggregate.setdefault(profile, {"runs": 0.0, "hits": 0.0, "eval_sum": 0.0, "eval_runs": 0.0})
            runs = float(row["runs"])
            hit_rate = float(row["bound_hit_rate"])
            hit_count = runs * hit_rate
            item["runs"] += runs
            item["hits"] += hit_count
            if row["mean_evaluations_to_bound"]:
                item["eval_sum"] += hit_count * float(row["mean_evaluations_to_bound"])
                item["eval_runs"] += hit_count
        lines.extend([
            "", "## Kết quả ablation (3 instance × 3 seed; tối đa 10.000 full evaluations)", "",
            "| Profile | Đạt cận | Mean full evaluations đến cận |",
            "|---|---:|---:|",
        ])
        for profile in PROFILES:
            item = aggregate[profile]
            mean_evaluations = item["eval_sum"] / item["eval_runs"] if item["eval_runs"] else float("nan")
            lines.append(f"| {profile} | {item['hits']:.0f}/{item['runs']:.0f} | {mean_evaluations:.1f} |")
        lines.extend([
            "",
            "Repair theo ngân sách nâng tỷ lệ đạt cận từ 8/9 lên 9/9. Guided và grouped giảm mạnh evaluations đến cận. Resource crossover có trung bình thấp nhất (186,6), còn profile complete đạt cận 9/9 với 207,8 evaluations trung bình. Vì vậy kết quả này chứng minh lợi ích theo bộ thử giới hạn, nhưng không chứng minh complete nhanh hơn resource_crossover trên mọi instance.",
        ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_main_experiment(*, instances_dir: Path, sa_source: Path, results: Path, figures: Path,
                        counts: Sequence[int] = DEMANDS, profile: str = "complete",
                        population: int = 20, generations: int = 10_000,
                        budget: int = MAIN_BUDGET, checkpoints: Sequence[int] = (CORRECTED_BUDGET, MAIN_BUDGET),
                        resume: bool = False) -> None:
    started_at_utc = datetime.now(timezone.utc).isoformat()
    instances = {count: load_instance(instances_dir / f"case_{count}d_seed_{1000 * count + 42}.json") for count in counts}
    sa_rows, sa_payloads, source_hashes = validate_sa_sources(sa_source, instances)
    for count, instance in instances.items():
        instance_path = instances_dir / f"case_{count}d_seed_{1000 * count + 42}.json"
        source_hashes[str(instance_path.resolve())] = file_hash(instance_path)

    checkpoint_dir = results / "checkpoints"
    all_history: List[Dict[str, Any]] = []
    operator_rows: List[Dict[str, Any]] = []
    final_rows: List[Dict[str, Any]] = []
    early_rows: List[Dict[str, Any]] = []
    early_budget = min(checkpoints)
    final_dir = results / f"budget_{budget}"
    early_dir = results / f"budget_{early_budget}"

    for count in counts:
        algorithm_seed = 1000 * count + 42
        print(f"Starting GA refinement: {count} demands, seed={algorithm_seed}", flush=True)
        result = run_one(instances[count], count, algorithm_seed, profile, budget, population,
                         generations, False, checkpoints, checkpoint_dir, resume)
        if early_budget not in result.snapshots:
            raise RuntimeError(f"GA did not reach checkpoint {early_budget} for {count} demands")
        final_ga = result_row(result, instances[count], count, algorithm_seed, profile)
        early_ga = result_row(result, instances[count], count, algorithm_seed, profile,
                              result.snapshots[early_budget])
        historical_sa = sa_row(sa_rows[count], instances[count])
        final_rows.extend([final_ga, historical_sa])
        early_rows.extend([early_ga, historical_sa])
        all_history.extend(history_rows(result, count, algorithm_seed, algorithm_seed, profile))
        for operator, stats in result.operator_stats.items():
            operator_rows.append({"profile": profile, "num_demands": count,
                                  "algorithm_seed": algorithm_seed, "operator": operator, **stats})
        final_snapshot = result.snapshots.get(budget)
        save_solution(final_dir / "best_solutions" / f"ga_{count}d_seed_{algorithm_seed}.json",
                      final_ga, result.best_chromosome, result.best_decoded, result.best_report)
        early_snapshot = result.snapshots[early_budget]
        save_solution(early_dir / "best_solutions" / f"ga_{count}d_seed_{algorithm_seed}.json",
                      early_ga, early_snapshot["chromosome"], early_snapshot["decoded"], early_snapshot["report"])
        for directory, row in ((final_dir, historical_sa), (early_dir, historical_sa)):
            payload = dict(sa_payloads[count])
            payload["run"] = row
            target = directory / "best_solutions" / f"sa_{count}d_seed_{algorithm_seed}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Finished GA refinement: {count} demands, LP={final_ga['lightpaths']}, "
              f"eval_to_bound={final_ga['evaluations_to_bound']}", flush=True)

    final_rows.sort(key=lambda row: (int(row["num_demands"]), row["algorithm"]))
    early_rows.sort(key=lambda row: (int(row["num_demands"]), row["algorithm"]))
    all_history.sort(key=lambda row: (int(row["num_demands"]), int(row["generation"])))
    write_csv(final_dir / "runs.csv", final_rows, RUN_FIELDS)
    write_csv(early_dir / "runs.csv", early_rows, RUN_FIELDS)
    write_csv(results / "convergence.csv", all_history, HISTORY_FIELDS)
    write_csv(results / "operator_stats.csv", operator_rows, OPERATOR_FIELDS)
    (results / "source_hashes.json").write_text(json.dumps(source_hashes, indent=2), encoding="utf-8")
    (results / "validation_failures.jsonl").write_text("", encoding="utf-8")
    manifest = {
        "run_started_at_utc": started_at_utc,
        "run_finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "implementation_hashes": implementation_hashes(),
        "profile": profile, "demand_points": list(counts), "population": population,
        "max_generations": generations, "ga_budget": budget,
        "ga_checkpoints": list(checkpoints), "stop_on_bound": False,
        "sa_source": str(sa_source.resolve()), "sa_reported_evaluations": MAIN_BUDGET,
        "sa_neighbor_evaluations": SA_NEIGHBORS, "sa_candidate_evaluations": CORRECTED_BUDGET,
        "runtime_note": "SA runtime is historical and was measured in a separate execution.",
    }
    (results / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    plot_pair(final_rows, counts, figures, f" (GA {budget:,}; SA historical)")
    early_figures = figures / f"budget_{early_budget}"
    plot_pair(early_rows, counts, early_figures, f" ({early_budget:,} candidate evaluations)")
    plot_ga_diagnostics(all_history, operator_rows, counts, figures)
    write_report(figures / "report.md", final_rows, early_rows, counts)
