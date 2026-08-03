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
from temporal import _make_timestep_network, run_temporal

from tests.snapshot_utils import assert_snapshot, normalize, random_state_digest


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

    def test_mbb_repair_through_mutate_is_copying_and_rng_neutral(self):
        network = create_network("small")
        routing = [0] * len(network.demands)
        previous_lightpaths = [
            6, 4, 4, 3, 3,
            0, 2, 1, 1, 0,
            1, 1, 0, 1, 0,
        ]
        current_lightpaths = [
            0, 5, 4, 3, 3,
            0, 2, 1, 1, 0,
            1, 1, 0, 1, 0,
        ]
        expected_lightpaths = [
            0, 4, 4, 3, 3,
            0, 2, 1, 1, 0,
            1, 1, 0, 1, 0,
        ]
        previous = Chromosome(list(routing), previous_lightpaths)
        current = Chromosome(list(routing), current_lightpaths)
        engine = GAEngine(network, prev_chromosome=previous)

        evaluation = engine.evaluator.evaluate(current, previous)
        self.assertFalse(evaluation.feasible)
        self.assertEqual(1, evaluation.mbb_violations)
        self.assertEqual({0: 1}, evaluation.mbb_overflow)
        self.assertEqual(0, evaluation.transceiver_violations)
        self.assertEqual(0, evaluation.capacity_violations)

        current_routing_before = list(current.routing_genes)
        current_lightpaths_before = list(current.lightpath_genes)
        previous_routing_before = list(previous.routing_genes)
        previous_lightpaths_before = list(previous.lightpath_genes)
        random_before = random_state_digest()

        repaired = engine._mutate(current)

        self.assertEqual(random_before, random_state_digest())
        self.assertIsNot(repaired, current)
        self.assertIsNot(repaired.routing_genes, current.routing_genes)
        self.assertIsNot(repaired.lightpath_genes, current.lightpath_genes)
        self.assertEqual(current_routing_before, current.routing_genes)
        self.assertEqual(current_lightpaths_before, current.lightpath_genes)
        self.assertEqual(previous_routing_before, previous.routing_genes)
        self.assertEqual(previous_lightpaths_before, previous.lightpath_genes)
        self.assertEqual(routing, repaired.routing_genes)
        self.assertEqual(expected_lightpaths, repaired.lightpath_genes)

        repaired_evaluation = engine.evaluator.evaluate(repaired, previous)
        self.assertTrue(repaired_evaluation.feasible)
        self.assertEqual(0, repaired_evaluation.mbb_violations)


class TemporalCharacterizationTests(unittest.TestCase):
    def test_timestep_network_replaces_only_demands(self):
        network = create_network("small")
        demands = list(reversed(network.demands))
        timestep_network = _make_timestep_network(network, demands)

        self.assertIsNot(network, timestep_network)
        self.assertIs(demands, timestep_network.demands)
        self.assertIs(network.ip_nodes, timestep_network.ip_nodes)
        self.assertIs(network.fiber_links, timestep_network.fiber_links)
        self.assertIs(network.ip_links, timestep_network.ip_links)
        self.assertIs(network.demand_paths, timestep_network.demand_paths)
        self.assertIs(network.params, timestep_network.params)
        self.assertIs(network.optical_nodes, timestep_network.optical_nodes)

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
