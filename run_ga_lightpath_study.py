"""Command-line entrypoint for the frozen 20--100 demand lightpath study."""

from __future__ import annotations

import argparse
from pathlib import Path

from lightpath_study import DEFAULT_SA_REPO, prepare_all, run_phase


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the new paired GA/SA lightpath study")
    parser.add_argument("--phase", choices=("prepare", "pilot", "validation", "all"), default="all")
    parser.add_argument("--study-dir", default="figures/ga_lightpath_study")
    parser.add_argument("--sa-repo", default=str(DEFAULT_SA_REPO))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--resume", action="store_true", help="Reuse only hash-compatible completed case artifacts")
    args = parser.parse_args()
    root = Path(args.study_dir).resolve()
    sa_repo = Path(args.sa_repo).resolve()
    prepare_all(root, sa_repo)
    if args.phase == "prepare":
        return
    if args.phase in {"pilot", "all"}:
        run_phase(root, sa_repo, "pilot", workers=args.workers, resume=args.resume)
    if args.phase in {"validation", "all"}:
        run_phase(root, sa_repo, "validation", workers=args.workers, resume=args.resume)


if __name__ == "__main__":
    main()
