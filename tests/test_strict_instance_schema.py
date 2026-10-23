"""Hash stability for every committed schema-v2 instance.

The rolling work adds optional fields to ``StrictInstance``.  Those fields must
stay invisible to ``instance_to_dict`` while they hold their defaults, because
``instance_hash`` / ``initial_state_hash`` are embedded in every committed
dataset, every stored benchmark row and every checkpoint fingerprint.  This
test is the evidence that the schema extension is non-breaking.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_eon import assign_hashes, instance_to_dict, load_instance


def committed_instances():
    paths = sorted((ROOT / "datasets").rglob("*.json"))
    paths += sorted((ROOT / "results" / "instances").glob("*.json"))
    return paths


class StrictInstanceSchemaTests(unittest.TestCase):
    def setUp(self):
        self.paths = committed_instances()
        if not self.paths:
            self.skipTest("No committed strict instances found")

    def test_committed_instances_round_trip_without_changing_hashes(self):
        checked = 0
        for path in self.paths:
            with self.subTest(instance=path.name):
                stored = json.loads(path.read_text(encoding="utf-8"))
                instance = load_instance(path)
                recorded_instance = instance.instance_hash
                recorded_initial = instance.initial_state_hash

                assign_hashes(instance)
                self.assertEqual(
                    recorded_instance,
                    instance.instance_hash,
                    f"instanceHash drifted for {path.name}",
                )
                self.assertEqual(
                    recorded_initial,
                    instance.initial_state_hash,
                    f"initialStateHash drifted for {path.name}",
                )
                self.assertEqual(stored.get("instanceHash"), instance.instance_hash)
                self.assertEqual(
                    stored.get("initialStateHash"), instance.initial_state_hash
                )
            checked += 1
        self.assertGreater(checked, 0)

    def test_round_tripped_payload_matches_the_file_byte_for_byte(self):
        # Beyond the hash: the emitted dict itself must be unchanged, so a
        # future `save_instance` never rewrites a committed dataset.
        for path in self.paths:
            with self.subTest(instance=path.name):
                stored = json.loads(path.read_text(encoding="utf-8"))
                rebuilt = instance_to_dict(load_instance(path))
                self.assertEqual(
                    stored, rebuilt, f"Serialised payload drifted for {path.name}"
                )

    def test_every_committed_instance_declares_schema_version_two(self):
        for path in self.paths:
            with self.subTest(instance=path.name):
                stored = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(2, stored.get("schemaVersion"))


if __name__ == "__main__":
    unittest.main()
