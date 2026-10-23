import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.instance import build_slot_demands, default_routes, materialize_y0
from dynamic.peering import USABLE_PER_LIGHTPATH_GBPS, OpticalDistanceCache
from dynamic.requests import RequestRecord, RequestStream
from dynamic.simulator import (
    BLOCK_CAPACITY,
    EPSILON,
    AdmissionSimulator,
    AdmissionState,
    FrozenConfig,
    config_from_counts,
)
from dynamic.timeline import Timeline
from dynamic.topology import load_static_topology
from dynamic.requests import load_requests

from tests.dynamic_fixtures import (
    mini_stream,
    mini_timeline,
    mini_topology,
    real_paths,
    requires_real_dataset,
)


class SimulatorHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.stream = mini_stream(cls.topology)
        cls.timeline = mini_timeline()
        cls.y0 = Counter(gene.ip_arc for gene in materialize_y0(cls.topology))
        cls.sim = AdmissionSimulator(
            cls.topology, usable_per_lp=USABLE_PER_LIGHTPATH_GBPS
        )

    def window(self, slot, *, counts=None, scale=1):
        lp_count = {arc: value * scale for arc, value in (counts or self.y0).items()}
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(slot))
        )
        config = config_from_counts(
            slot,
            self.timeline.window_bounds(slot),
            lp_count,
            USABLE_PER_LIGHTPATH_GBPS,
        )
        state, dropped = self.sim.seed_window(
            config, demands, default_routes(demands.paths)
        )
        tally = self.sim.run_window(config, state, self.stream)
        return config, demands, state, dropped, tally


class ConservationTests(SimulatorHarness):
    def test_offered_equals_carried_plus_blocked_in_every_window(self):
        for slot in range(self.timeline.num_slots):
            _, _, _, _, tally = self.window(slot)
            with self.subTest(slot=slot):
                self.assertAlmostEqual(
                    tally.offered_gbps_timeunits,
                    tally.carried_gbps_timeunits + tally.blocked_gbps_timeunits,
                    places=6,
                )
                self.assertGreaterEqual(tally.blocked_gbps_timeunits, -1e-9)

    def test_carried_never_exceeds_offered(self):
        for slot in range(self.timeline.num_slots):
            _, _, _, _, tally = self.window(slot)
            with self.subTest(slot=slot):
                self.assertLessEqual(
                    tally.carried_gbps_timeunits,
                    tally.offered_gbps_timeunits + 1e-9,
                )

    def test_a_generous_configuration_blocks_nothing(self):
        # With twenty times the lightpaths nothing can be capacity blocked, so
        # carried must equal offered exactly.
        for slot in range(self.timeline.num_slots):
            _, _, _, dropped, tally = self.window(slot, scale=20)
            with self.subTest(slot=slot):
                self.assertEqual([], dropped)
                self.assertEqual(0, tally.blocked)
                self.assertAlmostEqual(
                    tally.offered_gbps_timeunits,
                    tally.carried_gbps_timeunits,
                    places=6,
                )
                self.assertEqual(0.0, tally.blocking_rate_volume)


class FrozenConfigurationTests(SimulatorHarness):
    def test_the_lightpath_count_never_changes_during_a_window(self):
        config, _, _, _, _ = self.window(0)
        before = dict(config.lp_count)
        self.sim.run_window(config, AdmissionState(), self.stream)
        self.assertEqual(before, config.lp_count)
        self.assertEqual(sum(before.values()), config.total_lightpaths)

    def test_arc_load_never_exceeds_the_frozen_capacity(self):
        for slot in range(self.timeline.num_slots):
            config, _, state, _, _ = self.window(slot)
            with self.subTest(slot=slot):
                for arc, load in state.arc_load.items():
                    self.assertLessEqual(load, config.capacity(arc) + EPSILON)

    def test_blocked_requests_hold_nothing(self):
        for slot in range(self.timeline.num_slots):
            _, _, state, _, tally = self.window(slot)
            blocked = {record.request_id for record in tally.blocks}
            with self.subTest(slot=slot):
                self.assertEqual(set(), blocked & set(state.route_of))


class EventHandlingTests(SimulatorHarness):
    def tiny_world(self):
        """One arc, one lightpath: 50 Gbps of room and nothing else."""
        arc = 0
        config = FrozenConfig(
            slot_index=0,
            t_start=0.0,
            t_end=10.0,
            lp_count={arc: 1},
            usable_per_lp=50.0,
        )
        return config, arc

    def record(self, name, arrival, end, gbps, src=None, dst=None):
        arcs = self.topology.ip_arcs[0]
        return RequestRecord(
            request_id=name,
            traffic_type="BG",
            arrival_time=arrival,
            end_time=end,
            bandwidth_gbps=gbps,
            hypergiant_id="",
            dst_ip=dst if dst is not None else arcs[1],
            src_ip=src if src is not None else arcs[0],
        )

    def test_admit_then_depart_restores_the_exact_state(self):
        config, arc = self.tiny_world()
        state = AdmissionState()
        record = self.record("r", 1.0, 5.0, 20.0)
        self.assertIsNone(self.sim._arrive(config, state, record, 1.0))
        self.assertEqual(20.0, state.arc_load[arc])
        self.sim._depart(state, record)
        self.assertEqual(0.0, state.arc_load[arc])
        self.assertEqual({}, state.route_of)
        self.assertEqual({}, state.active)

    def test_departure_of_a_blocked_request_is_a_no_op(self):
        config, arc = self.tiny_world()
        state = AdmissionState()
        held = self.record("held", 1.0, 9.0, 45.0)
        self.sim._arrive(config, state, held, 1.0)
        rejected = self.record("rejected", 2.0, 8.0, 40.0)
        self.assertIsNotNone(self.sim._arrive(config, state, rejected, 2.0))

        self.sim._depart(state, rejected)
        # Releasing capacity it never held would have freed 40 Gbps that does
        # not exist and let the next arrival in on phantom room.
        self.assertEqual(45.0, state.arc_load[arc])

    def test_capacity_boundary_admits_exactly_at_the_limit(self):
        config, arc = self.tiny_world()
        state = AdmissionState()
        self.assertIsNone(
            self.sim._arrive(config, state, self.record("exact", 1.0, 5.0, 50.0), 1.0)
        )
        self.assertEqual(50.0, state.arc_load[arc])

        state = AdmissionState()
        over = self.record("over", 1.0, 5.0, 50.0 + 1e-6)
        self.assertIsNotNone(self.sim._arrive(config, state, over, 1.0))

    def test_a_lower_ranked_path_is_used_when_the_first_is_full(self):
        key = next(
            key
            for key, paths in self.topology.candidate_ip_paths.items()
            if key[0] == "BG" and len(paths) > 1
        )
        _, src, dst = key
        first, second = (
            tuple(self.topology.arcs_for_path(path))
            for path in self.topology.candidate_ip_paths[key][:2]
        )
        # Starve the rank-0 path, leave the rank-1 path with room.
        lp_count = {arc: 1 for arc in set(first) | set(second)}
        for arc in first:
            lp_count[arc] = 0
        for arc in second:
            lp_count[arc] = 1
        if set(first) & set(second):
            self.skipTest("fixture paths share an arc")
        config = FrozenConfig(0, 0.0, 10.0, lp_count, 50.0)
        state = AdmissionState()
        record = self.record("fallback", 1.0, 5.0, 10.0, src=src, dst=dst)
        self.assertIsNone(self.sim._arrive(config, state, record, 1.0))
        self.assertEqual(second, state.route_of["fallback"])

    def test_blocking_records_the_reason_and_how_many_paths_were_tried(self):
        config, _ = self.tiny_world()
        state = AdmissionState()
        self.sim._arrive(config, state, self.record("fill", 1.0, 9.0, 50.0), 1.0)
        blocked = self.sim._arrive(
            config, state, self.record("nope", 2.0, 8.0, 10.0), 2.0
        )
        self.assertIsNotNone(blocked)
        self.assertEqual(BLOCK_CAPACITY, blocked.reason)
        self.assertGreaterEqual(blocked.paths_tried, 1)
        self.assertEqual("nope", blocked.request_id)


class PeeringInteractionTests(SimulatorHarness):
    def test_a_peering_blocked_request_leaves_no_residue(self):
        slot = 0
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(slot))
        )
        config = config_from_counts(
            slot, self.timeline.window_bounds(slot), {}, USABLE_PER_LIGHTPATH_GBPS
        )
        state, _ = self.sim.seed_window(config, demands, default_routes(demands.paths))
        before = state.allocator.snapshot()

        hypergiant = next(
            record
            for record in self.stream
            if record.is_hypergiant and record.request_id not in state.active
        )
        # Every arc has zero capacity here, so the path search must fail after
        # the ingress was tentatively taken.
        blocked = self.sim._arrive(config, state, hypergiant, config.t_start)
        self.assertIsNotNone(blocked)
        self.assertEqual(before, state.allocator.snapshot())


@requires_real_dataset
class RealSimulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = real_paths()
        cls.topology = load_static_topology(paths)
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.timeline = Timeline()
        cls.stream = load_requests(paths["dynamic_requests"], cls.topology.idmap)
        cls.y0 = Counter(gene.ip_arc for gene in materialize_y0(cls.topology))
        cls.sim = AdmissionSimulator(
            cls.topology, usable_per_lp=USABLE_PER_LIGHTPATH_GBPS
        )

    def run_slot(self, slot, scale=1):
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(slot))
        )
        config = config_from_counts(
            slot,
            self.timeline.window_bounds(slot),
            {arc: count * scale for arc, count in self.y0.items()},
            USABLE_PER_LIGHTPATH_GBPS,
        )
        state, dropped = self.sim.seed_window(
            config, demands, default_routes(demands.paths)
        )
        return dropped, self.sim.run_window(config, state, self.stream)

    def test_conservation_holds_over_the_whole_observation(self):
        offered = carried = 0.0
        for slot in range(self.timeline.num_slots):
            _, tally = self.run_slot(slot)
            with self.subTest(slot=slot):
                self.assertAlmostEqual(
                    tally.offered_gbps_timeunits,
                    tally.carried_gbps_timeunits + tally.blocked_gbps_timeunits,
                    places=6,
                )
            offered += tally.offered_gbps_timeunits
            carried += tally.carried_gbps_timeunits
        self.assertGreater(offered, 0.0)
        self.assertLess(carried, offered)

    def test_y0_frozen_blocks_heavily(self):
        # 175 lightpaths cannot carry 5.3 Tbps, which is what makes the
        # unoptimized baseline worth plotting.
        dropped, tally = self.run_slot(0)
        self.assertGreater(len(dropped), 100)
        self.assertGreater(tally.blocking_rate_volume, 0.3)

    def test_a_well_provisioned_configuration_blocks_far_less(self):
        _, poor = self.run_slot(0, scale=1)
        _, rich = self.run_slot(0, scale=4)
        self.assertLess(rich.blocking_rate_volume, poor.blocking_rate_volume)


if __name__ == "__main__":
    unittest.main()
