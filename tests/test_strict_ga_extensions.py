"""Warm start, the capacity safety margin, churn adaptation and the bound.

Each defaults to off.  The tests that matter most are the ones proving that
"off" costs nothing: in particular that an empty warm start draws no random
numbers, since a single extra draw would shift every later decision.
"""

import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_eon import ObjectiveWeights, StrictChromosome, assign_hashes
from strict_ga import StrictGAConfig, StrictGAEngine

from tests.test_ga_refinement import threshold_instance
from tests.test_strict_pipeline import tiny_instance


def engine(instance, **overrides):
    config = StrictGAConfig(
        population_size=overrides.pop("population_size", 8),
        evaluation_budget=overrides.pop("evaluation_budget", 80),
        max_generations=overrides.pop("max_generations", 10),
        seed=overrides.pop("seed", 5),
        **overrides,
    )
    return StrictGAEngine(instance, config)


class CapacityMarginTests(unittest.TestCase):
    def legacy_required(self, instance, loads):
        return {
            arc: max(0, math.ceil((load - 1e-9) / instance.capacity))
            for arc, load in loads.items()
            if load > 1e-9
        }

    def test_zero_margin_matches_the_legacy_formula_exactly(self):
        import random

        instance = threshold_instance()
        engine_zero = engine(instance)
        rng = random.Random(3)
        for _ in range(300):
            loads = {arc: rng.uniform(0.0, 400.0) for arc in range(3)}
            self.assertEqual(
                self.legacy_required(instance, loads),
                engine_zero._required_from_loads(loads),
            )

    def test_zero_margin_keeps_the_tolerance_behaviour(self):
        instance = threshold_instance()  # capacity 80
        counts = engine(instance)._required_from_loads({0: 80.00000000000001})
        self.assertEqual({0: 1}, counts, "the 1e-9 tolerance must survive")

    def test_margin_provisions_headroom(self):
        instance = threshold_instance()  # capacity 80
        tight = engine(instance)._required_from_loads({0: 80.0})
        slack = engine(instance, capacity_safety_margin=0.2)._required_from_loads({0: 80.0})
        self.assertEqual({0: 1}, tight)
        # 80 / (80 * 0.8) = 1.25 -> two lightpaths.
        self.assertEqual({0: 2}, slack)

    def test_repair_and_the_surrogate_agree_at_any_margin(self):
        instance = threshold_instance()
        for margin in (0.0, 0.2):
            with self.subTest(margin=margin):
                built = engine(instance, capacity_safety_margin=margin)
                chrom = instance.baseline.copy()
                loads = built._route_loads(chrom)
                required = built._required_from_loads(loads)
                repaired = built._repair(chrom)
                counts = {}
                for gene in repaired.lightpaths:
                    counts[gene.ip_arc] = counts.get(gene.ip_arc, 0) + 1
                for arc, need in required.items():
                    self.assertGreaterEqual(counts.get(arc, 0), need)

    def test_margin_increases_the_lightpath_count_of_a_solution(self):
        instance = threshold_instance()
        lean = engine(instance).run()
        padded = engine(instance, capacity_safety_margin=0.3).run()
        self.assertGreaterEqual(
            padded.best_report.total_lightpaths, lean.best_report.total_lightpaths
        )

    def test_out_of_range_margin_raises(self):
        for margin in (-0.1, 1.0, 1.5):
            with self.subTest(margin=margin), self.assertRaises(ValueError):
                engine(threshold_instance(), capacity_safety_margin=margin)


class WarmStartTests(unittest.TestCase):
    def seeds(self, instance):
        seed = instance.baseline.copy()
        seed.routing_genes[1] = 1
        return (seed,)

    def test_an_empty_warm_start_consumes_no_random_draws(self):
        # The whole identity argument rests on this: one extra draw would
        # shift every subsequent decision in the run.
        instance = threshold_instance()
        plain = engine(instance)
        plain._initial_population()
        state_plain = plain.rng.getstate()

        explicit = engine(instance, warm_start_seeds=())
        explicit._initial_population()
        self.assertEqual(state_plain, explicit.rng.getstate())

    def test_seeds_enter_the_initial_population_repaired(self):
        instance = threshold_instance()
        built = engine(instance, warm_start_seeds=self.seeds(instance))
        population = built._initial_population()
        routes = [tuple(chrom.routing_genes) for chrom in population]
        self.assertIn((0, 1, 0), routes)
        for chrom in population:
            # Repair is a fixed point on an already-repaired chromosome, up to
            # gene ordering, which it does not preserve.
            self.assertEqual(
                instance.chromosome_key(chrom),
                instance.chromosome_key(built._repair(chrom)),
            )

    def test_a_duplicate_seed_is_inserted_only_once(self):
        instance = threshold_instance()
        duplicate = (instance.baseline.copy(), instance.baseline.copy())
        built = engine(instance, warm_start_seeds=duplicate)
        population = [built._repair(instance.baseline.copy())]
        seen = {instance.chromosome_key(population[0])}
        built._seed_warm_start(population, seen)
        # Both seeds equal the baseline already in the population.
        self.assertEqual(1, len(population))

    def test_distinct_seeds_are_all_inserted(self):
        instance = threshold_instance()
        first = instance.baseline.copy()
        first.routing_genes[1] = 1
        second = instance.baseline.copy()
        second.routing_genes[1] = 1
        second.routing_genes[0] = 0
        built = engine(instance, warm_start_seeds=(first,))
        population = [built._repair(instance.baseline.copy())]
        seen = {instance.chromosome_key(population[0])}
        built._seed_warm_start(population, seen)
        self.assertEqual(2, len(population))
        self.assertEqual((0, 1, 0), tuple(population[1].routing_genes))

    def test_a_warm_start_seed_may_become_the_incumbent_without_crashing(self):
        # "warm_start" is deliberately not an operator_stats key, so the
        # incumbent update must tolerate an unknown source.
        instance = threshold_instance()
        built = engine(instance, warm_start_seeds=self.seeds(instance))
        result = built.run()
        self.assertIsNotNone(result.best_report)
        self.assertNotIn("warm_start", result.operator_stats)

    def test_resume_ignores_warm_start_seeds(self):
        instance = threshold_instance()
        saved = {}
        config = StrictGAConfig(
            population_size=6,
            evaluation_budget=60,
            max_generations=4,
            seed=11,
            checkpoint_interval=1,
            checkpoint_callback=lambda state: saved.setdefault("state", state),
        )
        StrictGAEngine(instance, config).run()
        self.assertIn("state", saved)

        resumed = StrictGAEngine(
            instance, replace(config, warm_start_seeds=self.seeds(instance), checkpoint_callback=None)
        ).run(saved["state"])
        plain = StrictGAEngine(
            instance, replace(config, checkpoint_callback=None)
        ).run(saved["state"])
        self.assertEqual(plain.best_report.rank(), resumed.best_report.rank())
        self.assertEqual(plain.evaluations, resumed.evaluations)

    def test_final_population_is_retained_only_on_request(self):
        instance = threshold_instance()
        self.assertEqual([], engine(instance).run().final_population)
        retained = engine(instance, retain_final_population=True).run()
        self.assertEqual(8, len(retained.final_population))
        for chrom in retained.final_population:
            self.assertIsInstance(chrom, StrictChromosome)


class ChurnAdaptationTests(unittest.TestCase):
    def test_none_leaves_the_stagnation_ladder_untouched(self):
        instance = threshold_instance()
        plain = engine(instance)
        churned = engine(instance, churn_ratio=None)
        for stagnant in (0, 5, 20, 60, 120):
            for diversity in (0.1, 0.5, 0.9):
                with self.subTest(stagnant=stagnant, diversity=diversity):
                    self.assertEqual(
                        plain._adaptive_parameters(stagnant, diversity),
                        churned._adaptive_parameters(stagnant, diversity),
                    )
                    self.assertEqual(
                        plain._immigrant_count(stagnant, 0.1),
                        churned._immigrant_count(stagnant, 0.1),
                    )

    def test_churn_only_ever_raises_the_floor(self):
        instance = threshold_instance()
        plain = engine(instance)
        churned = engine(instance, churn_ratio=0.25)
        for stagnant in (0, 5, 20, 60, 120):
            for diversity in (0.1, 0.5, 0.9):
                base = plain._adaptive_parameters(stagnant, diversity)
                lifted = churned._adaptive_parameters(stagnant, diversity)
                with self.subTest(stagnant=stagnant, diversity=diversity):
                    self.assertGreaterEqual(lifted[0], base[0])
                    self.assertGreaterEqual(lifted[1], base[1])

    def test_churn_respects_the_hard_caps(self):
        instance = threshold_instance()
        built = engine(instance, churn_ratio=1.0, churn_mutation_gain=50.0, churn_immigrant_gain=50.0)
        mutation, immigrants = built._adaptive_parameters(0, 0.9)
        self.assertLessEqual(mutation, 0.95)
        self.assertLessEqual(immigrants, built.cfg.max_immigrant_fraction)

    def test_out_of_range_churn_is_clamped(self):
        instance = threshold_instance()
        high = engine(instance, churn_ratio=5.0)._adaptive_parameters(0, 0.9)
        one = engine(instance, churn_ratio=1.0)._adaptive_parameters(0, 0.9)
        self.assertEqual(one, high)
        low = engine(instance, churn_ratio=-1.0)._adaptive_parameters(0, 0.9)
        zero = engine(instance, churn_ratio=0.0)._adaptive_parameters(0, 0.9)
        self.assertEqual(zero, low)

    def test_the_immigrant_floor_opens_before_stagnation(self):
        instance = threshold_instance()
        self.assertEqual(0, engine(instance)._immigrant_count(0, 0.1))
        built = engine(
            instance, population_size=40, churn_ratio=0.5, churn_immigrant_floor=0.2
        )
        self.assertEqual(4, built._immigrant_count(0, 0.1))


class LowerBoundWiringTests(unittest.TestCase):
    def test_engine_reports_the_bound_and_its_source(self):
        built = engine(tiny_instance())
        self.assertEqual(1, built.lightpath_lower_bound)
        self.assertEqual("flow", built.lower_bound_source)
        result = built.run()
        self.assertEqual(1, result.lightpath_lower_bound)
        self.assertEqual("flow", result.lower_bound_source)

    def test_legacy_mode_restores_the_old_value(self):
        built = engine(tiny_instance(), lower_bound_mode="legacy")
        self.assertEqual(0, built.lightpath_lower_bound)
        self.assertEqual("reconfiguration", built.lower_bound_source)

    def test_weighted_objectives_do_not_certify_on_the_lightpath_bound(self):
        base = threshold_instance()
        weighted = replace(
            base,
            objective_weights=ObjectiveWeights(gamma=1.0),
            instance_hash="",
            initial_state_hash="",
        )
        assign_hashes(weighted)

        plain = engine(base, stop_on_bound=True).run()
        self.assertTrue(plain.objective_certified)

        built = engine(weighted, stop_on_bound=True)
        self.assertFalse(built._lightpath_only)
        result = built.run()
        # Reaching the lightpath bound is still reported, but it is no longer
        # a claim of rank-optimality once reconfiguration is priced in.
        self.assertFalse(result.objective_certified)
        self.assertIsNone(result.evaluations_to_bound)


if __name__ == "__main__":
    unittest.main()
