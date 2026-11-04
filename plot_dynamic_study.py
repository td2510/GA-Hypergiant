"""Redraw every rolling-study figure from the raw CSVs.

    python plot_dynamic_study.py --study-dir figures/dynamic_study/pilot

Reads only ``raw_results/slots.csv`` and ``raw_results/runs.csv``, so figures
can be regenerated without re-running the study.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.metrics import read_csv
from dynamic.paths import dataset_available, load_dataset_paths
from dynamic.requests import load_requests
from dynamic.timeline import Timeline
from dynamic.topology import load_static_topology
from dynamic.plots import render_all

DEFAULT_STUDY_DIR = ROOT / "figures" / "dynamic_study"


def best_rho(run_rows) -> Optional[float]:
    """The GA run carrying the least traffic blocked per lightpath-hour.

    Used when no rho is named, so the single-run figures show the sweep's
    most informative cell rather than an arbitrary one.
    """
    candidates = [row for row in run_rows if row["method"] == "ga"]
    if not candidates:
        return None

    def score(row):
        try:
            blocked = float(row["blocked_gbps_hours"])
            hours = float(row["lightpath_hours"]) or 1.0
        except (TypeError, ValueError):
            return float("inf")
        return blocked / hours

    return float(min(candidates, key=score)["rho_ratio"])


def load_events(args):
    """Arrival and departure times in observation hours, or None.

    Only the event rail of the paper figure needs them, so a missing dataset
    simply drops that rail rather than failing the whole render.
    """
    if not dataset_available(args.dataset_root):
        return None
    paths = load_dataset_paths(args.dataset_root)
    topology = load_static_topology(paths)
    timeline = Timeline.from_json(args.timeline) if args.timeline else Timeline()
    stream = load_requests(paths["dynamic_requests"], topology.idmap)
    events = []
    for slot in range(timeline.num_slots):
        for event in stream.events_in(*timeline.window_bounds(slot)):
            events.append((timeline.to_hours(event.time), event.kind))
    return events


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rolling study figures")
    parser.add_argument("--study-dir", default=str(DEFAULT_STUDY_DIR))
    parser.add_argument(
        "--rho-ratio",
        type=float,
        default=None,
        help="which GA run the single-run figures use; default picks the best",
    )
    parser.add_argument("--y0-lightpaths", type=int, default=None)
    parser.add_argument("--dataset-root", default=None,
                        help="used only to draw the arrival/departure rail")
    parser.add_argument("--timeline", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    study = Path(args.study_dir)
    raw = study / "raw_results"
    slot_rows = read_csv(raw / "slots.csv")
    run_rows = read_csv(raw / "runs.csv")
    if not slot_rows:
        print(f"No slots.csv under {raw}; run run_dynamic_study.py first", flush=True)
        return 1

    y0 = args.y0_lightpaths
    if y0 is None:
        frozen = [row for row in slot_rows if row["method"] == "y0"]
        if frozen:
            y0 = int(float(frozen[0]["lightpaths"]))

    events = load_events(args)
    ratio = args.rho_ratio if args.rho_ratio is not None else best_rho(run_rows)
    written = render_all(
        slot_rows, run_rows, study, rho_ratio=ratio, y0_lightpaths=y0, events=events
    )
    for name in written:
        print(f"wrote {study / name}", flush=True)
    skipped = [
        name
        for name in (
            "dynamic_rho_sweep.png",
            "dynamic_safety_pareto.png",
        )
        if name not in written
    ]
    if skipped:
        print(
            f"skipped {', '.join(skipped)}: the study has a single value for "
            f"that parameter",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
