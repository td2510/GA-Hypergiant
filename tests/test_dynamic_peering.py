import csv
import sys
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.peering import (
    USABLE_PER_LIGHTPATH_GBPS,
    OpticalDistanceCache,
    PeeringAllocator,
    accepts,
    assign_batch,
    is_feasible,
    peering_order,
)
from dynamic.requests import load_requests
from dynamic.timeline import Timeline
from dynamic.topology import PeeringRecord, load_static_topology

from tests.dynamic_fixtures import (
    mini_stream,
    mini_timeline,
    mini_topology,
    real_paths,
    requires_real_dataset,
)


@dataclass
class Pseudo:
    """Minimal shape the allocator needs, for aggregated snapshot rows."""

    request_id: str
    hypergiant_id: str
    dst_ip: int
    bandwidth_gbps: float


class AcceptanceRuleTests(unittest.TestCase):
    def peering(self, capacity, transceivers):
        return PeeringRecord("cdn_x", "hg_x", 0, capacity, transceivers)

    def test_capacity_is_the_first_gate(self):
        record = self.peering(100.0, 100)
        self.assertTrue(accepts(90.0, 10.0, record))
        self.assertFalse(accepts(90.0, 10.1, record))

    def test_transceivers_are_the_second_gate(self):
        # 150 Gbps needs ceil(150/50) = 3 lightpaths, so 6 transceivers; a
        # router with 4 can only anchor 2.
        record = self.peering(1000.0, 4)
        self.assertTrue(accepts(0.0, 100.0, record))
        self.assertFalse(accepts(0.0, 150.0, record))

    def test_exact_multiples_are_accepted(self):
        record = self.peering(1000.0, 4)
        self.assertTrue(accepts(0.0, 2 * USABLE_PER_LIGHTPATH_GBPS, record))


class MiniPeeringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.stream = mini_stream(cls.topology)
        cls.timeline = mini_timeline()

    def hypergiant_requests(self, slot=0):
        return [
            record
            for record in self.stream.active_at(self.timeline.reopt_time(slot))
            if record.is_hypergiant
        ]

    def test_distance_cache_is_symmetric_and_self_zero(self):
        for node in self.topology.ip_nodes:
            self.assertEqual((0.0, 0), self.cache.between(node, node))
        a, b = self.topology.ip_nodes[0], self.topology.ip_nodes[-1]
        self.assertEqual(self.cache.between(a, b), self.cache.between(b, a))

    def test_peering_order_is_nearest_first_with_a_stable_tie_break(self):
        for hypergiant in sorted(self.topology.peerings_by_hg):
            for dst in sorted(self.topology.user_routers):
                ordered = peering_order(self.topology, hypergiant, dst, self.cache)
                keys = [
                    (self.cache.between(dst, record.peering_ip), record.cdn_node_id)
                    for record in ordered
                ]
                self.assertEqual(sorted(keys), keys)

    def test_assignment_is_returned_not_just_a_verdict(self):
        requests = self.hypergiant_requests()
        assignment, unassignable, allocator = assign_batch(
            self.topology, self.cache, requests
        )
        self.assertEqual([], unassignable)
        self.assertEqual({r.request_id for r in requests}, set(assignment))
        for record in assignment.values():
            self.assertIn(record, self.topology.peerings)
        self.assertGreater(sum(allocator.allocated.values()), 0.0)

    def test_assignment_never_exceeds_a_peering_capacity(self):
        _, _, allocator = assign_batch(
            self.topology, self.cache, self.hypergiant_requests()
        )
        by_id = {record.cdn_node_id: record for record in self.topology.peerings}
        for cdn, used in allocator.allocated.items():
            self.assertLessEqual(used, by_id[cdn].capacity_gbps + 1e-9)

    def test_assignment_is_deterministic_and_row_order_independent(self):
        requests = self.hypergiant_requests()
        baseline = {
            key: record.cdn_node_id
            for key, record in assign_batch(self.topology, self.cache, requests)[0].items()
        }
        for _ in range(4):
            repeat = {
                key: record.cdn_node_id
                for key, record in assign_batch(
                    self.topology, self.cache, requests
                )[0].items()
            }
            self.assertEqual(baseline, repeat)
        shuffled = {
            key: record.cdn_node_id
            for key, record in assign_batch(
                self.topology, self.cache, list(reversed(requests))
            )[0].items()
        }
        self.assertEqual(baseline, shuffled)

    def test_assign_then_release_restores_the_exact_state(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        before = allocator.snapshot()
        record = allocator.assign("hg_0", sorted(self.topology.user_routers)[0], 17.5)
        self.assertIsNotNone(record)
        self.assertNotEqual(before, allocator.snapshot())
        allocator.release(record.cdn_node_id, 17.5)
        self.assertEqual(0.0, allocator.load_of(record.cdn_node_id))

    def test_release_never_drives_a_peering_negative(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        allocator.release("cdn_0", 500.0)
        self.assertEqual(0.0, allocator.load_of("cdn_0"))

    def test_assignment_fails_when_every_peering_is_full(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        dst = sorted(self.topology.user_routers)[0]
        for record in self.topology.peerings_by_hg["hg_0"]:
            allocator.allocated[record.cdn_node_id] = record.capacity_gbps
        self.assertIsNone(allocator.assign("hg_0", dst, 1.0))

    def test_unknown_hypergiant_yields_no_assignment(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        self.assertIsNone(allocator.assign("hg_absent", 0, 1.0))

    def test_snapshot_restore_round_trip(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        allocator.assign("hg_0", sorted(self.topology.user_routers)[0], 10.0)
        saved = allocator.snapshot()
        allocator.assign("hg_1", sorted(self.topology.user_routers)[0], 10.0)
        allocator.restore(saved)
        self.assertEqual(saved, allocator.snapshot())

    def test_every_slot_is_assignable(self):
        for slot in range(self.timeline.num_slots):
            feasible, failing = is_feasible(
                self.topology, self.cache, self.hypergiant_requests(slot)
            )
            with self.subTest(slot=slot):
                self.assertTrue(feasible, f"slot {slot} failed on {failing}")


@requires_real_dataset
class RealPeeringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = real_paths()
        cls.topology = load_static_topology(cls.paths)
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.timeline = Timeline()
        cls.stream = load_requests(cls.paths["dynamic_requests"], cls.topology.idmap)

    def snapshot_rows(self):
        """Aggregated H demands per window, keyed by (hypergiant, user router)."""
        windows = {}
        with open(self.paths["h_snapshot_demands"], encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                windows.setdefault(row["snapshot_id"], []).append(
                    Pseudo(
                        request_id=row["demand_id"],
                        hypergiant_id=row["hypergiant_id"],
                        dst_ip=self.topology.idmap.ip(row["dst_ip_node_id"]),
                        bandwidth_gbps=float(row["demand_gbps"]),
                    )
                )
        return windows

    def test_verdict_matches_the_generators_alg1_feasible_column(self):
        # The generator computed this column with its own copy of Algorithm 1,
        # so agreement on all twelve windows is the fork-fidelity evidence.
        windows = self.snapshot_rows()
        with open(self.paths["snapshot_windows"], encoding="utf-8") as handle:
            expected = {
                row["snapshot_id"]: row["alg1_feasible"] == "1"
                for row in csv.DictReader(handle)
            }
        self.assertEqual(12, len(expected))
        for snapshot_id, want in sorted(expected.items()):
            feasible, failing = is_feasible(
                self.topology, self.cache, windows[snapshot_id]
            )
            with self.subTest(snapshot=snapshot_id):
                self.assertEqual(want, feasible, f"failed on {failing}")

    def test_active_request_sets_are_assignable_at_every_slot(self):
        # What the rolling pipeline actually feeds the allocator, as opposed to
        # the aggregated snapshot matrices above.
        for slot in range(self.timeline.num_slots):
            active = [
                record
                for record in self.stream.active_at(self.timeline.reopt_time(slot))
                if record.is_hypergiant
            ]
            _, unassignable, allocator = assign_batch(
                self.topology, self.cache, active
            )
            with self.subTest(slot=slot):
                self.assertEqual([], unassignable)
                self.assertLess(max(allocator.utilization().values()), 1.0)

    def test_greedy_prefers_a_nearer_peering_when_one_has_room(self):
        allocator = PeeringAllocator(self.topology, self.cache)
        dst = sorted(self.topology.user_routers)[0]
        nearest = peering_order(self.topology, "hg_0", dst, self.cache)[0]
        chosen = allocator.assign("hg_0", dst, 1.0)
        self.assertEqual(nearest.cdn_node_id, chosen.cdn_node_id)


if __name__ == "__main__":
    unittest.main()
