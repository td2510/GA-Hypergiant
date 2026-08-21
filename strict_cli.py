"""Command-line entry point for one strict-MBB GA optimisation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from strict_eon import load_instance
from strict_ga import StrictGAConfig, StrictGAEngine


def main() -> None:
    parser = argparse.ArgumentParser(description="Strict-MBB GA optimisation on a schema-v2 instance")
    parser.add_argument("--input", required=True)
    parser.add_argument("--population", type=int, default=80)
    parser.add_argument("--eval-budget", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--results-dir", default="results")
    parser.add_argument("--figures-dir", default="figures")
    args = parser.parse_args()
    instance = load_instance(args.input)
    result = StrictGAEngine(instance, StrictGAConfig(population_size=args.population, evaluation_budget=args.eval_budget, seed=args.seed)).run()
    results = Path(args.results_dir); figures = Path(args.figures_dir)
    results.mkdir(parents=True, exist_ok=True); figures.mkdir(parents=True, exist_ok=True)
    payload = {
        "instance_hash": instance.instance_hash,
        "initial_state_hash": instance.initial_state_hash,
        "evaluations": result.evaluations,
        "generations": result.generations,
        "runtime_s": result.runtime_s,
        "report": result.best_report.as_dict(),
        "allocations": [{"ip_arc": a.ip_arc, "optical_path": a.optical_path, "slot": a.slot} for a in result.best_decoded.allocations],
    }
    (results / "strict_ga_result.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot([x.evaluations for x in result.history], [x.best_lightpaths for x in result.history], marker="o")
    ax.set(xlabel="Objective evaluations", ylabel="Best feasible lightpaths", title="Strict-MBB GA convergence")
    ax.grid(alpha=0.25); fig.tight_layout(); fig.savefig(figures / "ga_convergence.png", dpi=180); plt.close(fig)
    print(json.dumps(payload["report"], indent=2))


if __name__ == "__main__":
    main()
