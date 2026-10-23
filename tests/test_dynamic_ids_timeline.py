import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.ids import build_id_map, read_id_map, write_id_map
from dynamic.timeline import Timeline

from tests.dynamic_fixtures import mini_timeline, mini_topology, requires_real_dataset


class IdMapTests(unittest.TestCase):
    def test_integer_is_the_numeric_suffix(self):
        idmap = build_id_map(["ip_0", "ip_13", "ip_7"], ["opt_4", "opt_0"])
        self.assertEqual(13, idmap.ip("ip_13"))
        self.assertEqual(4, idmap.opt("opt_4"))
        self.assertEqual("ip_7", idmap.ip_name(7))
        self.assertEqual("opt_0", idmap.opt_name(0))

    def test_malformed_id_raises_instead_of_enumerating(self):
        # Falling back to row order would silently remap every node if the
        # dataset were regenerated, turning stored results into nonsense.
        with self.assertRaises(ValueError) as caught:
            build_id_map(["ip_0", "router-A"], ["opt_0"])
        self.assertIn("router-A", str(caught.exception))
        with self.assertRaises(ValueError):
            build_id_map(["ip_0"], ["optical_0"])

    def test_colliding_suffixes_raise(self):
        with self.assertRaises(ValueError):
            build_id_map(["ip_1", "ip_01"], ["opt_0"])

    def test_unknown_lookup_raises(self):
        idmap = build_id_map(["ip_0"], ["opt_0"])
        with self.assertRaises(KeyError):
            idmap.ip("ip_9")
        with self.assertRaises(KeyError):
            idmap.opt("opt_9")

    def test_digest_is_order_independent_and_content_sensitive(self):
        forward = build_id_map(["ip_0", "ip_1"], ["opt_0", "opt_1"])
        reverse = build_id_map(["ip_1", "ip_0"], ["opt_1", "opt_0"])
        self.assertEqual(forward.digest(), reverse.digest())
        other = build_id_map(["ip_0", "ip_2"], ["opt_0", "opt_1"])
        self.assertNotEqual(forward.digest(), other.digest())

    def test_csv_round_trip(self):
        original = mini_topology().idmap
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "id_map.csv"
            write_id_map(path, original)
            restored = read_id_map(path)
        self.assertEqual(original.ip_to_int, restored.ip_to_int)
        self.assertEqual(original.opt_to_int, restored.opt_to_int)
        self.assertEqual(original.digest(), restored.digest())


class TimelineTests(unittest.TestCase):
    def test_default_timeline_matches_the_generator(self):
        timeline = Timeline()
        self.assertEqual(12, timeline.num_slots)
        self.assertEqual(126.0, timeline.reopt_time(0))
        self.assertEqual(214.0, timeline.reopt_time(11))
        self.assertEqual((214.0, 222.0), timeline.window_bounds(11))
        self.assertEqual("s000", timeline.snapshot_id(0))
        self.assertEqual("s011", timeline.snapshot_id(11))

    def test_hours_span_the_full_observation(self):
        timeline = Timeline()
        self.assertAlmostEqual(0.0, timeline.to_hours(126.0))
        self.assertAlmostEqual(24.0, timeline.to_hours(222.0))
        self.assertAlmostEqual(2.0, timeline.to_hours(134.0))

    def test_slot_of_covers_every_instant_exactly_once(self):
        timeline = Timeline()
        for slot in range(timeline.num_slots):
            start, end = timeline.window_bounds(slot)
            self.assertEqual(slot, timeline.slot_of(start))
            self.assertEqual(slot, timeline.slot_of(end - 1e-9))
        with self.assertRaises(ValueError):
            timeline.slot_of(125.9)
        with self.assertRaises(ValueError):
            timeline.slot_of(222.0)

    def test_out_of_range_slot_raises(self):
        timeline = Timeline()
        with self.assertRaises(IndexError):
            timeline.reopt_time(12)
        with self.assertRaises(IndexError):
            timeline.snapshot_id(-1)

    def test_non_integral_window_raises(self):
        with self.assertRaises(ValueError):
            Timeline(warmup=0.0, horizon=10.0, window=3.0)
        with self.assertRaises(ValueError):
            Timeline(warmup=10.0, horizon=10.0, window=2.0)
        with self.assertRaises(ValueError):
            Timeline(warmup=0.0, horizon=10.0, window=0.0)

    def test_fixture_timeline_loads_from_json(self):
        timeline = mini_timeline()
        self.assertEqual(4, timeline.num_slots)
        self.assertEqual(10.0, timeline.reopt_time(0))
        self.assertEqual(22.0, timeline.reopt_time(3))

    @requires_real_dataset
    def test_snapshot_ids_match_the_generator_windows(self):
        import csv

        from tests.dynamic_fixtures import real_paths

        timeline = Timeline()
        with open(real_paths()["snapshot_windows"], encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(timeline.num_slots, len(rows))
        for slot, row in enumerate(rows):
            self.assertEqual(timeline.snapshot_id(slot), row["snapshot_id"])
            start, end = timeline.window_bounds(slot)
            self.assertAlmostEqual(start, float(row["window_start"]))
            self.assertAlmostEqual(end, float(row["window_end"]))


if __name__ == "__main__":
    unittest.main()
