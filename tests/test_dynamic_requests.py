import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.requests import ARRIVAL, DEPARTURE, RequestRecord, RequestStream, load_requests
from dynamic.timeline import Timeline

from tests.dynamic_fixtures import (
    mini_stream,
    mini_timeline,
    mini_topology,
    real_paths,
    requires_real_dataset,
)

# Verified directly against all_dynamic_requests.csv: (active, offered Gbps).
REAL_ACTIVE = [
    (374, 5353),
    (371, 5403),
    (371, 5397),
    (392, 5673),
    (390, 5701),
    (398, 5694),
    (392, 5575),
    (401, 5650),
    (410, 5815),
    (406, 5865),
    (405, 5776),
    (412, 5810),
]


class RequestStreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.stream = mini_stream(cls.topology)
        cls.timeline = mini_timeline()

    def test_active_at_agrees_with_a_brute_force_scan(self):
        rng = random.Random(7)
        for _ in range(200):
            t = rng.uniform(-1.0, 32.0)
            expected = {
                record.request_id
                for record in self.stream
                if record.arrival_time <= t < record.end_time
            }
            actual = {record.request_id for record in self.stream.active_at(t)}
            self.assertEqual(expected, actual, f"t={t}")

    def test_active_window_is_half_open(self):
        record = self.stream.records[0]
        ids_at_arrival = {r.request_id for r in self.stream.active_at(record.arrival_time)}
        ids_at_end = {r.request_id for r in self.stream.active_at(record.end_time)}
        self.assertIn(record.request_id, ids_at_arrival)
        self.assertNotIn(record.request_id, ids_at_end)

    def test_scope_selects_the_right_candidate_path_family(self):
        for record in self.stream:
            if record.is_hypergiant:
                self.assertEqual(record.hypergiant_id, record.scope)
            else:
                self.assertEqual("BG", record.scope)

    def test_every_event_lands_in_exactly_one_window(self):
        timeline = self.timeline
        arrivals, departures = [], []
        for slot in range(timeline.num_slots):
            for event in self.stream.events_in(*timeline.window_bounds(slot)):
                (arrivals if event.kind == ARRIVAL else departures).append(
                    event.record.request_id
                )
        self.assertEqual(len(arrivals), len(set(arrivals)), "arrival replayed twice")
        self.assertEqual(len(departures), len(set(departures)), "departure replayed twice")

        start, end = timeline.warmup, timeline.horizon
        expected_arrivals = {
            record.request_id
            for record in self.stream
            if start < record.arrival_time < end
        }
        expected_departures = {
            record.request_id
            for record in self.stream
            if start < record.end_time <= end
        }
        self.assertEqual(expected_arrivals, set(arrivals))
        self.assertEqual(expected_departures, set(departures))

    def test_departures_resolve_before_arrivals_at_the_same_instant(self):
        # A freed route must be available to a request arriving at that instant.
        shared = 5.0
        records = [
            RequestRecord("leaves", "BG", 0.5, shared, 10.0, "", dst_ip=1, src_ip=0),
            RequestRecord("arrives", "BG", shared, 9.0, 10.0, "", dst_ip=1, src_ip=0),
        ]
        events = list(RequestStream(records).events_in(1.0, 6.0))
        self.assertEqual([DEPARTURE, ARRIVAL], [event.kind for event in events])
        self.assertEqual(
            ["leaves", "arrives"], [event.record.request_id for event in events]
        )

    def test_boundary_request_belongs_to_the_next_active_set_not_this_window(self):
        timeline = self.timeline
        _, end = timeline.window_bounds(0)
        records = [
            RequestRecord("edge", "BG", end, end + 5.0, 10.0, "", dst_ip=1, src_ip=0)
        ]
        stream = RequestStream(records)
        self.assertEqual([], list(stream.events_in(*timeline.window_bounds(0))))
        self.assertEqual(1, len(stream.active_at(end)))

    def test_request_ending_exactly_at_the_window_end_departs_inside_it(self):
        records = [
            RequestRecord("ends", "BG", 0.0, 4.0, 10.0, "", dst_ip=1, src_ip=0)
        ]
        stream = RequestStream(records)
        events = list(stream.events_in(0.0, 4.0))
        self.assertEqual([DEPARTURE], [event.kind for event in events])
        self.assertEqual([], stream.active_at(4.0))

    def test_malformed_rows_are_rejected(self):
        import csv
        import tempfile

        from tests.dynamic_fixtures import mini_paths

        with open(mini_paths()["dynamic_requests"], encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
            fields = list(rows[0])

        for field, value in (
            ("end_time", rows[0]["arrival_time"]),
            ("traffic_type", "XX"),
        ):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                broken = [dict(row) for row in rows]
                broken[0][field] = value
                path = Path(directory) / "requests.csv"
                with open(path, "w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(broken)
                with self.assertRaises(ValueError):
                    load_requests(path, self.topology.idmap)


@requires_real_dataset
class RealRequestStreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dynamic.topology import load_static_topology

        cls.topology = load_static_topology(real_paths())
        cls.stream = load_requests(
            real_paths()["dynamic_requests"], cls.topology.idmap
        )
        cls.timeline = Timeline()

    def test_total_request_count(self):
        self.assertEqual(2036, len(self.stream))

    def test_active_sets_reproduce_the_measured_values(self):
        for slot, (count, offered) in enumerate(REAL_ACTIVE):
            t = self.timeline.reopt_time(slot)
            active = self.stream.active_at(t)
            with self.subTest(slot=slot):
                self.assertEqual(count, len(active))
                self.assertEqual(offered, round(sum(r.bandwidth_gbps for r in active)))

    def test_survival_rate_between_consecutive_slots_is_high(self):
        previous = None
        for slot in range(self.timeline.num_slots):
            current = {r.request_id for r in self.stream.active_at(
                self.timeline.reopt_time(slot)
            )}
            if previous is not None:
                survivors = len(current & previous)
                with self.subTest(slot=slot):
                    self.assertGreater(survivors / len(current), 0.75)
                    self.assertLess(survivors / len(current), 0.90)
            previous = current

    def test_every_hypergiant_request_targets_a_user_router(self):
        for record in self.stream:
            if record.is_hypergiant:
                self.assertIn(record.dst_ip, self.topology.user_routers)


if __name__ == "__main__":
    unittest.main()
