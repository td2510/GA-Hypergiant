import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.paths import load_dataset_paths
from dynamic.topology import load_static_topology

from tests.dynamic_fixtures import (
    MINI_ROOT,
    mini_paths,
    mini_topology,
    real_paths,
    requires_real_dataset,
)


class MiniTopologyTests(unittest.TestCase):
    def setUp(self):
        self.topology = mini_topology()

    def test_shape(self):
        self.assertEqual(7, len(self.topology.ip_arcs))
        self.assertEqual(6, len(self.topology.optical_edges))
        self.assertEqual(6, len(self.topology.ip_nodes))
        self.assertEqual(5, len(self.topology.optical_nodes))
        self.assertEqual(9, self.topology.total_y0_lightpaths)

    def test_arcs_are_canonical_and_bidirectional(self):
        for u, v in self.topology.ip_arcs:
            self.assertLessEqual(u, v)
        for index, (u, v) in enumerate(self.topology.ip_arcs):
            self.assertEqual(index, self.topology.arc_of(u, v))
            self.assertEqual(
                index,
                self.topology.arc_of(v, u),
                "a hop in either orientation must charge the same arc",
            )
        self.assertIsNone(self.topology.arc_of(0, 0))

    def test_intra_pop_link_is_marked_local_and_has_a_single_node_path(self):
        idmap = self.topology.idmap
        arc = self.topology.arc_of(idmap.ip("ip_4"), idmap.ip("ip_5"))
        self.assertIn(arc, self.topology.local_arcs)
        self.assertTrue(self.topology.is_local(arc))
        self.assertEqual([[idmap.opt("opt_4")]], self.topology.optical_paths[arc])
        self.assertEqual([], self.topology.optical_edges_of(arc, 0))

    def test_non_local_arcs_span_their_endpoints_over_real_fibres(self):
        physical = {(u, v) for u, v, _ in self.topology.optical_edges}
        for index, (u, v) in enumerate(self.topology.ip_arcs):
            if self.topology.is_local(index):
                continue
            for path_index in range(len(self.topology.optical_paths[index])):
                path = self.topology.optical_paths[index][path_index]
                self.assertEqual(self.topology.ip_to_optical[u], path[0])
                self.assertEqual(self.topology.ip_to_optical[v], path[-1])
                for edge in self.topology.optical_edges_of(index, path_index):
                    self.assertIn(edge, physical)

    def test_optical_k_one_reproduces_the_dataset_path_exactly(self):
        single = load_static_topology(mini_paths(), optical_k=1)
        self.assertTrue(all(len(paths) == 1 for paths in single.optical_paths))
        for index, paths in enumerate(single.optical_paths):
            self.assertEqual(
                paths[0],
                self.topology.optical_paths[index][0],
                "index 0 must stay the generator's own path",
            )

    def test_stretch_cap_removes_long_detours(self):
        wide = load_static_topology(
            mini_paths(), optical_k=5, optical_stretch_max=99.0
        )
        tight = load_static_topology(
            mini_paths(), optical_k=5, optical_stretch_max=1.0
        )
        self.assertGreater(
            sum(len(paths) for paths in wide.optical_paths),
            sum(len(paths) for paths in tight.optical_paths),
        )
        for index, paths in enumerate(tight.optical_paths):
            self.assertEqual(paths[0], wide.optical_paths[index][0])

    def test_candidate_paths_are_rank_ordered_and_routable(self):
        for (scope, src, dst), paths in self.topology.candidate_ip_paths.items():
            self.assertTrue(paths)
            for path in paths:
                self.assertEqual(src, path[0])
                self.assertEqual(dst, path[-1])
                self.assertEqual(len(set(path)), len(path), "paths must be simple")
                self.topology.arcs_for_path(path)
            lengths = [len(path) for path in paths]
            self.assertEqual(sorted(lengths), lengths, f"{scope} {src}->{dst}")

    def test_id_mapping_is_stable_across_two_loads(self):
        again = mini_topology()
        self.assertEqual(self.topology.idmap.digest(), again.idmap.digest())
        self.assertEqual(self.topology.ip_arcs, again.ip_arcs)

    def test_link_path_column_drift_is_rejected(self):
        # ip_path and ip_link_path are independent columns in the dataset; if a
        # regeneration lets them disagree every downstream load figure shifts.
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "dynamic_mini"
            shutil.copytree(MINI_ROOT, copy)
            target = copy / "Topology" / "Candidate_Paths" / "candidate_ip_paths.csv"
            with open(target, encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
                fields = list(rows[0])
            rows[0]["ip_link_path"] = "ip_link_6"
            with open(target, "w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaises(ValueError):
                load_static_topology(load_dataset_paths(copy))


@requires_real_dataset
class RealTopologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = load_static_topology(real_paths())

    def test_shape_matches_the_generator(self):
        self.assertEqual(29, len(self.topology.ip_nodes))
        self.assertEqual(19, len(self.topology.optical_nodes))
        self.assertEqual(70, len(self.topology.ip_arcs))
        self.assertEqual(29, len(self.topology.optical_edges))
        self.assertEqual(11, len(self.topology.local_arcs))
        self.assertEqual(175, self.topology.total_y0_lightpaths)
        self.assertEqual({100}, set(self.topology.transceivers.values()))

    def test_every_peering_to_user_pair_has_candidate_paths(self):
        # The greedy user-CDN layer may pick any peering of a hypergiant, so a
        # single missing pair would make some assignments unroutable.
        missing = []
        for hypergiant, records in self.topology.peerings_by_hg.items():
            for record in records:
                for user in sorted(self.topology.user_routers):
                    if user == record.peering_ip:
                        continue
                    key = (hypergiant, record.peering_ip, user)
                    if key not in self.topology.candidate_ip_paths:
                        missing.append(key)
        self.assertEqual([], missing)

    def test_candidate_path_families_have_ten_entries(self):
        counts = {len(paths) for paths in self.topology.candidate_ip_paths.values()}
        self.assertEqual({10}, counts)

    def test_generated_optical_alternatives_stay_within_the_stretch_budget(self):
        lengths = {
            (u, v): length for u, v, length in self.topology.optical_edges
        }

        def km(path):
            total = 0.0
            for a, b in zip(path, path[1:]):
                total += lengths[(a, b) if a <= b else (b, a)]
            return total

        for index, paths in enumerate(self.topology.optical_paths):
            if self.topology.is_local(index) or len(paths) < 2:
                continue
            shortest = min(km(path) for path in paths)
            for path in paths[1:]:
                self.assertLessEqual(km(path), shortest * 2.0 + 1e-6)


if __name__ == "__main__":
    unittest.main()
