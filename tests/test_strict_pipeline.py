import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import DemandSpec, LightpathGene, StrictChromosome, StrictInstance, assign_hashes
from strict_ga import StrictGAConfig, StrictGAEngine


def tiny_instance():
    instance = StrictInstance(
        parameters={"lightpathCapacityGbps": 80, "spectrumSlots": 2, "rhoLimit": 2, "pTransponder": 1},
        optical_nodes=[0, 1],
        optical_edges=[(0, 1, 1.0), (1, 0, 1.0)],
        ip_nodes=[0, 1],
        ip_to_optical={0: 0, 1: 1},
        ip_arcs=[(0, 1)],
        optical_paths=[[[0, 1], [0, 1]]],
        demands=[DemandSpec("d0", 0, 1, 80)],
        demand_paths=[[[0, 1]]],
        baseline=StrictChromosome([0], [LightpathGene(0, 0, 0)]),
    )
    assign_hashes(instance)
    return instance


class StrictPipelineTests(unittest.TestCase):
    def test_baseline_is_strict_mbb_feasible(self):
        instance = tiny_instance()
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(instance.baseline))
        self.assertTrue(report.feasible)
        self.assertEqual(0, report.reconfiguration_distance)

    def test_new_lightpath_cannot_reuse_old_slot_during_mbb(self):
        instance = tiny_instance()
        instance.parameters["spectrumSlots"] = 1
        # Different path id but the same fiber and slot.  Decoder must not
        # make it while z0 is still occupying that resource.
        chrom = StrictChromosome([0], [LightpathGene(0, 1, 0)])
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(chrom))
        self.assertFalse(report.feasible)
        self.assertGreater(report.decode_failures + report.mbb_spectrum_violations, 0)

    def test_ga_returns_a_valid_feasible_solution(self):
        instance = tiny_instance()
        result = StrictGAEngine(instance, StrictGAConfig(population_size=8, evaluation_budget=40, seed=7)).run()
        self.assertTrue(result.best_report.feasible)
        self.assertLessEqual(result.best_report.reconfiguration_distance, instance.rho)

    def test_cache_hits_do_not_consume_full_evaluation_budget(self):
        engine = StrictGAEngine(tiny_instance(), StrictGAConfig(population_size=4, evaluation_budget=5))
        engine.evaluate(engine.instance.baseline)
        engine.evaluate(engine.instance.baseline.copy())
        self.assertEqual(1, engine.evaluations)
        self.assertEqual(2, engine.evaluation_requests)
        self.assertEqual(1, engine.cache_hits)

    def test_cache_keeps_report_not_discarded_candidate_allocations(self):
        engine = StrictGAEngine(tiny_instance(), StrictGAConfig(population_size=4, evaluation_budget=5))
        engine.evaluate(engine.instance.baseline)
        cached = next(iter(engine.cache.values()))
        self.assertFalse(isinstance(cached, tuple))
        self.assertTrue(cached.feasible)

    def test_repair_prunes_surplus_lightpaths(self):
        instance = tiny_instance()
        engine = StrictGAEngine(instance, StrictGAConfig(population_size=4, evaluation_budget=5))
        surplus = StrictChromosome(
            [0],
            [LightpathGene(0, 0, 0), LightpathGene(0, 1, 1), LightpathGene(0, 0, None)],
        )
        repaired = engine._repair(surplus)
        self.assertEqual(1, len(repaired.lightpaths))
        self.assertEqual(LightpathGene(0, 0, 0), repaired.lightpaths[0])

    def test_generation_limit_is_exact_and_logged(self):
        result = StrictGAEngine(
            tiny_instance(),
            StrictGAConfig(population_size=4, evaluation_budget=None, max_generations=25, local_search_trials=0),
        ).run()
        self.assertEqual(25, result.generations)
        self.assertEqual(24, result.history[-1].generation)
        self.assertGreater(result.evaluation_requests, result.evaluations)


if __name__ == "__main__":
    unittest.main()
