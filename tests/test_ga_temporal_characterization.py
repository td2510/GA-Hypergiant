import contextlib
import io
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import (
    Chromosome,
    Demand,
    EvaluationResult,
    FiberLink,
    GAConfig,
    GAParams,
    IPLink,
    IPNode,
    NetworkData,
    OpticalNode,
)
import ga_operators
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
        self.assertIs(_copy_chromosome, ga_operators._copy_chromosome)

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


class MutationAndRepairCharacterizationTests(unittest.TestCase):
    def setUp(self):
        random_state = random.getstate()
        self.addCleanup(random.setstate, random_state)
        self.network = NetworkData(
            ip_nodes=[
                IPNode(0, "ip-0", 6, 0),
                IPNode(1, "ip-1", 6, 1),
                IPNode(2, "ip-2", 6, 2),
            ],
            fiber_links=[
                FiberLink(0, 1, 6, 12, 10.0),
                FiberLink(1, 2, 6, 12, 12.0),
                FiberLink(0, 2, 6, 12, 15.0),
            ],
            ip_links=[
                IPLink(0, 1, [[0, 1]]),
                IPLink(1, 2, [[1, 2]]),
                IPLink(0, 2, [[0, 2]]),
            ],
            demands=[Demand(0, 0, 2, 60.0)],
            demand_paths=[[[0, 2], [0, 1, 2]]],
            params=GAParams(
                lightpath_capacity=100.0,
                max_utilization=0.5,
                transceivers_per_node=6,
                wavelength_capacity=6,
                guardband=1,
                spectrum_slots=12,
                roadm_capacity=6,
                k_paths=2,
            ),
            optical_nodes=[
                OpticalNode(0, "optical-0"),
                OpticalNode(1, "optical-1"),
                OpticalNode(2, "optical-2"),
            ],
        )
        self.engine = GAEngine(self.network)

    def assert_independent_copy(self, source, result):
        self.assertIsNot(source, result)
        self.assertIsNot(source.routing_genes, result.routing_genes)
        self.assertIsNot(source.lightpath_genes, result.lightpath_genes)

    def test_fix_tx_reduces_overflow_without_consuming_rng(self):
        candidate = Chromosome([0], [4, 2, 3])
        original = Chromosome(
            list(candidate.routing_genes),
            list(candidate.lightpath_genes),
        )
        before = self.engine.evaluator.evaluate(candidate)
        random_before = random.getstate()

        repaired = self.engine._fix_tx(candidate)

        self.assertEqual(random_before, random.getstate())
        self.assertEqual(1, before.transceiver_violations)
        self.assertEqual({0: 1}, before.transceiver_overflow)
        self.assertEqual([3, 2, 3], repaired.lightpath_genes)
        self.assertEqual(original, candidate)
        self.assert_independent_copy(candidate, repaired)
        after = self.engine.evaluator.evaluate(repaired)
        self.assertTrue(after.feasible)
        self.assertEqual(0, after.transceiver_violations)

    def test_fix_cap_adds_required_lightpath_without_consuming_rng(self):
        candidate = Chromosome([0], [0, 0, 1])
        original = Chromosome(
            list(candidate.routing_genes),
            list(candidate.lightpath_genes),
        )
        before = self.engine.evaluator.get_capacity_violations(candidate)
        random_before = random.getstate()

        repaired = self.engine._fix_cap(candidate)

        self.assertEqual(random_before, random.getstate())
        self.assertEqual(
            [{
                "link_index": 2,
                "load": 60.0,
                "capacity": 50.0,
                "deficit": 10.0,
            }],
            before,
        )
        self.assertEqual([0, 0, 2], repaired.lightpath_genes)
        self.assertEqual(original, candidate)
        self.assert_independent_copy(candidate, repaired)
        after = self.engine.evaluator.evaluate(repaired)
        self.assertTrue(after.feasible)
        self.assertEqual(0, after.capacity_violations)

    def test_remove_lp_matches_choice_rng_and_preserves_feasibility(self):
        candidate = Chromosome([0], [1, 2, 3])
        original = Chromosome(
            list(candidate.routing_genes),
            list(candidate.lightpath_genes),
        )
        spare = self.engine.evaluator.get_spare_links(candidate)
        spare.sort(key=lambda item: -item["spare"])
        top = spare[:min(3, len(spare))]
        random.seed(123)
        start_state = random.getstate()
        selected = random.choice(top)["link_index"]
        expected_end_state = random.getstate()
        random.setstate(start_state)

        mutated = self.engine._remove_lp(candidate)

        expected = list(original.lightpath_genes)
        expected[selected] -= 1
        self.assertEqual(expected_end_state, random.getstate())
        self.assertEqual(expected, mutated.lightpath_genes)
        self.assertEqual(sum(original.lightpath_genes) - 1,
                         sum(mutated.lightpath_genes))
        self.assertEqual(original, candidate)
        self.assert_independent_copy(candidate, mutated)
        self.assertTrue(self.engine.evaluator.evaluate(mutated).feasible)

    def test_add_lp_matches_randint_rng_and_respects_limits(self):
        candidate = Chromosome([0], [1, 1, 2])
        original = Chromosome(
            list(candidate.routing_genes),
            list(candidate.lightpath_genes),
        )
        random.seed(234)
        start_state = random.getstate()
        selected = random.randint(0, len(candidate.lightpath_genes) - 1)
        expected_end_state = random.getstate()
        random.setstate(start_state)

        mutated = self.engine._add_lp(candidate)

        expected = list(original.lightpath_genes)
        expected[selected] += 1
        self.assertEqual(expected_end_state, random.getstate())
        self.assertEqual(expected, mutated.lightpath_genes)
        self.assertEqual(sum(original.lightpath_genes) + 1,
                         sum(mutated.lightpath_genes))
        self.assertEqual(original, candidate)
        self.assert_independent_copy(candidate, mutated)
        self.assertTrue(self.engine.evaluator.evaluate(mutated).feasible)

    def test_reroute_matches_rng_and_preserves_existing_lightpaths(self):
        candidate = Chromosome([0], [0, 0, 2])
        original = Chromosome(
            list(candidate.routing_genes),
            list(candidate.lightpath_genes),
        )
        random.seed(345)
        start_state = random.getstate()
        random.randint(0, 0)
        random.choice([1])
        shuffled_links = [0, 1, 2]
        random.shuffle(shuffled_links)
        expected_end_state = random.getstate()
        random.setstate(start_state)

        mutated = self.engine._reroute(candidate)

        self.assertEqual(expected_end_state, random.getstate())
        self.assertEqual([1], mutated.routing_genes)
        self.assertEqual([2, 2, 2], mutated.lightpath_genes)
        self.assertTrue(all(
            after >= before
            for before, after in zip(
                original.lightpath_genes,
                mutated.lightpath_genes,
            )
        ))
        self.assertEqual(original, candidate)
        self.assert_independent_copy(candidate, mutated)
        self.assertTrue(self.engine.evaluator.evaluate(mutated).feasible)

    def test_mutate_infeasible_dispatch_priority_and_fallback(self):
        candidate = Chromosome([0], [0, 0, 2])
        previous = Chromosome([0], [0, 0, 2])
        scenarios = [
            ("mbb", previous, EvaluationResult(
                feasible=False,
                mbb_violations=1,
                transceiver_violations=1,
                capacity_violations=1,
            )),
            ("tx_without_previous", None, EvaluationResult(
                feasible=False,
                mbb_violations=1,
                transceiver_violations=1,
                capacity_violations=1,
            )),
            ("tx", None, EvaluationResult(
                feasible=False,
                transceiver_violations=1,
                capacity_violations=1,
            )),
            ("cap", None, EvaluationResult(
                feasible=False,
                capacity_violations=1,
            )),
            ("fallback", None, EvaluationResult(feasible=False)),
        ]

        for expected_branch, previous_chromosome, evaluation in scenarios:
            with self.subTest(branch=expected_branch):
                engine = GAEngine(
                    self.network,
                    prev_chromosome=previous_chromosome,
                )
                markers = {
                    "mbb": object(),
                    "tx": object(),
                    "cap": object(),
                }
                random_before = random.getstate()
                with patch.object(
                    engine.evaluator,
                    "evaluate",
                    return_value=evaluation,
                ) as evaluate, patch.object(
                    engine,
                    "_fix_mbb",
                    return_value=markers["mbb"],
                ) as fix_mbb, patch.object(
                    engine,
                    "_fix_tx",
                    return_value=markers["tx"],
                ) as fix_tx, patch.object(
                    engine,
                    "_fix_cap",
                    return_value=markers["cap"],
                ) as fix_cap, patch(
                    "ga_engine.random.random",
                ) as mutation_roll:
                    actual = engine._mutate(candidate)

                evaluate.assert_called_once_with(candidate, previous_chromosome)
                mutation_roll.assert_not_called()
                self.assertEqual(random_before, random.getstate())
                selected = (
                    "tx" if expected_branch == "tx_without_previous"
                    else expected_branch
                )
                calls = {
                    "mbb": fix_mbb.call_count,
                    "tx": fix_tx.call_count,
                    "cap": fix_cap.call_count,
                }
                if selected == "fallback":
                    self.assertIs(candidate, actual)
                    self.assertEqual({"mbb": 0, "tx": 0, "cap": 0}, calls)
                else:
                    self.assertIs(markers[selected], actual)
                    self.assertEqual(
                        {
                            name: 1 if name == selected else 0
                            for name in ("mbb", "tx", "cap")
                        },
                        calls,
                    )

    def test_mutate_feasible_dispatch_thresholds(self):
        candidate = Chromosome([0], [0, 0, 2])
        scenarios = [
            (0.0, "remove"),
            (0.499999, "remove"),
            (0.5, "add"),
            (0.799999, "add"),
            (0.8, "reroute"),
            (0.999999, "reroute"),
        ]

        for roll, expected_branch in scenarios:
            with self.subTest(roll=roll):
                markers = {
                    "remove": object(),
                    "add": object(),
                    "reroute": object(),
                }
                with patch.object(
                    self.engine.evaluator,
                    "evaluate",
                    return_value=EvaluationResult(feasible=True),
                ) as evaluate, patch(
                    "ga_engine.random.random",
                    return_value=roll,
                ) as mutation_roll, patch.object(
                    self.engine,
                    "_remove_lp",
                    return_value=markers["remove"],
                ) as remove_lp, patch.object(
                    self.engine,
                    "_add_lp",
                    return_value=markers["add"],
                ) as add_lp, patch.object(
                    self.engine,
                    "_reroute",
                    return_value=markers["reroute"],
                ) as reroute:
                    actual = self.engine._mutate(candidate)

                evaluate.assert_called_once_with(candidate, None)
                mutation_roll.assert_called_once_with()
                self.assertIs(markers[expected_branch], actual)
                self.assertEqual(
                    {
                        "remove": 1 if expected_branch == "remove" else 0,
                        "add": 1 if expected_branch == "add" else 0,
                        "reroute": 1 if expected_branch == "reroute" else 0,
                    },
                    {
                        "remove": remove_lp.call_count,
                        "add": add_lp.call_count,
                        "reroute": reroute.call_count,
                    },
                )


class OperatorExtractionCharacterizationTests(unittest.TestCase):
    def test_operator_wrappers_forward_live_dependencies(self):
        network = create_network("small")
        engine = GAEngine(network)
        chrom = Chromosome(
            [0] * len(network.demands),
            [1] * len(network.ip_links),
        )
        sentinel = Chromosome([1], [2])
        cases = [
            (
                "_fix_mbb",
                "ga_operators.fix_mbb",
                lambda e: {
                    "evaluator": e.evaluator,
                    "prev": e.prev,
                    "n2l": e.n2l,
                },
            ),
            (
                "_fix_tx",
                "ga_operators.fix_tx",
                lambda e: {
                    "evaluator": e.evaluator,
                    "n2l": e.n2l,
                },
            ),
            (
                "_fix_cap",
                "ga_operators.fix_cap",
                lambda e: {
                    "evaluator": e.evaluator,
                    "net": e.net,
                    "n2l": e.n2l,
                },
            ),
            (
                "_remove_lp",
                "ga_operators.remove_lp",
                lambda e: {
                    "evaluator": e.evaluator,
                    "net": e.net,
                    "prev": e.prev,
                },
            ),
            (
                "_add_lp",
                "ga_operators.add_lp",
                lambda e: {
                    "net": e.net,
                    "prev": e.prev,
                    "n2l": e.n2l,
                },
            ),
            (
                "_reroute",
                "ga_operators.reroute",
                lambda e: {
                    "evaluator": e.evaluator,
                    "net": e.net,
                },
            ),
        ]

        for method_name, target, kwargs_for in cases:
            with self.subTest(method=method_name, phase="forward"):
                with patch(target, return_value=sentinel) as mocked:
                    result = getattr(engine, method_name)(chrom)
                self.assertIs(result, sentinel)
                mocked.assert_called_once()
                args, kwargs = mocked.call_args
                self.assertEqual(1, len(args))
                self.assertIs(chrom, args[0])
                for key, value in kwargs_for(engine).items():
                    self.assertIs(value, kwargs[key])

        class DummyNet:
            pass

        class DummyEvaluator:
            def evaluate(self, *args, **kwargs):
                raise AssertionError("dummy evaluator should not evaluate")

        engine.net = DummyNet()
        engine.evaluator = DummyEvaluator()
        engine.prev = Chromosome([9], [9])
        engine.n2l = {0: [0]}

        for method_name, target, kwargs_for in cases:
            with self.subTest(method=method_name, phase="live"):
                with patch(target, return_value=sentinel) as mocked:
                    getattr(engine, method_name)(chrom)
                _, kwargs = mocked.call_args
                for key, value in kwargs_for(engine).items():
                    self.assertIs(value, kwargs[key])

        with patch("ga_operators.mutate", return_value=sentinel) as mocked:
            result = engine._mutate(chrom)
        self.assertIs(result, sentinel)
        _, kwargs = mocked.call_args
        self.assertIs(engine.evaluator, kwargs["evaluator"])
        self.assertIs(engine.prev, kwargs["prev"])
        # Bound methods are recreated on each attribute access, so compare
        # the underlying function and bound instance rather than object identity.
        for name in ("fix_mbb", "fix_tx", "fix_cap", "remove_lp", "add_lp", "reroute"):
            callback = kwargs[name]
            method = getattr(engine, f"_{name}")
            self.assertIs(engine, callback.__self__)
            self.assertIs(method.__func__, callback.__func__)

    def test_next_generation_uses_subclass_mutate_override(self):
        network = create_network("small")
        config = GAConfig(
            population_size=4,
            elite_ratio=0.25,
            mutation_rate=1.0,
            crossover_rate=0.0,
        )

        class TrackingEngine(GAEngine):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.mutate_calls = 0

            def _mutate(self, chrom):
                self.mutate_calls += 1
                return chrom

        engine = TrackingEngine(network, config)
        routing = [0] * len(network.demands)
        lightpaths = [1] * len(network.ip_links)
        scored = []
        for _ in range(config.population_size):
            chromosome = Chromosome(list(routing), list(lightpaths))
            scored.append((chromosome, engine.evaluator.evaluate(chromosome)))
        scored.sort(key=lambda item: item[1].fitness)

        with patch(
            "ga_operators.mutate",
            side_effect=AssertionError("operators.mutate must not be called"),
        ):
            next_population = engine._next_generation(scored)

        self.assertEqual(config.population_size, len(next_population))
        self.assertGreaterEqual(
            engine.mutate_calls,
            config.population_size - max(1, int(config.population_size * config.elite_ratio)),
        )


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
