"""Regenerate the golden snapshot of GA search behaviour.

    python tests/generate_snapshots.py --write

The snapshot in ``tests/snapshots/strict_ga_golden.json`` records the full
search trajectory of four deterministic GA cases **and a digest of the engine's
RNG state**.  The digest is the sharp instrument: it breaks on any extra or
missing random draw, even when the final answer happens to come out the same.

Regenerate it only when you *intend* to change search behaviour.  Then diff the
result and confirm that exactly the fields you expected have moved — if
``rng_state_sha256`` or any ``history_*`` field changed without you meaning it
to, the refactor altered the search and is not the no-op it looked like.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.snapshot_utils import write_snapshot
from tests.strict_golden import capture_all as strict_ga_golden


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="required, so the snapshot is never overwritten by accident",
    )
    args = parser.parse_args()
    if not args.write:
        parser.error("Pass --write to regenerate the golden snapshot")

    write_snapshot("strict_ga_golden", strict_ga_golden())
    print("Wrote tests/snapshots/strict_ga_golden.json")


if __name__ == "__main__":
    main()
