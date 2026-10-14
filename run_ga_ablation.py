"""Run the bounded GA refinement ablation study."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import pickle
from statistics import mean
from typing import Any, Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ga_refinement import OPERATOR_FIELDS, PROFILES, implementation_hashes, result_row, run_one, write_csv
from strict_eon import load_instance


ROOT = Path(__file__).resolve().parent
COUNTS = (100, 120, 200)
RUN_FIELDS = [
    "profile", "num_demands", "instance_seed", "algorithm_seed", "instance_hash",
    "initial_state_hash", "lightpaths", "lightpath_lower_bound", "gap_to_lower_bound",
    "feasible", "optimality_certified", "evaluations_to_bound", "runtime_to_bound_s",
    "full_evaluations", "evaluation_requests", "cache_hits", "surrogate_proposals",
    "runtime_s", "generations", "stop_reason", "budget_completed",
]


def read_existing(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run cumulative GA refinement ablations")
    parser.add_argument("--instances-dir", default=str(ROOT / "results" / "instances"))
    parser.add_argument("--output-dir", default=str(ROOT / "figures" / "ga_refinement" / "ablation"))
    parser.add_argument("--budget", type=int, default=10_000)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--generations", type=int, default=10_000)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    instances_dir = Path(args.instances_dir).resolve()
    rows_path = output / "runs.csv"
    rows: List[Dict[str, Any]] = read_existing(rows_path) if args.resume else []
    completed = {(row["profile"], int(row["num_demands"]), int(row["algorithm_seed"])) for row in rows}
    operator_rows: List[Dict[str, Any]] = []
    checkpoint_dir = output / "checkpoints"

    for profile in PROFILES:
        for count in COUNTS:
            instance_seed = 1000 * count + 42
            instance = load_instance(instances_dir / f"case_{count}d_seed_{instance_seed}.json")
            for offset in range(3):
                algorithm_seed = instance_seed + offset
                key = (profile, count, algorithm_seed)
                if key in completed:
                    print(f"Skipping ablation {profile}, {count} demands, seed={algorithm_seed}", flush=True)
                    continue
                print(f"Starting ablation {profile}, {count} demands, seed={algorithm_seed}", flush=True)
                result = run_one(instance, count, algorithm_seed, profile, args.budget,
                                 args.population, args.generations, True, (), checkpoint_dir, args.resume)
                full = result_row(result, instance, count, algorithm_seed, profile)
                row = {field: full.get(field, "") for field in RUN_FIELDS}
                rows.append(row)
                for operator, stats in result.operator_stats.items():
                    operator_rows.append({"profile": profile, "num_demands": count,
                                          "algorithm_seed": algorithm_seed, "operator": operator, **stats})
                rows.sort(key=lambda item: (PROFILES.index(item["profile"]), int(item["num_demands"]), int(item["algorithm_seed"])))
                write_csv(rows_path, rows, RUN_FIELDS)
                print(f"Finished ablation {profile}, {count} demands: LP={row['lightpaths']}, "
                      f"eval_to_bound={row['evaluations_to_bound'] or 'not reached'}", flush=True)

    # Recover operator telemetry through run_one so the same implementation
    # fingerprint check is enforced for resumed and newly completed rows.
    operator_rows = []
    completed_at_utc: List[str] = []
    for profile in PROFILES:
        for count in COUNTS:
            instance_seed = 1000 * count + 42
            instance = load_instance(instances_dir / f"case_{count}d_seed_{instance_seed}.json")
            for offset in range(3):
                algorithm_seed = instance_seed + offset
                result = run_one(instance, count, algorithm_seed, profile, args.budget,
                                 args.population, args.generations, True, (), checkpoint_dir, True)
                completed_file = checkpoint_dir / f"ga_{profile}_{count}d_seed_{algorithm_seed}.complete.pkl"
                completed_payload = pickle.loads(completed_file.read_bytes())
                if completed_payload.get("completed_at_utc"):
                    completed_at_utc.append(completed_payload["completed_at_utc"])
                for operator, stats in result.operator_stats.items():
                    operator_rows.append({"profile": profile, "num_demands": count,
                                          "algorithm_seed": algorithm_seed, "operator": operator, **stats})
    write_csv(output / "operator_stats.csv", operator_rows, OPERATOR_FIELDS)

    summary: List[Dict[str, Any]] = []
    for profile in PROFILES:
        for count in COUNTS:
            selected = [row for row in rows if row["profile"] == profile and int(row["num_demands"]) == count]
            hits = [row for row in selected if str(row["optimality_certified"]).lower() == "true"]
            summary.append({
                "profile": profile, "num_demands": count, "runs": len(selected),
                "bound_hit_rate": len(hits) / max(1, len(selected)),
                "mean_evaluations_to_bound": "" if not hits else f"{mean(int(row['evaluations_to_bound']) for row in hits):.3f}",
                "mean_lightpaths": f"{mean(int(row['lightpaths']) for row in selected):.3f}",
                "feasibility_rate": sum(str(row["feasible"]).lower() == "true" for row in selected) / max(1, len(selected)),
            })
    write_csv(output / "summary.csv", summary,
              ["profile", "num_demands", "runs", "bound_hit_rate", "mean_evaluations_to_bound",
               "mean_lightpaths", "feasibility_rate"])

    x = list(range(len(PROFILES)))
    for filename, field, title, ylabel in (
        ("bound_hit_rate.png", "bound_hit_rate", "Ablation: certified-bound hit rate", "Hit rate"),
        ("evaluations_to_bound.png", "mean_evaluations_to_bound", "Ablation: evaluations to certified bound", "Mean full evaluations"),
    ):
        fig, ax = plt.subplots(figsize=(9.2, 5.0))
        markers = ("o", "s", "^")
        offsets = (-0.055, 0.0, 0.055)
        for series_index, count in enumerate(COUNTS):
            selected = [row for row in summary if int(row["num_demands"]) == count]
            values = [float(row[field]) if row[field] != "" else float("nan") for row in selected]
            display_x = [position + offsets[series_index] for position in x]
            ax.plot(display_x, values, marker=markers[series_index], linewidth=2,
                    markersize=6, label=f"{count} demands")
        ax.set(title=title, xlabel="Cumulative GA profile", ylabel=ylabel, xticks=x,
               xticklabels=PROFILES)
        ax.tick_params(axis="x", rotation=20)
        if field == "bound_hit_rate":
            ax.set_ylim(-0.02, 1.02)
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(output / filename, dpi=180)
        plt.close(fig)

    aggregate = []
    for profile in PROFILES:
        selected = [row for row in rows if row["profile"] == profile]
        hits = [row for row in selected if str(row["optimality_certified"]).lower() == "true"]
        aggregate.append((profile, len(hits), len(selected),
                          mean(int(row["evaluations_to_bound"]) for row in hits) if hits else None))
    lines = ["# GA refinement ablation", "",
             "Mỗi profile dùng 3 instance × 3 algorithm seed, tối đa 10.000 full evaluations và dừng khi đạt cận.", "",
             "| Profile | Đạt cận | Tổng run | Mean evaluations tới cận |",
             "|---|---:|---:|---:|"]
    for profile, hits, total, evaluations in aggregate:
        lines.append(f"| {profile} | {hits} | {total} | {'—' if evaluations is None else f'{evaluations:.1f}'} |")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    manifest = {
        "first_run_completed_at_utc": min(completed_at_utc) if completed_at_utc else None,
        "last_run_completed_at_utc": max(completed_at_utc) if completed_at_utc else None,
        "artifacts_generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "implementation_hashes": implementation_hashes(),
        "profiles": list(PROFILES), "instances": list(COUNTS), "algorithm_seed_offsets": [0, 1, 2],
        "budget": args.budget, "population": args.population, "stop_on_bound": True,
    }
    (output / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
