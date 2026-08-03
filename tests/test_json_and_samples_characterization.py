import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generate_samples import _TOPOLOGIES, generate_json
from json_loader import load_network_from_json
from network import load_from_json

from snapshot_utils import assert_snapshot, normalize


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
        paths = sorted((ROOT / "sample_networks").glob("*.json"))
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
                generated = json.dumps(
                    generate_json(name, _TOPOLOGIES[name]),
                    indent=2,
                ).encode("utf-8")
                tracked = (ROOT / "sample_networks" / f"{name}.json").read_bytes()
                self.assertEqual(tracked, generated)


if __name__ == "__main__":
    unittest.main()
