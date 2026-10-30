"""Chaining the GA across slots: z0 hand-off, rho policy and fallback."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import (
    RHO_UNLIMITED,
    DemandSpec,
    LightpathGene,
    ObjectiveWeights,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
)
from strict_ga import StrictGAConfig, StrictGAEngine
from strict_rolling import (
    STATUS_ABORTED,
    STATUS_HELD,
    STATUS_RELAXED,
    STATUS_SOLVED,
    RhoPolicy,
    RollingConfig,
    chain_instance,
    demand_churn,
    genes_from_allocations,
    rolling_fingerprint,
    run_rolling,
)
from strict_warm_start import (
    build_warm_start,
    closest_candidate,
    project_chromosome,
    project_previous_routes,
    warm_start_digest,
)


def chain_fixture(slot: int, extra: float = 0.0):
    """Three routers, two routes, demands that shift between slots.

    Slot 0 carries {a, b}; slot 1 keeps {b} and adds {c}, so a projection has
    one survivor, one departure and one newcomer to handle.
    """
    if slot == 0:
        demands = [DemandSpec("a", 0, 1, 70.0), DemandSpec("b", 0, 1, 30.0 + extra)]
    else:
        demands = [DemandSpec("b", 0, 1, 30.0 + extra), DemandSpec("c", 0, 1, 60.0)]
    paths = [[[0, 1], [0, 2, 1]] for _ in demands]
    instance = StrictInstance(
        parameters={
            "lightpathCapacityGbps": 50,
            "spectrumSlots": 16,
            "rhoLimit": 0,
            "pTransponder": 1,
        },
        optical_nodes=[0, 1, 2],
        optical_edges=[(0, 1, 1.0), (0, 2, 1.0), (2, 1, 1.0)],
        ip_nodes=[0, 1, 2],
        ip_to_optical={0: 0, 1: 1, 2: 2},
        ip_arcs=[(0, 1), (0, 2), (1, 2)],
        optical_paths=[[[0, 1]], [[0, 2]], [[1, 2]]],
        demands=demands,
        demand_paths=paths,
        baseline=StrictChromosome(
            [0] * len(demands),
            [LightpathGene(0, 0, 0), LightpathGene(0, 0, 1)],
        ),
    )
    assign_hashes(instance)
    return instance


def solve(instance, **overrides):
    config = StrictGAConfig(
        population_size=overrides.pop("population_size", 8),
        evaluation_budget=overrides.pop("evaluation_budget", 120),
        max_generations=overrides.pop("max_generations", 12),
        seed=overrides.pop("seed", 3),
        **overrides,
    )
    return StrictGAEngine(instance, config).run()


class WarmStartProjectionTests(unittest.TestCase):
    def test_surviving_demands_keep_their_path(self):
        previous = chain_fixture(0)
        chromosome = StrictChromosome([1, 1], list(previous.baseline.lightpaths))
        target = chain_fixture(1)
        projected = project_chromosome(previous, chromosome, target)
        # "b" used the detour and must keep it; "c" is new and takes the
        # shortest candidate.
        self.assertEqual(1, projected.routing_genes[0])
        self.assertEqual(0, projected.routing_genes[1])

    def test_previous_routes_are_keyed_by_demand_id(self):
        previous = chain_fixture(0)
        routes = project_previous_routes(previous, StrictChromosome([0, 1], []))
        self.assertEqual({"a": (0, 1), "b": (0, 2, 1)}, routes)

    def test_duplicate_demand_ids_are_rejected(self):
        previous = chain_fixture(0)
        clashing = replace(
            previous,
            demands=[previous.demands[0], previous.demands[0]],
            instance_hash="",
            initial_state_hash="",
        )
        assign_hashes(clashing)
        with self.assertRaises(ValueError):
            project_previous_routes(clashing, StrictChromosome([0, 0], []))

    def test_projection_across_different_arc_sets_is_refused(self):
        previous = chain_fixture(0)
        target = replace(
            chain_fixture(1),
            ip_arcs=[(0, 1), (0, 2)],
            optical_paths=[[[0, 1]], [[0, 2]]],
            instance_hash="",
            initial_state_hash="",
        )
        assign_hashes(target)
        with self.assertRaises(ValueError):
            project_chromosome(previous, previous.baseline, target)

    def test_closest_candidate_prefers_overlapping_hops(self):
        self.assertEqual(
            1, closest_candidate([0, 2, 1], [[0, 1], [0, 2, 1], [0, 3, 1]])
        )
        self.assertEqual(0, closest_candidate([0, 1], [[0, 1], [0, 2, 1]]))

    def test_unknown_default_route_policy_raises(self):
        previous = chain_fixture(0)
        with self.assertRaises(ValueError):
            project_chromosome(
                previous, previous.baseline, chain_fixture(1), default_route="random"
            )

    def test_build_warm_start_leads_with_the_incumbent(self):
        previous = chain_fixture(0)
        result = solve(previous)
        target = chain_fixture(1)
        seeds = build_warm_start(
            previous, result.best_chromosome, target, population=[], top_k=0
        )
        self.assertEqual(1, len(seeds))
        self.assertEqual(len(target.demands), len(seeds[0].routing_genes))

    def test_digest_is_order_independent(self):
        target = chain_fixture(1)
        a = StrictChromosome([0, 0], [LightpathGene(0, 0, 0)])
        b = StrictChromosome([1, 1], [LightpathGene(0, 0, 1)])
        self.assertEqual(
            warm_start_digest([a, b], target), warm_start_digest([b, a], target)
        )
        self.assertNotEqual(
            warm_start_digest([a], target), warm_start_digest([a, b], target)
        )


class ChainingTests(unittest.TestCase):
    def test_z0_is_built_from_allocations_not_raw_genes(self):
        """The single most consequential detail in the controller.

        ``baseline_signatures`` keeps only genes that carry a slot, and repair
        creates slot-less genes for the decoder to place.  Chaining the raw
        gene list would drop every one of those from z0, under-counting q-,
        under-spending rho and feeding the next slot a wrong |L|.
        """
        # 70 + 90 Gbps on the direct arc needs four 50 Gbps lightpaths while
        # z0 supplies two, so repair must invent the rest with no slot and
        # leave the decoder to place them.
        previous = chain_fixture(0, extra=60.0)
        engine = StrictGAEngine(previous, StrictGAConfig(evaluation_budget=10))
        chromosome = engine._repair(StrictChromosome([0, 0], []))
        slotless = [g for g in chromosome.lightpaths if g.slot_hint is None]
        self.assertTrue(slotless, "fixture must exercise slot-less genes")

        decoded = SpectrumDecoder(previous).decode(chromosome)
        report = StrictValidator(previous).evaluate(decoded)
        chained = chain_instance(
            chain_fixture(1),
            previous,
            chromosome,
            decoded,
            rho=5,
            slot_index=1,
            weights=ObjectiveWeights(),
        )
        self.assertEqual(
            report.total_lightpaths,
            sum(chained.baseline_signatures().values()),
            "every allocated lightpath must survive into z0",
        )
        self.assertEqual(
            len(chromosome.lightpaths), len(chained.baseline.lightpaths)
        )

    def test_genes_from_allocations_are_sorted_and_slotted(self):
        previous = chain_fixture(0)
        decoded = SpectrumDecoder(previous).decode(previous.baseline)
        genes = genes_from_allocations(decoded)
        self.assertTrue(all(g.slot_hint is not None for g in genes))
        keys = [(g.ip_arc, g.optical_path, g.slot_hint) for g in genes]
        self.assertEqual(sorted(keys), keys)

    def test_chaining_does_not_mutate_the_inputs(self):
        previous = chain_fixture(0)
        target = chain_fixture(1)
        before_hash = target.instance_hash
        before_params = dict(target.parameters)
        before_baseline = list(target.baseline.lightpaths)
        decoded = SpectrumDecoder(previous).decode(previous.baseline)
        chain_instance(
            target, previous, previous.baseline, decoded,
            rho=4, slot_index=1, weights=ObjectiveWeights(),
        )
        self.assertEqual(before_hash, target.instance_hash)
        self.assertEqual(before_params, target.parameters)
        self.assertEqual(before_baseline, target.baseline.lightpaths)

    def test_chained_instance_carries_previous_routes_for_survivors_only(self):
        previous = chain_fixture(0)
        target = chain_fixture(1)
        decoded = SpectrumDecoder(previous).decode(previous.baseline)
        chained = chain_instance(
            target, previous, previous.baseline, decoded,
            rho=4, slot_index=1, weights=ObjectiveWeights(),
        )
        self.assertEqual({"a", "b"}, set(chained.previous_routes))
        self.assertEqual(4, chained.rho)
        self.assertEqual(1, chained.slot_index)

    def test_churn_counts_survivors_arrivals_and_departures(self):
        churn = demand_churn(chain_fixture(0), chain_fixture(1))
        self.assertEqual(1, churn.surviving)
        self.assertEqual(1, churn.arrived)
        self.assertEqual(1, churn.departed)
        self.assertAlmostEqual(2 / 3, churn.l1_ratio)


def rolling_config(**overrides):
    ga = StrictGAConfig(
        population_size=overrides.pop("population_size", 8),
        evaluation_budget=overrides.pop("evaluation_budget", 150),
        max_generations=overrides.pop("max_generations", 15),
        seed=overrides.pop("seed", 3),
    )
    return RollingConfig(
        ga=ga, rho_policy=RhoPolicy(ratio=overrides.pop("ratio", 0.5)), **overrides
    )


class RollingLoopTests(unittest.TestCase):
    def instances(self, count=3):
        return [chain_fixture(min(n, 1), extra=n * 2.0) for n in range(count)]

    def test_bootstrap_is_unconstrained_and_excluded_from_the_results(self):
        result = run_rolling(self.instances(), rolling_config())
        self.assertTrue(result.outcomes[0].bootstrap)
        self.assertEqual(RHO_UNLIMITED, result.outcomes[0].rho)
        self.assertEqual(
            [1, 2], [outcome.slot_index for outcome in result.reported]
        )

    def test_rho_is_a_ceiling_fraction_of_the_previous_lightpath_count(self):
        config = rolling_config(ratio=0.5)
        result = run_rolling(self.instances(), config)
        for previous, current in zip(result.outcomes, result.outcomes[1:]):
            with self.subTest(slot=current.slot_index):
                import math

                self.assertEqual(
                    max(1, math.ceil(0.5 * previous.total_lightpaths)), current.rho
                )

    def test_the_chain_hands_each_solution_to_the_next_slot(self):
        result = run_rolling(self.instances(), rolling_config())
        for previous, current in zip(result.outcomes, result.outcomes[1:]):
            with self.subTest(slot=current.slot_index):
                self.assertEqual(
                    sorted(
                        (a.ip_arc, a.optical_path, a.slot)
                        for a in previous.decoded.allocations
                    ),
                    sorted(
                        (g.ip_arc, g.optical_path, g.slot_hint)
                        for g in current.instance.baseline.lightpaths
                    ),
                )

    def test_reconfiguration_stays_within_budget_on_reported_slots(self):
        result = run_rolling(self.instances(4), rolling_config())
        for outcome in result.reported:
            with self.subTest(slot=outcome.slot_index):
                if outcome.status == STATUS_SOLVED:
                    self.assertLessEqual(
                        outcome.report.reconfiguration_distance, outcome.rho
                    )

    def test_the_run_is_deterministic(self):
        first = run_rolling(self.instances(), rolling_config())
        second = run_rolling(self.instances(), rolling_config())
        self.assertEqual(first.chain_fingerprint, second.chain_fingerprint)
        self.assertEqual(
            [o.report.rank() for o in first.outcomes],
            [o.report.rank() for o in second.outcomes],
        )

    def test_each_slot_uses_a_distinct_random_stream(self):
        # A shared seed would correlate twelve searches over near-identical
        # warm-started populations.
        config = rolling_config()
        from strict_rolling import _slot_config

        seeds = {
            _slot_config(config, slot, None, ()).seed for slot in range(12)
        }
        self.assertEqual(12, len(seeds))

    def test_delta_zero_matches_an_unweighted_chain(self):
        plain = run_rolling(self.instances(), rolling_config())
        explicit = run_rolling(self.instances(), rolling_config(reroute_delta=0.0))
        self.assertEqual(
            [o.report.rank() for o in plain.outcomes],
            [o.report.rank() for o in explicit.outcomes],
        )

    def test_weighted_objectives_reach_the_reports(self):
        result = run_rolling(
            self.instances(), rolling_config(reroute_delta=2.0, reconfiguration_gamma=1.0)
        )
        for outcome in result.reported:
            with self.subTest(slot=outcome.slot_index):
                self.assertEqual(2.0, outcome.report.weights.delta)
                self.assertEqual(1.0, outcome.report.weights.gamma)


class FallbackTests(unittest.TestCase):
    def impossible(self):
        """A second slot that cannot be reconfigured inside rho."""
        first = chain_fixture(0)
        second = chain_fixture(1, extra=400.0)  # needs many more lightpaths
        return [first, second]

    def test_hold_keeps_the_previous_configuration_at_zero_reconfiguration(self):
        config = rolling_config(ratio=0.0, infeasible_policy="hold")
        config = replace(config, rho_policy=RhoPolicy(ratio=0.0, minimum=1))
        result = run_rolling(self.impossible(), config)
        held = result.outcomes[1]
        self.assertEqual(STATUS_HELD, held.status)
        self.assertEqual(0, held.report.reconfiguration_distance)
        self.assertEqual(0, held.report.added_lightpaths)
        self.assertEqual(0, held.report.removed_lightpaths)
        self.assertEqual([1], result.held_slots)
        self.assertTrue(held.notes)

    def test_hold_chains_from_a_configuration_that_was_actually_realised(self):
        config = replace(
            rolling_config(infeasible_policy="hold"),
            rho_policy=RhoPolicy(ratio=0.0, minimum=1),
        )
        result = run_rolling(self.impossible(), config)
        first, held = result.outcomes
        self.assertEqual(
            sorted((a.ip_arc, a.optical_path, a.slot) for a in first.decoded.allocations),
            sorted((a.ip_arc, a.optical_path, a.slot) for a in held.decoded.allocations),
        )

    def test_abort_stops_the_chain_and_records_where(self):
        config = replace(
            rolling_config(infeasible_policy="abort"),
            rho_policy=RhoPolicy(ratio=0.0, minimum=1),
        )
        result = run_rolling(self.impossible(), config)
        self.assertEqual(1, result.aborted_at)
        self.assertEqual(STATUS_ABORTED, result.outcomes[-1].status)
        self.assertEqual(2, len(result.outcomes))

    def test_no_slot_is_ever_reported_solved_while_infeasible(self):
        # The chain must never continue from a configuration that was not
        # realisable, under any policy.
        for policy in ("hold", "relax"):
            config = replace(
                rolling_config(infeasible_policy=policy),
                rho_policy=RhoPolicy(ratio=0.0, minimum=1),
            )
            result = run_rolling(self.impossible(), config)
            for outcome in result.outcomes:
                with self.subTest(policy=policy, slot=outcome.slot_index):
                    if outcome.status == STATUS_SOLVED:
                        self.assertTrue(outcome.report.feasible)

    def test_relax_falls_back_to_hold_when_every_retry_fails(self):
        config = replace(
            rolling_config(infeasible_policy="relax"),
            rho_policy=RhoPolicy(ratio=0.0, minimum=1),
            relax_rho_factor=1.0,  # retrying at the same budget cannot help
            max_relax_attempts=1,
        )
        result = run_rolling(self.impossible(), config)
        second = result.outcomes[1]
        self.assertEqual(STATUS_HELD, second.status)
        self.assertEqual(0, second.report.reconfiguration_distance)

    def test_relax_retries_with_a_larger_budget(self):
        config = replace(
            rolling_config(infeasible_policy="relax"),
            rho_policy=RhoPolicy(ratio=0.0, minimum=1),
            relax_rho_factor=1000.0,
            max_relax_attempts=1,
        )
        result = run_rolling(self.impossible(), config)
        second = result.outcomes[1]
        self.assertIn(second.status, {STATUS_RELAXED, STATUS_HELD})
        if second.status == STATUS_RELAXED:
            self.assertGreater(second.rho, 1)
            self.assertTrue(second.notes)

    def test_unknown_policy_raises(self):
        with self.assertRaises(ValueError):
            run_rolling(self.impossible(), rolling_config(infeasible_policy="guess"))


class FingerprintTests(unittest.TestCase):
    def instances(self):
        return [chain_fixture(0), chain_fixture(1)]

    def test_fingerprint_is_stable(self):
        instances = self.instances()
        self.assertEqual(
            rolling_fingerprint(instances, rolling_config()),
            rolling_fingerprint(instances, rolling_config()),
        )

    def test_fingerprint_tracks_every_knob_that_changes_the_answer(self):
        instances = self.instances()
        base = rolling_fingerprint(instances, rolling_config())
        variants = {
            "ratio": rolling_config(ratio=0.9),
            "delta": rolling_config(reroute_delta=1.0),
            "gamma": rolling_config(reconfiguration_gamma=1.0),
            "margin": rolling_config(capacity_safety_margin=0.1),
            "warm_start": rolling_config(warm_start=False),
            "policy": rolling_config(infeasible_policy="abort"),
            "seed": rolling_config(seed=99),
        }
        for name, config in variants.items():
            with self.subTest(knob=name):
                self.assertNotEqual(base, rolling_fingerprint(instances, config))

    def test_fingerprint_tracks_the_instances(self):
        base = rolling_fingerprint(self.instances(), rolling_config())
        other = rolling_fingerprint(
            [chain_fixture(0), chain_fixture(1, extra=5.0)], rolling_config()
        )
        self.assertNotEqual(base, other)


if __name__ == "__main__":
    unittest.main()
