import random
import sys
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import Chromosome, GAConfig
from evaluator import Evaluator
from network import create_network

from tests.snapshot_utils import assert_snapshot


class EvaluatorCharacterizationTests(unittest.TestCase):
    def setUp(self):
        self.network = create_network("small")
        self.evaluator = Evaluator(self.network, GAConfig())
        self.routing = [
            index % self.network.params.k_paths
            for index in range(len(self.network.demands))
        ]
        self.generous = self.evaluator.compute_generous_lightpaths(self.routing)
        self.current = Chromosome(self.routing, self.generous)
        self.previous = Chromosome(
            [0] * len(self.network.demands),
            [max(0, value - 1) for value in self.generous],
        )

    def test_fixed_chromosome_results(self):
        actual = {
            "routing": self.routing,
            "generous_lightpaths": self.generous,
            "directional_loads": self.evaluator.compute_directional_loads(
                self.routing
            ),
            "without_previous": asdict(self.evaluator.evaluate(self.current)),
            "with_previous": asdict(
                self.evaluator.evaluate(self.current, self.previous)
            ),
            "tx_overflows": self.evaluator.get_tx_overflows(
                self.current.lightpath_genes
            ),
            "mbb_peak": self.evaluator.get_mbb_peak(
                self.current, self.previous
            ),
            "capacity_violations": self.evaluator.get_capacity_violations(
                self.current
            ),
            "spare_links": self.evaluator.get_spare_links(self.current),
        }
        assert_snapshot(self, "evaluator_small", actual)

    def test_directional_load_compatibility_alias(self):
        expected = {"sentinel": {"fwd": 1.0, "bwd": 0.0}}
        with patch.object(
            self.evaluator,
            "compute_directional_loads",
            return_value=expected,
        ) as public_method:
            actual = self.evaluator._directional_loads(self.routing)

        self.assertIs(actual, expected)
        public_method.assert_called_once_with(self.routing)

    def test_fmlc_seeded_characterization(self):
        random.seed(123)
        first = self.evaluator.compute_fmlc(self.routing)
        random.seed(123)
        second = self.evaluator.compute_fmlc(self.routing)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
