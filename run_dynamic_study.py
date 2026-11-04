"""Rolling re-optimization study over the dynamic dataset.

Examples::

    python run_dynamic_study.py --slots 3 --eval-budget 800 \
        --study-dir figures/dynamic_study/pilot

    python run_dynamic_study.py --rho-ratios 0.05,0.10,0.15,0.20,0.30 \
        --safety-margins 0.10 --seeds 42,43,44 --resume

Results land under ``<study-dir>/raw_results``; ``plot_dynamic_study.py``
redraws every figure from those CSVs without re-running anything.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.ids import write_id_map
from dynamic.instance import materialize_y0, write_z0
from dynamic.metrics import (
    BLOCK_FIELDS,
    RUN_FIELDS,
    SLOT_FIELDS,
    check_conservation,
    write_csv,
)
from dynamic.paths import ENV_VAR, load_dataset_paths
from dynamic.peering import OpticalDistanceCache
from dynamic.requests import load_requests
from dynamic.study import (
    DEFAULT_METHODS, METHODS, SOLVERS, StudyInputs, run_id_for, run_method,
)
from dynamic.timeline import Timeline
from dynamic.topology import (
    DEFAULT_OPTICAL_K,
    DEFAULT_OPTICAL_STRETCH_MAX,
    load_static_topology,
)
from strict_rolling import ROLLING_IMPLEMENTATION_FILES, _implementation_hashes

DEFAULT_STUDY_DIR = ROOT / "figures" / "dynamic_study"


def parse_floats(value: str) -> List[float]:
    try:
        return [float(item) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def parse_ints(value: str) -> List[int]:
    try:
        return [int(item) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def parse_methods(value: str) -> List[str]:
    names = [item.strip() for item in value.split(",") if item.strip()]
    unknown = [name for name in names if name not in METHODS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"Unknown method(s) {unknown}; expected from {list(METHODS)}"
        )
    return names


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def task_fingerprint(args: argparse.Namespace, dataset_hash: str, idmap: str) -> Dict[str, Any]:
    return {
        "dataset_hash": dataset_hash,
        "id_map_digest": idmap,
        "optical_k": args.optical_k,
        "optical_stretch_max": args.optical_stretch_max,
        "population": args.population,
        "eval_budget": args.eval_budget,
        "generations": args.generations,
        "profile": args.profile,
        "reroute_delta": args.reroute_delta,
        "reconfiguration_gamma": args.reconfiguration_gamma,
        "warm_start": not args.no_warm_start,
        "infeasible_policy": args.infeasible_policy,
        "mbb_transceiver_check": not args.no_mbb_transceivers,
        "sa_repo": bool(args.sa_repo),
        "slots": args.slots,
        "implementation": _implementation_hashes(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rolling re-optimization study over the dynamic dataset"
    )
    parser.add_argument("--dataset-root", default=None, help=f"overrides ${ENV_VAR}")
    parser.add_argument("--study-dir", default=str(DEFAULT_STUDY_DIR))
    parser.add_argument("--timeline", default=None, help="timeline.json override")
    parser.add_argument("--methods", type=parse_methods, default=list(DEFAULT_METHODS))
    parser.add_argument("--rho-ratios", type=parse_floats, default=[0.15])
    parser.add_argument("--safety-margins", type=parse_floats, default=[0.0])
    parser.add_argument("--seeds", type=parse_ints, default=[42])
    parser.add_argument("--slots", type=int, default=None, help="use the first N slots")
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--eval-budget", type=int, default=8000)
    parser.add_argument("--generations", type=int, default=2000)
    parser.add_argument("--profile", default="complete")
    parser.add_argument("--reroute-delta", type=float, default=0.0)
    parser.add_argument("--reconfiguration-gamma", type=float, default=0.0)
    parser.add_argument("--optical-k", type=int, default=DEFAULT_OPTICAL_K)
    parser.add_argument(
        "--optical-stretch-max", type=float, default=DEFAULT_OPTICAL_STRETCH_MAX
    )
    parser.add_argument("--infeasible-policy", default="hold",
                        choices=("hold", "relax", "abort"))
    parser.add_argument("--no-warm-start", action="store_true")
    parser.add_argument(
        "--sa-repo",
        default=None,
        help="path to Cross-Layer-Optimization_Hung_HUST; required for --methods sa",
    )
    parser.add_argument(
        "--no-mbb-transceivers",
        action="store_true",
        help="drop the transceiver check during make-before-break, "
             "reproducing the paper, which constrains only spectrum there",
    )
    parser.add_argument("--resume", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    study = Path(args.study_dir)
    raw = study / "raw_results"
    tasks = raw / "tasks"
    tasks.mkdir(parents=True, exist_ok=True)

    paths = load_dataset_paths(args.dataset_root)
    topology = load_static_topology(
        paths, optical_k=args.optical_k, optical_stretch_max=args.optical_stretch_max
    )
    timeline = Timeline.from_json(args.timeline) if args.timeline else Timeline()
    stream = load_requests(paths["dynamic_requests"], topology.idmap)
    dataset_hash = paths.hash()
    idmap_digest = topology.idmap.digest()

    write_id_map(study / "z0" / "id_map.csv", topology.idmap)
    write_z0(study / "z0" / "z0_spectrum.csv", topology, materialize_y0(topology))

    fingerprint = task_fingerprint(args, dataset_hash, idmap_digest)
    atomic_json(
        study / "manifest" / "dynamic_manifest.json",
        {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "dataset_root": str(paths.root),
            "dataset_hash": dataset_hash,
            "dataset_files": paths.file_hashes(),
            "id_map_digest": idmap_digest,
            "timeline": timeline.as_dict(),
            "methods": args.methods,
            "rho_ratios": args.rho_ratios,
            "safety_margins": args.safety_margins,
            "seeds": args.seeds,
            "fingerprint": fingerprint,
            "implementation_files": list(ROLLING_IMPLEMENTATION_FILES),
        },
    )

    inputs = StudyInputs(
        topology=topology,
        cache=OpticalDistanceCache(topology),
        stream=stream,
        timeline=timeline,
        dataset_hash=dataset_hash,
    )

    if "sa" in args.methods and not args.sa_repo:
        raise ValueError("--methods sa needs --sa-repo")

    # One bootstrap for every solver.  Slot 0 brings the network up from y0
    # and is excluded from every aggregate; the SA additionally cannot start
    # from an infeasible state at all, so computing it once compares the two
    # re-optimizers rather than their ability to bootstrap.
    shared_bootstrap = None
    if "sa" in args.methods:
        print("computing the shared bootstrap slot", flush=True)
        seed_run = run_method(
            inputs,
            "ga",
            rho_ratio=args.rho_ratios[0],
            safety_margin=args.safety_margins[0],
            seed=args.seeds[0],
            population=args.population,
            eval_budget=args.eval_budget,
            max_generations=args.generations,
            profile=args.profile,
            mbb_transceiver_check=not args.no_mbb_transceivers,
            slot_count=1,
        )
        shared_bootstrap = seed_run.bootstrap_outcome
        print(
            f"  bootstrap: {shared_bootstrap.total_lightpaths} lightpaths, "
            f"feasible={shared_bootstrap.report.feasible}",
            flush=True,
        )

    slot_rows: List[Dict[str, Any]] = []
    block_rows: List[Dict[str, Any]] = []
    run_rows: List[Dict[str, Any]] = []

    for method in args.methods:
        # Only a solver responds to rho, the safety margin or the seed; a
        # baseline is deterministic, so running it once per combination would
        # waste most of the sweep.  The SA is stochastic like the GA and must
        # be swept the same way.
        swept = method in SOLVERS
        ratios = args.rho_ratios if swept else [args.rho_ratios[0]]
        margins = args.safety_margins if swept else [args.safety_margins[0]]
        seeds = args.seeds if swept else [args.seeds[0]]
        for ratio in ratios:
            for margin in margins:
                for seed in seeds:
                    identifier = run_id_for(method, ratio, margin, seed)
                    task_file = tasks / f"{identifier}.json"
                    if args.resume and task_file.is_file():
                        stored = json.loads(task_file.read_text(encoding="utf-8"))
                        if stored.get("fingerprint") != fingerprint:
                            raise ValueError(
                                f"Incompatible completed task {identifier}: the "
                                f"stored fingerprint differs from the current one. "
                                f"Delete {task_file} to recompute it."
                            )
                        print(f"resume: {identifier}", flush=True)
                        slot_rows.extend(stored["slot_rows"])
                        block_rows.extend(stored["block_rows"])
                        run_rows.append(stored["summary"])
                        continue

                    print(f"running: {identifier}", flush=True)

                    def progress(update: Dict[str, Any], name=identifier) -> None:
                        print(
                            f"  {name} slot {update['slot']:>2}: "
                            f"{update['status']} rho={update['rho']} "
                            f"LP={update['lightpaths']} "
                            f"feasible={update['feasible']} "
                            f"q+q-={update['reconfiguration_distance']} "
                            f"{update['runtime_s']:.1f}s",
                            flush=True,
                        )

                    run = run_method(
                        inputs,
                        method,
                        rho_ratio=ratio,
                        safety_margin=margin,
                        seed=seed,
                        population=args.population,
                        eval_budget=args.eval_budget,
                        max_generations=args.generations,
                        profile=args.profile,
                        reroute_delta=args.reroute_delta,
                        reconfiguration_gamma=args.reconfiguration_gamma,
                        warm_start=not args.no_warm_start,
                        infeasible_policy=args.infeasible_policy,
                        mbb_transceiver_check=not args.no_mbb_transceivers,
                        sa_repo=args.sa_repo,
                        bootstrap=shared_bootstrap,
                        slot_count=args.slots,
                        progress=progress if method in ("ga", "sa") else None,
                    )
                    atomic_json(
                        task_file,
                        {
                            "fingerprint": fingerprint,
                            "completed_utc": datetime.now(timezone.utc).isoformat(),
                            "slot_rows": run.slot_rows,
                            "block_rows": run.block_rows,
                            "summary": run.summary,
                        },
                    )
                    slot_rows.extend(run.slot_rows)
                    block_rows.extend(run.block_rows)
                    run_rows.append(run.summary)

    write_csv(raw / "slots.csv", slot_rows, SLOT_FIELDS)
    write_csv(raw / "blocks.csv", block_rows, BLOCK_FIELDS)
    write_csv(raw / "runs.csv", run_rows, RUN_FIELDS)

    failures = check_conservation(slot_rows)
    (raw / "validation_failures.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in failures),
        encoding="utf-8",
    )

    print(flush=True)
    print(f"{'run':>26} {'LP-h':>9} {'blocked%':>9} {'meanLP':>7} {'reconf':>7} {'held':>5}", flush=True)
    for row in run_rows:
        print(
            f"{row['run_id']:>26} {row['lightpath_hours']:>9.1f} "
            f"{row['blocking_rate_volume']:>8.1%} {row['mean_lightpaths']:>7.1f} "
            f"{row['total_reconfiguration']:>7} {row['slots_held']:>5}",
            flush=True,
        )
    if failures:
        print(f"\nCONSERVATION FAILURES: {len(failures)}", flush=True)
        return 1
    print(f"\nWrote {raw}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
