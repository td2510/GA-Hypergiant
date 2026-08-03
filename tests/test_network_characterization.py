import copy
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import GAConfig
from ga_engine import GAEngine
from graph_utils import (
    _adjacency as graph_adjacency,
    _bfs_shortest as graph_bfs_shortest,
    all_pair_paths,
    k_shortest_paths as graph_k_shortest_paths,
    link_key as graph_link_key,
    node_to_links_map as graph_node_to_links_map,
)
from network import (
    _TOPOLOGIES,
    _adjacency,
    _bfs_shortest,
    create_network,
    k_shortest_paths,
    link_key,
    list_networks,
    node_to_links_map,
)
from temporal import run_temporal
from topologies import TOPOLOGIES

from tests.snapshot_utils import assert_snapshot


class PublicCompatibilityTests(unittest.TestCase):
    def test_documented_imports(self):
        self.assertTrue(callable(create_network))
        self.assertTrue(callable(GAEngine))
        self.assertTrue(callable(GAConfig))
        self.assertTrue(callable(run_temporal))


class BuiltInNetworkCharacterizationTests(unittest.TestCase):
    def test_network_reexports_same_topology_mapping(self):
        self.assertIs(TOPOLOGIES, _TOPOLOGIES)
        self.assertEqual(["small", "medium", "large"], list(TOPOLOGIES))

    def test_network_catalog(self):
        assert_snapshot(self, "network_catalog", list_networks())

    def test_small_network(self):
        assert_snapshot(self, "network_small", create_network("small"))

    def test_medium_network(self):
        assert_snapshot(self, "network_medium", create_network("medium"))

    def test_large_network(self):
        assert_snapshot(self, "network_large", create_network("large"))


class GraphHelperCharacterizationTests(unittest.TestCase):
    def test_network_reexports_graph_helpers(self):
        self.assertIs(_adjacency, graph_adjacency)
        self.assertIs(_bfs_shortest, graph_bfs_shortest)
        self.assertIs(k_shortest_paths, graph_k_shortest_paths)
        self.assertIs(link_key, graph_link_key)
        self.assertIs(node_to_links_map, graph_node_to_links_map)

    def test_import_order_is_compatible(self):
        commands = [
            "import graph_utils; import network; import json_loader",
            "import json_loader; import network; import graph_utils",
            "import network; import json_loader; import graph_utils",
        ]
        for command in commands:
            with self.subTest(command=command):
                completed = subprocess.run(
                    [sys.executable, "-c", command],
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                self.assertEqual(0, completed.returncode, completed.stderr)

    def test_adjacency_and_path_order(self):
        adjacency = _adjacency([(0, 1), (1, 2), (0, 2), (2, 3), (1, 3)])
        original = copy.deepcopy(adjacency)

        self.assertEqual(
            [[0, 1, 3], [0, 2, 3], [0, 1, 2, 3]],
            k_shortest_paths(adjacency, 0, 3, 3),
        )
        self.assertEqual(original, adjacency)

    def test_path_edge_cases(self):
        self.assertEqual([[2]], k_shortest_paths({2: set()}, 2, 2, 3))
        self.assertEqual([], k_shortest_paths({0: {1}, 1: {0}, 2: set()}, 0, 2, 3))

    def test_all_pair_paths_preserve_order_and_fallback(self):
        adjacency = _adjacency([(0, 1)])
        self.assertEqual(
            [
                (0, 1, [[0, 1]]),
                (0, 2, [[0, 2]]),
                (1, 2, [[1, 2]]),
            ],
            all_pair_paths(3, adjacency, 3),
        )

    def test_link_helpers(self):
        network = create_network("small")
        self.assertEqual("2-5", link_key(5, 2))
        self.assertEqual(
            list(range(5)),
            node_to_links_map(network.ip_links)[0],
        )


if __name__ == "__main__":
    unittest.main()
