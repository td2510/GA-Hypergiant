"""Transceivers, intra-PoP lightpaths, the weighted objective and the
undirected link model.

Every one of these defaults to off, and the identity tests below are the
evidence that "off" means byte-identical to the single-period model.
"""

import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_decoder import SpectrumDecoder, StrictValidator
from strict_eon import (
    DEFAULT_OBJECTIVE_WEIGHTS,
    LOCAL_SLOT,
    RHO_UNLIMITED,
    ConstraintReport,
    DecodedSolution,
    DemandSpec,
    LightpathAllocation,
    LightpathGene,
    ObjectiveWeights,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
    flow_lightpath_lower_bound,
    lightpath_lower_bound,
    reconfiguration_lightpath_lower_bound,
)

from tests.test_ga_refinement import threshold_instance
from tests.test_strict_pipeline import tiny_instance


def local_instance(*, transceivers=None):
    """Two routers on one optical node, plus a normal arc to a third PoP.

    ip_arcs[0] = (0, 1) is intra-PoP; ip_arcs[1] = (0, 2) crosses a fibre.
    """
    instance = StrictInstance(
        parameters={
            "lightpathCapacityGbps": 50,
            "spectrumSlots": 4,
            "rhoLimit": 8,
            "pTransponder": 1,
        },
        optical_nodes=[0, 1],
        optical_edges=[(0, 1, 1.0), (1, 0, 1.0)],
        ip_nodes=[0, 1, 2],
        ip_to_optical={0: 0, 1: 0, 2: 1},
        ip_arcs=[(0, 1), (0, 2)],
        optical_paths=[[[0]], [[0, 1]]],
        demands=[DemandSpec("d0", 0, 1, 40.0), DemandSpec("d1", 0, 2, 40.0)],
        demand_paths=[[[0, 1]], [[0, 2]]],
        baseline=StrictChromosome(
            [0, 0], [LightpathGene(0, 0, LOCAL_SLOT), LightpathGene(1, 0, 0)]
        ),
        transceivers=dict(transceivers or {}),
        local_arcs=frozenset({0}),
    )
    assign_hashes(instance)
    return instance


def undirected_instance():
    """One undirected link carrying traffic in both directions."""
    instance = StrictInstance(
        parameters={
            "lightpathCapacityGbps": 50,
            "spectrumSlots": 4,
            "rhoLimit": 8,
            "pTransponder": 1,
            "linkModel": "undirected",
        },
        optical_nodes=[0, 1],
        optical_edges=[(0, 1, 1.0)],
        ip_nodes=[0, 1],
        ip_to_optical={0: 0, 1: 1},
        ip_arcs=[(0, 1)],
        optical_paths=[[[0, 1]]],
        demands=[DemandSpec("fwd", 0, 1, 30.0), DemandSpec("bwd", 1, 0, 30.0)],
        demand_paths=[[[0, 1]], [[1, 0]]],
        baseline=StrictChromosome([0, 0], [LightpathGene(0, 0, 0)]),
    )
    assign_hashes(instance)
    return instance


def evaluate(instance, chromosome=None):
    chromosome = chromosome or instance.baseline
    decoder = SpectrumDecoder(instance)
    return StrictValidator(instance).evaluate(decoder.decode(chromosome))


class LocalLightpathTests(unittest.TestCase):
    """Regression for the intra-PoP decode failure.

    ``optical_edges_for`` returns an empty list for a single-node optical path,
    which the decoder used to treat as "no slot available".  Eleven of the
    dataset's seventy links are intra-PoP, so every solution would have been
    infeasible and no amount of search could have fixed it.
    """

    def test_intra_pop_lightpath_decodes_instead_of_failing(self):
        report = evaluate(local_instance())
        self.assertEqual(0, report.decode_failures)
        self.assertTrue(report.feasible)
        self.assertEqual(2, report.total_lightpaths)
        self.assertEqual(1, report.local_lightpaths)

    def test_a_newly_created_intra_pop_lightpath_also_decodes(self):
        instance = local_instance()
        # slot_hint None forces _assign_new rather than the z0 reuse branch.
        chromosome = StrictChromosome(
            [0, 0], [LightpathGene(0, 0, None), LightpathGene(1, 0, 0)]
        )
        decoded = SpectrumDecoder(instance).decode(chromosome)
        self.assertEqual(0, decoded.decode_failures)
        slots = {alloc.ip_arc: alloc.slot for alloc in decoded.allocations}
        self.assertEqual(LOCAL_SLOT, slots[0])

    def test_intra_pop_lightpath_holds_no_wavelength(self):
        instance = local_instance()
        instance.parameters["spectrumSlots"] = 1
        # Three local lightpaths on one slot-less arc: fine, because they never
        # touch a fibre.  Three on the normal arc would collide immediately.
        chromosome = StrictChromosome(
            [0, 0],
            [
                LightpathGene(0, 0, LOCAL_SLOT),
                LightpathGene(0, 0, LOCAL_SLOT),
                LightpathGene(0, 0, LOCAL_SLOT),
                LightpathGene(1, 0, 0),
            ],
        )
        report = evaluate(instance, chromosome)
        self.assertEqual(0, report.spectrum_violations)
        self.assertEqual(0, report.mbb_spectrum_violations)
        self.assertEqual(3, report.local_lightpaths)

    def test_intra_pop_lightpath_still_burns_two_transceivers(self):
        instance = local_instance(transceivers={0: 1, 1: 1, 2: 4})
        report = evaluate(instance)
        # Node 0 terminates both the local and the normal lightpath.
        self.assertEqual(1, report.transceiver_violations)
        self.assertFalse(report.feasible)

    def test_decoder_sanitises_a_sentinel_hint_on_a_normal_arc(self):
        # A bogus hint is a request, not a command: the decoder ignores it and
        # picks a real slot, so a mutation cannot poison the spectrum.
        instance = local_instance()
        chromosome = StrictChromosome(
            [0, 0], [LightpathGene(0, 0, LOCAL_SLOT), LightpathGene(1, 0, LOCAL_SLOT)]
        )
        decoded = SpectrumDecoder(instance).decode(chromosome)
        slots = {alloc.ip_arc: alloc.slot for alloc in decoded.allocations}
        self.assertEqual(LOCAL_SLOT, slots[0])
        self.assertIn(slots[1], range(instance.slots))
        self.assertTrue(StrictValidator(instance).evaluate(decoded).feasible)

    def test_validator_rejects_a_sentinel_slot_on_a_normal_arc(self):
        # Guard against anything that builds allocations without the decoder.
        instance = local_instance()
        forged = DecodedSolution(
            chromosome=instance.baseline,
            allocations=[
                LightpathAllocation(0, 0, LOCAL_SLOT),
                LightpathAllocation(1, 0, LOCAL_SLOT),
            ],
        )
        report = StrictValidator(instance).evaluate(forged)
        self.assertEqual(1, report.mapping_violations)
        self.assertFalse(report.feasible)


class TransceiverTests(unittest.TestCase):
    def test_no_limits_means_no_checking(self):
        instance = local_instance()
        self.assertFalse(instance.has_transceiver_limits)
        report = evaluate(instance)
        self.assertEqual(0, report.transceiver_violations)
        self.assertEqual(0, report.mbb_transceiver_violations)
        self.assertTrue(report.feasible)

    def test_a_router_over_its_limit_is_infeasible_and_scores(self):
        generous = evaluate(local_instance(transceivers={0: 9, 1: 9, 2: 9}))
        tight = evaluate(local_instance(transceivers={0: 1, 1: 9, 2: 9}))
        self.assertTrue(generous.feasible)
        self.assertFalse(tight.feasible)
        self.assertEqual(1, tight.transceiver_violations)
        self.assertEqual(1, tight.transceiver_excess)
        self.assertGreater(tight.violation_score, generous.violation_score)

    def test_mbb_peak_can_fail_while_both_endpoints_are_fine(self):
        # Adding a second lightpath on arc 1 is fine afterwards (2 <= 2), but
        # during the transition z0's lightpath coexists with it, so node 2
        # momentarily terminates two while only being allowed one.
        instance = local_instance(transceivers={0: 9, 1: 9, 2: 1})
        chromosome = StrictChromosome(
            [0, 0],
            [
                LightpathGene(0, 0, LOCAL_SLOT),
                LightpathGene(1, 0, 1),
            ],
        )
        report = evaluate(instance, chromosome)
        self.assertEqual(1, report.mbb_transceiver_violations)
        self.assertFalse(report.feasible)

    def test_the_mbb_transceiver_check_can_be_switched_off(self):
        # It is physically real but beyond the paper, whose make-before-break
        # section constrains only spectrum during the transition, so a run
        # must be able to reproduce the paper's model exactly.
        instance = local_instance(transceivers={0: 9, 1: 9, 2: 1})
        chromosome = StrictChromosome(
            [0, 0], [LightpathGene(0, 0, LOCAL_SLOT), LightpathGene(1, 0, 1)]
        )
        strict = evaluate(instance, chromosome)
        self.assertEqual(1, strict.mbb_transceiver_violations)
        self.assertFalse(strict.feasible)

        relaxed_instance = local_instance(transceivers={0: 9, 1: 9, 2: 1})
        relaxed_instance.parameters["mbbTransceiverCheck"] = False
        relaxed = evaluate(relaxed_instance, chromosome)
        self.assertEqual(0, relaxed.mbb_transceiver_violations)
        self.assertEqual(0, relaxed.mbb_transceiver_excess)
        # The steady state is still enforced; only the transient is dropped.
        self.assertEqual(
            strict.transceiver_violations, relaxed.transceiver_violations
        )

    def test_switching_it_off_does_not_disable_steady_state_limits(self):
        instance = local_instance(transceivers={0: 1, 1: 9, 2: 9})
        instance.parameters["mbbTransceiverCheck"] = False
        report = evaluate(instance)
        self.assertEqual(1, report.transceiver_violations)
        self.assertFalse(report.feasible)

    def test_limits_for_unknown_nodes_are_ignored(self):
        instance = local_instance(transceivers={99: 0})
        self.assertTrue(evaluate(instance).feasible)


class UndirectedLinkModelTests(unittest.TestCase):
    def test_both_directions_charge_the_same_arc(self):
        instance = undirected_instance()
        self.assertTrue(instance.is_undirected)
        lookup = instance.arc_lookup()
        self.assertEqual(lookup[(0, 1)], lookup[(1, 0)])

        report = evaluate(instance)
        # 30 + 30 = 60 Gbps on one 50 Gbps lightpath.
        self.assertEqual(1, report.capacity_violations)
        self.assertAlmostEqual(10.0, report.capacity_excess)

    def test_two_lightpaths_carry_the_combined_load(self):
        instance = undirected_instance()
        chromosome = StrictChromosome(
            [0, 0], [LightpathGene(0, 0, 0), LightpathGene(0, 0, 1)]
        )
        report = evaluate(instance, chromosome)
        self.assertEqual(0, report.capacity_violations)
        self.assertTrue(report.feasible)

    def _reversed_hop_instance(self, link_model):
        """Optical paths that traverse the canonical fibres backwards.

        The dataset lists each fibre once, but a lightpath may cross it in
        either direction, so hop (1, 0) must resolve to the fibre stored as
        (0, 1) -- and must contend for the same wavelength on it.
        """
        instance = StrictInstance(
            parameters={
                "lightpathCapacityGbps": 50,
                "spectrumSlots": 4,
                "rhoLimit": 8,
                "pTransponder": 1,
                "linkModel": link_model,
            },
            optical_nodes=[0, 1, 2],
            optical_edges=[(0, 1, 1.0), (1, 2, 1.0)],
            ip_nodes=[0, 1, 2],
            ip_to_optical={0: 2, 1: 1, 2: 0},
            ip_arcs=[(0, 1), (0, 2)],
            optical_paths=[[[2, 1]], [[2, 1, 0]]],
            demands=[DemandSpec("d", 0, 1, 10.0)],
            demand_paths=[[[0, 1]]],
            baseline=StrictChromosome(
                [0], [LightpathGene(0, 0, 0), LightpathGene(1, 0, 0)]
            ),
        )
        assign_hashes(instance)
        return instance

    def test_reversed_hops_resolve_to_the_canonical_fibre(self):
        undirected = self._reversed_hop_instance("undirected")
        self.assertEqual(
            [(1, 2)], undirected.optical_edges_for(LightpathAllocation(0, 0, 0))
        )
        directed = self._reversed_hop_instance("directed")
        self.assertEqual(
            [(2, 1)], directed.optical_edges_for(LightpathAllocation(0, 0, 0))
        )
        # The directed model does not recognise the backwards hop as a fibre.
        self.assertEqual(0, evaluate(undirected).mapping_violations)
        self.assertGreater(evaluate(directed).mapping_violations, 0)

    def test_opposite_directions_contend_for_the_same_wavelength(self):
        instance = self._reversed_hop_instance("undirected")
        # Both lightpaths cross fibre (1, 2) on slot 0.
        report = evaluate(instance)
        self.assertEqual(1, report.spectrum_violations)
        self.assertFalse(report.feasible)

        separated = StrictChromosome(
            [0], [LightpathGene(0, 0, 0), LightpathGene(1, 0, 1)]
        )
        self.assertEqual(0, evaluate(instance, separated).spectrum_violations)

    def test_directed_instances_keep_the_plain_lookup(self):
        instance = tiny_instance()
        self.assertFalse(instance.is_undirected)
        self.assertEqual(
            {arc: index for index, arc in enumerate(instance.ip_arcs)},
            instance.arc_lookup(),
        )


class RerouteTests(unittest.TestCase):
    def test_no_previous_routes_means_no_reroutes(self):
        self.assertEqual(0, evaluate(threshold_instance()).reroute_count)

    def test_only_demands_that_moved_are_counted(self):
        base = threshold_instance()
        previous = {
            demand.id: tuple(base.demand_paths[index][0])
            for index, demand in enumerate(base.demands)
        }
        instance = replace(base, previous_routes=previous, instance_hash="", initial_state_hash="")
        assign_hashes(instance)

        self.assertEqual(0, evaluate(instance).reroute_count)

        moved = instance.baseline.copy()
        moved.routing_genes[1] = 1  # "move" has a second candidate path
        self.assertEqual(1, evaluate(instance, moved).reroute_count)

    def test_new_demands_contribute_nothing(self):
        base = threshold_instance()
        instance = replace(
            base,
            previous_routes={"not-a-demand": (0, 1)},
            instance_hash="",
            initial_state_hash="",
        )
        assign_hashes(instance)
        self.assertEqual(0, evaluate(instance).reroute_count)

    def test_reroutes_never_affect_feasibility(self):
        base = threshold_instance()
        previous = {base.demands[1].id: (0, 2, 1)}
        instance = replace(
            base,
            previous_routes=previous,
            objective_weights=ObjectiveWeights(delta=5.0),
            instance_hash="",
            initial_state_hash="",
        )
        assign_hashes(instance)
        report = evaluate(instance)
        self.assertGreater(report.reroute_count, 0)
        self.assertTrue(report.feasible)
        self.assertEqual(
            evaluate(base).violation_score, report.violation_score
        )


def legacy_violation_score(report):
    """Verbatim copy of the pre-rolling expression."""
    return (
        report.flow_violations
        + report.capacity_violations
        + report.mapping_violations
        + report.spectrum_violations
        + report.mbb_spectrum_violations
        + report.mbb_capacity_violations
        + report.reconfiguration_violations
        + report.decode_failures
        + report.capacity_excess / 80.0
    )


def legacy_rank(report):
    """Verbatim copy of the pre-rolling expression."""
    if report.feasible:
        return (
            0.0,
            float(report.total_lightpaths),
            float(report.reconfiguration_distance),
            report.delay_cost,
        )
    return (
        1.0,
        legacy_violation_score(report),
        float(report.total_lightpaths),
        float(report.reconfiguration_distance),
    )


class ObjectiveIdentityTests(unittest.TestCase):
    def _grid(self):
        rng = random.Random(0)
        for _ in range(500):
            yield ConstraintReport(
                feasible=rng.random() < 0.5,
                total_lightpaths=rng.randint(0, 600),
                energy_cost=rng.uniform(0.0, 600.0),
                delay_cost=rng.uniform(0.0, 5000.0),
                flow_violations=rng.randint(0, 5),
                capacity_violations=rng.randint(0, 5),
                capacity_excess=rng.uniform(0.0, 900.0),
                mapping_violations=rng.randint(0, 5),
                spectrum_violations=rng.randint(0, 5),
                mbb_spectrum_violations=rng.randint(0, 5),
                mbb_capacity_violations=rng.randint(0, 5),
                reconfiguration_distance=rng.randint(0, 120),
                reconfiguration_violations=rng.randint(0, 5),
                decode_failures=rng.randint(0, 5),
                reroute_count=rng.randint(0, 50),
            )

    def test_default_weights_reproduce_the_legacy_rank_bit_for_bit(self):
        for report in self._grid():
            expected = legacy_rank(report)
            actual = report.rank()
            self.assertEqual(expected, actual)
            # repr of a float round-trips exactly in CPython, so this is a
            # bit-level assertion rather than a numeric comparison.
            self.assertEqual(repr(expected), repr(actual))

    def test_default_weights_reproduce_the_legacy_violation_score(self):
        for report in self._grid():
            self.assertEqual(
                repr(legacy_violation_score(report)), repr(report.violation_score)
            )

    def test_objective_cost_is_exactly_the_lightpath_count_by_default(self):
        for report in self._grid():
            self.assertEqual(
                repr(float(report.total_lightpaths)), repr(report.objective_cost)
            )

    def test_gamma_prices_reconfiguration(self):
        weights = ObjectiveWeights(gamma=2.0)
        cheap = ConstraintReport(True, 10, 10.0, 0.0, reconfiguration_distance=1, weights=weights)
        dear = ConstraintReport(True, 10, 10.0, 0.0, reconfiguration_distance=9, weights=weights)
        self.assertLess(cheap.rank(), dear.rank())
        self.assertEqual(12.0, cheap.objective_cost)

    def test_delta_prices_reroutes(self):
        weights = ObjectiveWeights(delta=3.0)
        settled = ConstraintReport(True, 10, 10.0, 0.0, reroute_count=0, weights=weights)
        churned = ConstraintReport(True, 10, 10.0, 0.0, reroute_count=4, weights=weights)
        self.assertLess(settled.rank(), churned.rank())
        self.assertEqual(22.0, churned.objective_cost)

    def test_weights_are_default_until_an_instance_sets_them(self):
        self.assertEqual(DEFAULT_OBJECTIVE_WEIGHTS, threshold_instance().objective_weights)
        self.assertTrue(DEFAULT_OBJECTIVE_WEIGHTS.is_lightpath_only)
        self.assertFalse(ObjectiveWeights(gamma=0.5).is_lightpath_only)


class LowerBoundTests(unittest.TestCase):
    def test_threshold_instance_bound_is_unchanged_at_three(self):
        instance = threshold_instance()
        self.assertEqual(3, reconfiguration_lightpath_lower_bound(instance))
        self.assertEqual(3, flow_lightpath_lower_bound(instance))
        bound, source = lightpath_lower_bound(instance)
        self.assertEqual(3, bound)
        self.assertEqual("tie", source)

    def test_flow_bound_dominates_when_demand_outgrows_the_initial_state(self):
        instance = tiny_instance()
        # z0 has one lightpath and rho=2, so the reconfiguration bound is 0 --
        # meaningless here, because the 80 Gbps demand needs one lightpath.
        self.assertEqual(0, reconfiguration_lightpath_lower_bound(instance))
        self.assertEqual(1, flow_lightpath_lower_bound(instance))
        bound, source = lightpath_lower_bound(instance)
        self.assertEqual(1, bound)
        self.assertEqual("flow", source)

    def test_legacy_mode_reproduces_the_old_value(self):
        instance = tiny_instance()
        self.assertEqual((0, "reconfiguration"), lightpath_lower_bound(instance, "legacy"))

    def test_unknown_mode_raises(self):
        with self.assertRaises(ValueError):
            lightpath_lower_bound(tiny_instance(), "best")

    def test_unlimited_rho_collapses_the_reconfiguration_bound(self):
        instance = threshold_instance()
        instance.parameters["rhoLimit"] = RHO_UNLIMITED
        self.assertEqual(0, reconfiguration_lightpath_lower_bound(instance))
        self.assertEqual((3, "flow"), lightpath_lower_bound(instance))

    def test_no_feasible_solution_may_beat_the_bound(self):
        for factory in (tiny_instance, threshold_instance):
            instance = factory()
            report = evaluate(instance)
            if report.feasible:
                bound, _ = lightpath_lower_bound(instance)
                self.assertGreaterEqual(report.total_lightpaths, bound)


class BaselineCacheTests(unittest.TestCase):
    def test_cache_returns_equal_counters_and_can_be_invalidated(self):
        instance = threshold_instance()
        first = instance.baseline_signatures()
        self.assertIs(first, instance.baseline_signatures())

        instance.baseline.lightpaths.append(LightpathGene(1, 0, 5))
        self.assertEqual(first, instance.baseline_signatures())  # still cached
        instance.invalidate_baseline_cache()
        refreshed = instance.baseline_signatures()
        self.assertNotEqual(first, refreshed)
        self.assertEqual(sum(first.values()) + 1, sum(refreshed.values()))

    def test_replace_starts_with_a_fresh_cache(self):
        instance = threshold_instance()
        instance.baseline_signatures()
        clone = replace(instance)
        self.assertIsNone(clone._baseline_cache)


if __name__ == "__main__":
    unittest.main()
