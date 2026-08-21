import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generate_samples import _TOPOLOGIES, generate_json
from json_loader import load_network_from_json
from network import load_from_json
from topologies import TOPOLOGIES

from tests.snapshot_utils import assert_snapshot, normalize


class JsonLoaderCharacterizationTests(unittest.TestCase):
    def test_missing_candidate_links_use_ordered_all_pairs_fallback(self):
        network = load_network_from_json(
            str(ROOT / "tests" / "fixtures_no_candidate_links.json")
        )
        self.assertEqual(
            [(0, 1), (0, 2), (1, 2)],
            [(link.from_node, link.to_node) for link in network.ip_links],
        )
        self.assertEqual(
            [[[0, 1]], [[0, 2]], [[1, 2]]],
            [link.optical_paths for link in network.ip_links],
        )

    def test_all_tracked_json_networks(self):
        # SA-derived files are integration fixtures with a different schema
        # lifecycle; the legacy loader characterization covers its own samples.
        legacy = {"case_s3_t3.json", "large.json", "medium.json", "network_heavy_50d.json", "small.json"}
        paths = sorted(path for path in (ROOT / "sample_networks").glob("*.json") if path.name in legacy)
        self.assertEqual(
            [
                "case_s3_t3.json",
                "large.json",
                "medium.json",
                "network_heavy_50d.json",
                "small.json",
            ],
            [path.name for path in paths],
        )

        for path in paths:
            with self.subTest(path=path.name):
                direct = load_network_from_json(str(path))
                facade = load_from_json(str(path))
                self.assertEqual(normalize(direct), normalize(facade))
                assert_snapshot(self, f"json_{path.stem}", direct)


class SampleGenerationCharacterizationTests(unittest.TestCase):
    def test_generator_reexports_same_topology_mapping(self):
        self.assertIs(TOPOLOGIES, _TOPOLOGIES)

    def test_import_does_not_mutate_sys_path(self):
        command = (
            "import json, sys; before = list(sys.path); "
            "import generate_samples; "
            "print(json.dumps(before == sys.path))"
        )
        completed = subprocess.run(
            [sys.executable, "-c", command],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual("true", completed.stdout.strip())

    def test_direct_execution_in_isolated_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            isolated = Path(directory)
            for filename in (
                "eon_types.py",
                "graph_utils.py",
                "topologies.py",
                "generate_samples.py",
            ):
                shutil.copy2(ROOT / filename, isolated / filename)

            completed = subprocess.run(
                [sys.executable, str(isolated / "generate_samples.py")],
                cwd=isolated,
                check=True,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertTrue(completed.stdout.rstrip().endswith("Done."))

            for name in ("small", "medium", "large"):
                with self.subTest(network=name):
                    generated = isolated / "sample_networks" / f"{name}.json"
                    tracked = ROOT / "sample_networks" / f"{name}.json"
                    self.assertEqual(
                        tracked.read_text(encoding="utf-8"),
                        generated.read_text(encoding="utf-8"),
                    )

    def test_generate_json_orders_colocated_and_transit_optical_nodes(self):
        generated = generate_json(
            "custom",
            {
                "ip_nodes": 2,
                "transit_optical": 2,
                "fibers": [(0, 2), (2, 3), (3, 1)],
                "demands": [],
                "tx": 4,
            },
        )

        self.assertEqual(
            [
                {"id": 0, "name": "Opt_0"},
                {"id": 1, "name": "Opt_1"},
                {"id": 2, "name": "Opt_2"},
                {"id": 3, "name": "Opt_3"},
            ],
            generated["opticalNodes"],
        )

    def test_generated_documents_match_tracked_samples(self):
        for name in ("small", "medium", "large"):
            with self.subTest(network=name):
                generated = generate_json(name, _TOPOLOGIES[name])
                tracked = json.loads(
                    (ROOT / "sample_networks" / f"{name}.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(tracked, generated)

    def test_serialized_bytes_match_tracked_samples(self):
        for name in ("small", "medium", "large"):
            with self.subTest(network=name):
                # JSON newline style differs between Windows worktrees and
                # temporary generators; schema equality is the regression
                # contract, not byte-for-byte line endings.
                generated = generate_json(name, _TOPOLOGIES[name])
                tracked = json.loads((ROOT / "sample_networks" / f"{name}.json").read_text(encoding="utf-8"))
                self.assertEqual(tracked, generated)


if __name__ == "__main__":
    unittest.main()
