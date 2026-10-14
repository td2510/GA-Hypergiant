import copy
import csv
from dataclasses import asdict
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import DemandSpec, LightpathGene, StrictChromosome, StrictInstance, assign_hashes
from strict_ga import StrictGAConfig, StrictGAEngine
from ga_refinement import IMPLEMENTATION_FILES, file_hash, fingerprint, implementation_hashes, validate_sa_sources


def threshold_instance(grouped=False):
    arcs = [(0, 1), (0, 2), (2, 1)]
    if grouped:
        demands = [
            DemandSpec("fixed-direct", 0, 1, 79),
            DemandSpec("move-a", 0, 1, 3),
            DemandSpec("move-b", 0, 1, 3),
            DemandSpec("fixed-detour", 0, 1, 74),
        ]
        paths = [
            [[0, 1]],
            [[0, 1], [0, 2, 1]],
            [[0, 1], [0, 2, 1]],
            [[0, 2, 1]],
        ]
        routing = [0, 0, 0, 0]
    else:
        demands = [
            DemandSpec("fixed-direct", 0, 1, 78),
            DemandSpec("move", 0, 1, 3),
            DemandSpec("fixed-detour", 0, 1, 77),
        ]
        paths = [[[0, 1]], [[0, 1], [0, 2, 1]], [[0, 2, 1]]]
        routing = [0, 0, 0]
    instance = StrictInstance(
        parameters={"lightpathCapacityGbps": 80, "spectrumSlots": 8, "rhoLimit": 1, "pTransponder": 1},
        optical_nodes=[0, 1, 2],
        optical_edges=[(0, 1, 1), (0, 2, 1), (2, 1, 1)],
        ip_nodes=[0, 1, 2],
        ip_to_optical={0: 0, 1: 1, 2: 2},
        ip_arcs=arcs,
        optical_paths=[[[0, 1]], [[0, 2]], [[2, 1]]],
        demands=demands,
        demand_paths=paths,
        baseline=StrictChromosome(
            routing,
            [
                LightpathGene(0, 0, 0),
                LightpathGene(0, 0, 1),
                LightpathGene(1, 0, 2),
                LightpathGene(2, 0, 3),
            ],
        ),
    )
    assign_hashes(instance)
    return instance


class GARefinementTests(unittest.TestCase):
    def test_checkpoint_fingerprint_covers_current_implementation(self):
        instance = threshold_instance()
        hashes = implementation_hashes()
        self.assertEqual(set(IMPLEMENTATION_FILES), set(hashes))
        self.assertTrue(all(len(value) == 64 for value in hashes.values()))
        current = fingerprint(instance, "complete", 42, 100, 20, 1000, (80, 100))
        self.assertEqual(64, len(current))

    def test_budget_repair_restores_surplus_baseline_lightpaths(self):
        instance = threshold_instance()
        instance.parameters["rhoLimit"] = 0
        engine = StrictGAEngine(instance, StrictGAConfig(profile="budget_repair", evaluation_budget=10))
        candidate = instance.baseline.copy()
        candidate.routing_genes[1] = 1
        repaired = engine._repair(candidate)
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(repaired))
        self.assertEqual(len(instance.baseline.lightpaths), len(repaired.lightpaths))
        self.assertTrue(report.feasible)
        self.assertEqual(0, report.reconfiguration_distance)

    def test_lightpath_balance_and_certified_lower_bound_identity(self):
        instance = threshold_instance()
        engine = StrictGAEngine(instance, StrictGAConfig(profile="guided", evaluation_budget=20, seed=4))
        child = engine._repair(engine._mutate_guided(instance.baseline))
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(child))
        initial = len(instance.baseline.lightpaths)
        self.assertTrue(report.feasible)
        self.assertEqual(report.total_lightpaths,
                         initial + report.added_lightpaths - report.removed_lightpaths)
        self.assertLessEqual(report.added_lightpaths + report.removed_lightpaths, instance.rho)
        self.assertGreaterEqual(report.total_lightpaths, max(0, initial - instance.rho))

    def test_repair_that_requires_additions_beyond_rho_stays_infeasible(self):
        instance = StrictInstance(
            parameters={"lightpathCapacityGbps": 80, "spectrumSlots": 8, "rhoLimit": 0, "pTransponder": 1},
            optical_nodes=[0, 1, 2], optical_edges=[(0, 1, 1), (0, 2, 1), (2, 1, 1)],
            ip_nodes=[0, 1, 2], ip_to_optical={0: 0, 1: 1, 2: 2},
            ip_arcs=[(0, 1), (0, 2), (2, 1)],
            optical_paths=[[[0, 1]], [[0, 2]], [[2, 1]]],
            demands=[DemandSpec("d", 0, 1, 80)],
            demand_paths=[[[0, 1], [0, 2, 1]]],
            baseline=StrictChromosome([0], [LightpathGene(0, 0, 0)]),
        )
        assign_hashes(instance)
        # The alternate route needs two new allocations.  Restoring z0 cannot
        # erase those additions, so rho=0 remains violated after repair.
        candidate = StrictChromosome([1], [])
        repaired = StrictGAEngine(
            instance, StrictGAConfig(profile="budget_repair", evaluation_budget=10)
        )._repair(candidate)
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(repaired))
        self.assertFalse(report.feasible)
        self.assertGreater(report.reconfiguration_violations + report.decode_failures, 0)

    def test_capacity_rounding_respects_validator_tolerance(self):
        instance = threshold_instance()
        instance.demands[0] = type(instance.demands[0])("fixed-direct", 0, 1, 80.0 + 5e-10)
        instance.demands[1] = type(instance.demands[1])("move", 0, 1, 0.0)
        instance.demands[2] = type(instance.demands[2])("fixed-detour", 0, 1, 0.0)
        engine = StrictGAEngine(instance, StrictGAConfig(profile="budget_repair", evaluation_budget=10))
        self.assertEqual(1, engine._required_counts(instance.baseline)[0])

    def test_guided_mutation_crosses_capacity_threshold(self):
        instance = threshold_instance()
        engine = StrictGAEngine(instance, StrictGAConfig(profile="guided", evaluation_budget=20, seed=4))
        child = engine._repair(engine._mutate_guided(instance.baseline))
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(child))
        self.assertTrue(report.feasible)
        self.assertEqual(3, report.total_lightpaths)
        self.assertEqual(1, report.reconfiguration_distance)

    def test_lightpath_move_uses_incremental_loads_and_reduces_one_lightpath(self):
        instance = threshold_instance()
        engine = StrictGAEngine(instance, StrictGAConfig(profile="lightpath_move", evaluation_budget=20, seed=4))
        before = engine._route_loads(instance.baseline)
        child = engine._mutate_lightpath_move(instance.baseline)
        # The targeted incremental accounting must agree with a full route
        # load recomputation; it is never a substitute for strict validation.
        incremental = engine._incremental_loads(before, 1, 0, child.routing_genes[1])
        self.assertEqual(engine._route_loads(child), incremental)
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(engine._repair(child)))
        self.assertTrue(report.feasible)
        self.assertEqual(3, report.total_lightpaths)

    def test_beam_search_can_coordinate_two_threshold_moves(self):
        instance = threshold_instance(grouped=True)
        engine = StrictGAEngine(instance, StrictGAConfig(profile="lightpath_beam", evaluation_budget=30, seed=7))
        child = engine._mutate_beam_search(instance.baseline)
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(engine._repair(child)))
        self.assertTrue(report.feasible)
        self.assertEqual(3, report.total_lightpaths)
        self.assertGreater(engine.operator_stats["beam_search"]["proposals"], 0)

    def test_lightpath_profiles_keep_resource_crossover_and_complete_unchanged(self):
        instance = threshold_instance(grouped=True)
        first, second = instance.baseline.copy(), instance.baseline.copy()
        second.routing_genes[1:3] = [1, 1]
        for profile in ("lightpath_move", "lightpath_beam"):
            engine = StrictGAEngine(instance, StrictGAConfig(profile=profile, evaluation_budget=20, seed=11))
            children = engine._crossover(first, second)
            self.assertEqual(first, instance.baseline)
            self.assertEqual(2, len(children))

    def test_grouped_mutation_combines_two_neutral_single_moves(self):
        instance = threshold_instance(grouped=True)
        engine = StrictGAEngine(instance, StrictGAConfig(profile="grouped", evaluation_budget=20, seed=7))
        single = instance.baseline.copy()
        single.routing_genes[1] = 1
        self.assertEqual(4, sum(engine._required_counts(single).values()))
        child = engine._repair(engine._mutate_grouped(instance.baseline))
        report = StrictValidator(instance).evaluate(SpectrumDecoder(instance).decode(child))
        self.assertTrue(report.feasible)
        self.assertEqual(3, report.total_lightpaths)

    def test_resource_crossover_is_seeded_and_does_not_modify_parents(self):
        instance = threshold_instance(grouped=True)
        first = instance.baseline.copy()
        second = instance.baseline.copy()
        second.routing_genes[1:3] = [1, 1]
        first_before, second_before = copy.deepcopy(first), copy.deepcopy(second)
        config = StrictGAConfig(profile="resource_crossover", evaluation_budget=20, seed=11)
        children_a = StrictGAEngine(instance, config)._resource_crossover(first, second)
        children_b = StrictGAEngine(instance, config)._resource_crossover(first, second)
        self.assertEqual(children_a, children_b)
        self.assertEqual(first_before, first)
        self.assertEqual(second_before, second)

    def test_diversity_reports_routes_separately_from_optical_genes(self):
        instance = threshold_instance()
        engine = StrictGAEngine(instance, StrictGAConfig(profile="complete", evaluation_budget=20))
        optical_only = instance.baseline.copy()
        optical_only.lightpaths[0] = LightpathGene(0, 0, 7)
        combined, unique, routing, lightpaths = engine._diversity_metrics([instance.baseline, optical_only])
        self.assertEqual(1.0, unique)
        self.assertEqual(0.0, routing)
        self.assertGreater(lightpaths, 0.0)
        self.assertAlmostEqual(0.3 * lightpaths, combined)

    def test_optimality_certificate_matches_lower_bound(self):
        instance = threshold_instance()
        result = StrictGAEngine(
            instance,
            StrictGAConfig(profile="guided", evaluation_budget=100, max_generations=100,
                           stop_on_bound=True, seed=9),
        ).run()
        self.assertTrue(result.best_report.feasible)
        self.assertTrue(result.optimality_certified)
        self.assertEqual(3, result.lightpath_lower_bound)
        self.assertEqual(0, result.gap_to_lower_bound)
        self.assertEqual("optimal_bound", result.stop_reason)
        self.assertIsNotNone(result.evaluations_to_bound)

    def test_elitism_keeps_feasible_incumbent_lightpaths_nonincreasing(self):
        result = StrictGAEngine(
            threshold_instance(grouped=True),
            StrictGAConfig(profile="complete", population_size=8, evaluation_budget=100,
                           max_generations=100, guided_seed_budget=8, seed=19),
        ).run()
        values = [item.best_lightpaths for item in result.history if item.best_lightpaths is not None]
        self.assertTrue(values)
        self.assertTrue(all(after <= before for before, after in zip(values, values[1:])))

    def test_resume_state_preserves_deterministic_result(self):
        instance = threshold_instance(grouped=True)
        saved = []
        def capture(state):
            saved.append(copy.deepcopy(state))

        cfg = StrictGAConfig(profile="complete", population_size=8, evaluation_budget=80,
                             max_generations=100, guided_seed_budget=8,
                             checkpoint_interval=2, checkpoint_callback=capture, seed=21)
        uninterrupted = StrictGAEngine(instance, cfg).run()
        self.assertTrue(saved)
        resume_cfg = copy.copy(cfg)
        resume_cfg.checkpoint_callback = None
        resumed = StrictGAEngine(instance, resume_cfg).run(saved[0])
        self.assertEqual(uninterrupted.evaluations, resumed.evaluations)
        self.assertEqual(uninterrupted.best_report.rank(), resumed.best_report.rank())
        self.assertEqual(uninterrupted.best_chromosome, resumed.best_chromosome)

    def test_sa_import_is_hash_checked_validated_and_immutable(self):
        instance = threshold_instance()
        decoded = SpectrumDecoder(instance).decode(instance.baseline)
        report = StrictValidator(instance).evaluate(decoded)
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / "best_solutions").mkdir()
            with (source / "runs.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["algorithm", "num_demands", "seed",
                    "instance_hash", "initial_state_hash", "lightpaths", "feasible", "full_evaluations"])
                writer.writeheader()
                writer.writerow({"algorithm": "SA", "num_demands": 1, "seed": 1042,
                    "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
                    "lightpaths": report.total_lightpaths, "feasible": True, "full_evaluations": 33409})
            (source / "benchmark_manifest.json").write_text("{}", encoding="utf-8")
            payload = {
                "run": {}, "routing_genes": instance.baseline.routing_genes,
                "lightpath_genes": [asdict(gene) for gene in instance.baseline.lightpaths],
                "allocations": [asdict(allocation) for allocation in decoded.allocations],
                "constraint_report": report.as_dict(),
            }
            solution = source / "best_solutions" / "sa_1d_seed_1042.json"
            solution.write_text(json.dumps(payload), encoding="utf-8")
            before = {path: file_hash(path) for path in (source / "runs.csv", source / "benchmark_manifest.json", solution)}
            rows, payloads, hashes = validate_sa_sources(source, {1: instance})
            after = {path: file_hash(path) for path in before}
            self.assertEqual(before, after)
            self.assertEqual(1, len(rows))
            self.assertIn(1, payloads)
            self.assertEqual(3, len(hashes))

            rows_file = source / "runs.csv"
            text = rows_file.read_text(encoding="utf-8").replace(instance.instance_hash, "bad-hash")
            rows_file.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                validate_sa_sources(source, {1: instance})


if __name__ == "__main__":
    unittest.main()
