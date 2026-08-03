import contextlib
import io
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import Chromosome, GAConfig
from ga_engine import GAEngine, _copy_chromosome
from network import create_network
from temporal import run_temporal

from snapshot_utils import assert_snapshot, normalize, random_state_digest


class GeneticAlgorithmCharacterizationTests(unittest.TestCase):
    def test_chromosome_copy_does_not_alias_gene_lists(self):
        original = Chromosome([0, 1], [2, 3])
        copied = _copy_chromosome(original)

        self.assertEqual(original, copied)
        self.assertIsNot(original, copied)
        self.assertIsNot(original.routing_genes, copied.routing_genes)
        self.assertIsNot(original.lightpath_genes, copied.lightpath_genes)

        copied.routing_genes[0] = 9
        copied.lightpath_genes[0] = 8
        self.assertEqual([0, 1], original.routing_genes)
        self.assertEqual([2, 3], original.lightpath_genes)

    def test_seeded_short_run(self):
        random.seed(42)
        config = GAConfig(
            population_size=8,
            max_generations=4,
            convergence_window=30,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            result = GAEngine(create_network("small"), config).run()

        assert_snapshot(
            self,
            "ga_small_seed_42",
            {
                "result": normalize(result),
                "random_state_sha256": random_state_digest(),
            },
        )


class TemporalCharacterizationTests(unittest.TestCase):
    def _run(self, hard_constraint):
        config = GAConfig(
            population_size=6,
            max_generations=3,
            convergence_window=30,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            result = run_temporal(
                create_network("small"),
                num_timesteps=2,
                demand_variation=0.2,
                reconfig_penalty_weight=5.0,
                max_reconfig_fraction=0.0 if hard_constraint else 0.5,
                hard_constraint=hard_constraint,
                ga_config=config,
                seed=42,
            )
        result = dict(result)
        result.pop("duration_ms")
        return {
            "result": normalize(result),
            "random_state_sha256": random_state_digest(),
        }

    def test_seeded_temporal_run(self):
        assert_snapshot(
            self,
            "temporal_small_seed_42",
            self._run(False),
        )

    def test_seeded_hard_constraint_run(self):
        assert_snapshot(
            self,
            "temporal_hard_small_seed_42",
            self._run(True),
        )


if __name__ == "__main__":
    unittest.main()
