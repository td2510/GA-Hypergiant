"""Behaviour lock for the strict GA.

Regenerate deliberately with::

    python tests/generate_snapshots.py --write --only strict_ga_golden

and only when a change to the search behaviour is intended.  When the change is
meant to be behaviour preserving, this test failing means it is not.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.snapshot_utils import SNAPSHOT_DIR, assert_snapshot, normalize
from tests.strict_golden import CASES, capture_all, capture_case

import json


class StrictGAGoldenTests(unittest.TestCase):
    def test_golden_snapshot_matches(self):
        assert_snapshot(self, "strict_ga_golden", capture_all())

    def test_every_case_is_recorded(self):
        expected = {name for name, _, _, _ in CASES}
        stored = json.loads(
            (SNAPSHOT_DIR / "strict_ga_golden.json").read_text(encoding="utf-8")
        )
        self.assertEqual(expected, set(stored))

    def test_capture_is_deterministic_across_repeats(self):
        # A second capture in the same process must agree with the first.  This
        # catches module-level state leaking between runs, which a single
        # snapshot comparison would not.
        name, factory, profile, seed = CASES[1]
        first = normalize(capture_case(factory(), profile, seed))
        second = normalize(capture_case(factory(), profile, seed))
        self.assertEqual(first, second)

    def test_capture_does_not_touch_the_global_random_module(self):
        import random

        random.seed(1234)
        before = random.random()
        random.seed(1234)
        capture_case(CASES[0][1](), CASES[0][2], CASES[0][3])
        after = random.random()
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
