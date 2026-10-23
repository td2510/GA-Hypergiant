import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import LOCAL_SLOT, RHO_UNLIMITED, instance_to_dict, load_instance, save_instance

from dynamic.instance import (
    SPECTRUM_SLOTS,
    build_slot_demands,
    build_slot_instance,
    default_routes,
    materialize_y0,
    read_z0,
    shortest_candidate,
    write_z0,
)
from dynamic.peering import USABLE_PER_LIGHTPATH_GBPS, OpticalDistanceCache
from dynamic.requests import load_requests
from dynamic.timeline import Timeline
from dynamic.topology import load_static_topology

from tests.dynamic_fixtures import (
    mini_stream,
    mini_timeline,
    mini_topology,
    real_paths,
    requires_real_dataset,
)


def slot_instance(topology, cache, stream, timeline, slot=0, rho=RHO_UNLIMITED):
    demands = build_slot_demands(
        topology, cache, stream.active_at(timeline.reopt_time(slot))
    )
    genes = materialize_y0(topology)
    instance = build_slot_instance(
        topology, demands, genes, rho=rho, slot_index=slot, timeline=timeline
    )
    return demands, instance


class RouteHelperTests(unittest.TestCase):
    def test_shortest_candidate_prefers_fewest_hops_then_rank(self):
        self.assertEqual(0, shortest_candidate([[0, 1], [0, 2, 1]]))
        self.assertEqual(1, shortest_candidate([[0, 2, 1], [0, 1]]))
        self.assertEqual(0, shortest_candidate([[0, 1], [0, 2]]))

    def test_default_routes_covers_every_demand(self):
        paths = [[[0, 1], [0, 2, 1]], [[3, 4, 5]]]
        self.assertEqual([0, 0], default_routes(paths))


class MaterializeY0Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.genes = materialize_y0(cls.topology)

    def test_gene_count_matches_the_dataset(self):
        self.assertEqual(self.topology.total_y0_lightpaths, len(self.genes))
        per_arc = Counter(gene.ip_arc for gene in self.genes)
        self.assertEqual(dict(self.topology.y0_lightpaths), dict(per_arc))

    def test_every_gene_carries_a_concrete_slot(self):
        # The dataset leaves slot_index blank on all 154 rows, so this is the
        # step that makes y0 usable as z0 at all.
        for gene in self.genes:
            self.assertIsNotNone(gene.slot_hint)

    def test_intra_pop_lightpaths_take_the_sentinel_slot(self):
        for gene in self.genes:
            if self.topology.is_local(gene.ip_arc):
                self.assertEqual(LOCAL_SLOT, gene.slot_hint)
            else:
                self.assertIn(gene.slot_hint, range(SPECTRUM_SLOTS))

    def test_no_two_lightpaths_share_a_slot_on_a_fibre(self):
        occupancy = defaultdict(list)
        for gene in self.genes:
            if self.topology.is_local(gene.ip_arc):
                continue
            for edge in self.topology.optical_edges_of(gene.ip_arc, gene.optical_path):
                occupancy[(edge, gene.slot_hint)].append(gene.ip_arc)
        clashes = {key: arcs for key, arcs in occupancy.items() if len(arcs) > 1}
        self.assertEqual({}, clashes)

    def test_is_deterministic(self):
        self.assertEqual(self.genes, materialize_y0(mini_topology()))

    def test_csv_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "z0" / "z0_spectrum.csv"
            write_z0(path, self.topology, self.genes)
            self.assertEqual(self.genes, read_z0(path))


class SlotDemandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.stream = mini_stream(cls.topology)
        cls.timeline = mini_timeline()

    def test_hypergiant_demands_get_a_peering_source_of_their_own_hypergiant(self):
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(0))
        )
        for record in demands.records:
            index = demands.index_of[record.request_id]
            spec = demands.specs[index]
            if record.is_hypergiant:
                owners = {
                    item.peering_ip
                    for item in self.topology.peerings_by_hg[record.hypergiant_id]
                }
                self.assertIn(spec.source, owners)
                self.assertIn(record.request_id, demands.peering_of)
            else:
                self.assertEqual(record.src_ip, spec.source)
                self.assertNotIn(record.request_id, demands.peering_of)
            self.assertEqual(record.dst_ip, spec.destination)
            self.assertEqual(record.bandwidth_gbps, spec.bandwidth)

    def test_candidate_paths_come_from_the_requests_own_scope(self):
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(0))
        )
        for record in demands.records:
            index = demands.index_of[record.request_id]
            key = (record.scope, demands.source_of[record.request_id], record.dst_ip)
            self.assertEqual(self.topology.candidate_ip_paths[key], demands.paths[index])

    def test_the_generators_own_peering_choice_is_overridden(self):
        # The CSV records whichever peering the generator used; choosing one is
        # the algorithm's job, so it must not simply be copied.
        demands = build_slot_demands(
            self.topology, self.cache, self.stream.active_at(self.timeline.reopt_time(0))
        )
        hypergiant = [r for r in demands.records if r.is_hypergiant]
        self.assertTrue(hypergiant)
        for record in hypergiant:
            self.assertIn(record.request_id, demands.peering_of)

    def test_every_slot_places_every_request(self):
        for slot in range(self.timeline.num_slots):
            demands = build_slot_demands(
                self.topology,
                self.cache,
                self.stream.active_at(self.timeline.reopt_time(slot)),
            )
            with self.subTest(slot=slot):
                self.assertEqual([], demands.dropped)
                self.assertEqual(
                    len(self.stream.active_at(self.timeline.reopt_time(slot))),
                    len(demands),
                )


class SlotInstanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = mini_topology()
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.stream = mini_stream(cls.topology)
        cls.timeline = mini_timeline()
        cls.demands, cls.instance = slot_instance(
            cls.topology, cls.cache, cls.stream, cls.timeline
        )

    def test_capacity_is_the_effective_fifty_not_the_nominal_hundred(self):
        # Nothing else in the suite would catch this: loading 100 here simply
        # under-provisions every solution by a factor of two.
        self.assertEqual(USABLE_PER_LIGHTPATH_GBPS, self.instance.capacity)
        self.assertEqual(50.0, self.instance.capacity)
        self.assertEqual(100.0, self.instance.parameters["rawLightpathCapacityGbps"])
        self.assertEqual(0.5, self.instance.parameters["maxIpLinkUtilization"])

    def test_model_flags_are_set(self):
        self.assertTrue(self.instance.is_undirected)
        self.assertEqual(self.topology.local_arcs, self.instance.local_arcs)
        self.assertEqual(self.topology.transceivers, self.instance.transceivers)
        self.assertEqual(0, self.instance.slot_index)
        self.assertEqual("s000", self.instance.parameters["snapshotId"])

    def test_baseline_decodes_to_itself_with_no_reconfiguration(self):
        # The single assertion that catches a broken chain at any slot.
        report = StrictValidator(self.instance).evaluate(
            SpectrumDecoder(self.instance).decode(self.instance.baseline)
        )
        self.assertEqual(0, report.decode_failures)
        self.assertEqual(0, report.mapping_violations)
        self.assertEqual(0, report.spectrum_violations)
        self.assertEqual(0, report.mbb_spectrum_violations)
        self.assertEqual(0, report.reconfiguration_distance)
        self.assertEqual(self.topology.total_y0_lightpaths, report.total_lightpaths)

    def test_routing_gene_count_must_match_the_demands(self):
        genes = materialize_y0(self.topology)
        with self.assertRaises(ValueError):
            build_slot_instance(
                self.topology,
                self.demands,
                genes,
                rho=5,
                slot_index=0,
                timeline=self.timeline,
                routing_genes=[0],
            )

    def test_extended_instance_declares_schema_three_and_round_trips(self):
        payload = instance_to_dict(self.instance)
        self.assertEqual(3, payload["schemaVersion"])
        self.assertIn("transceivers", payload)
        self.assertIn("localArcs", payload)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "slot.json"
            save_instance(path, self.instance)
            restored = load_instance(path)
        self.assertEqual(self.instance.instance_hash, restored.instance_hash)
        self.assertEqual(self.instance.transceivers, restored.transceivers)
        self.assertEqual(self.instance.local_arcs, restored.local_arcs)
        self.assertEqual(self.instance.slot_index, restored.slot_index)

    def test_rho_is_carried_into_the_parameters(self):
        _, instance = slot_instance(
            self.topology, self.cache, self.stream, self.timeline, rho=7
        )
        self.assertEqual(7, instance.rho)


@requires_real_dataset
class RealInstanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = real_paths()
        cls.topology = load_static_topology(cls.paths)
        cls.cache = OpticalDistanceCache(cls.topology)
        cls.timeline = Timeline()
        cls.stream = load_requests(cls.paths["dynamic_requests"], cls.topology.idmap)
        cls.genes = materialize_y0(cls.topology)

    def test_y0_materializes_all_175_lightpaths_within_the_spectrum(self):
        self.assertEqual(175, len(self.genes))
        self.assertEqual(21, sum(1 for g in self.genes if g.slot_hint == LOCAL_SLOT))
        used = [g.slot_hint for g in self.genes if g.slot_hint != LOCAL_SLOT]
        # The busiest fibre in y0 carries 29 wavelengths, so first-fit has
        # ample room and never needs to be cleverer than this.
        self.assertLess(max(used), SPECTRUM_SLOTS)

    def test_every_slot_builds_a_valid_instance_from_y0(self):
        for slot in range(self.timeline.num_slots):
            demands = build_slot_demands(
                self.topology,
                self.cache,
                self.stream.active_at(self.timeline.reopt_time(slot)),
            )
            instance = build_slot_instance(
                self.topology,
                demands,
                self.genes,
                rho=RHO_UNLIMITED,
                slot_index=slot,
                timeline=self.timeline,
            )
            report = StrictValidator(instance).evaluate(
                SpectrumDecoder(instance).decode(instance.baseline)
            )
            with self.subTest(slot=slot):
                self.assertEqual([], demands.dropped)
                self.assertEqual(0, report.decode_failures)
                self.assertEqual(0, report.mapping_violations)
                self.assertEqual(0, report.spectrum_violations)
                self.assertEqual(0, report.transceiver_violations)
                self.assertEqual(0, report.reconfiguration_distance)
                # y0's 175 lightpaths cannot carry 5.3 Tbps; that is the whole
                # reason the bootstrap slot exists.
                self.assertGreater(report.capacity_violations, 0)


if __name__ == "__main__":
    unittest.main()
