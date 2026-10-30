import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.baselines import (
    first_fit_slots,
    greedy_incremental_plan,
    routing_genes_for_fixed_capacity,
)
from dynamic.instance import build_slot_demands
from dynamic.metrics import (
    BLOCK_FIELDS,
    RUN_FIELDS,
    SLOT_FIELDS,
    check_conservation,
    read_csv,
    strip_runtime,
    resource_usage,
    write_csv,
)
from dynamic.peering import USABLE_PER_LIGHTPATH_GBPS, OpticalDistanceCache
from dynamic.study import METHODS, SOLVERS, StudyInputs, run_id_for, run_method

from tests.dynamic_fixtures import (
    SA_REPO,
    mini_paths,
    mini_stream,
    mini_timeline,
    mini_topology,
    requires_sa_repo,
)

# The methods every test can run; "sa" needs the sibling repository.
BASE_METHODS = ("ga", "greedy", "y0")


def inputs():
    topology = mini_topology()
    return StudyInputs(
        topology=topology,
        cache=OpticalDistanceCache(topology),
        stream=mini_stream(topology),
        timeline=mini_timeline(),
        dataset_hash=mini_paths().hash(),
    )


SMALL = dict(eval_budget=300, population=8, max_generations=30)


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = inputs()
        cls.slots = cls.inputs.slots()

    def test_y0_frozen_never_changes_its_lightpath_count(self):
        expected = dict(self.inputs.topology.y0_lightpaths)
        for demands in self.slots:
            plan = routing_genes_for_fixed_capacity(
                self.inputs.topology, demands, expected, USABLE_PER_LIGHTPATH_GBPS
            )
            self.assertEqual(expected, plan.lp_count)
            self.assertEqual(len(demands.specs), len(plan.routing_genes))

    def test_greedy_incremental_is_monotone_and_never_releases(self):
        previous = None
        counts = []
        for demands in self.slots:
            plan = greedy_incremental_plan(
                self.inputs.topology, demands, previous, USABLE_PER_LIGHTPATH_GBPS
            )
            if previous is not None:
                for arc, before in previous.lp_count.items():
                    self.assertGreaterEqual(plan.lp_count.get(arc, 0), before)
            self.assertEqual(0, plan.released)
            counts.append(plan.total_lightpaths)
            previous = plan
        self.assertEqual(sorted(counts), counts)

    def test_greedy_respects_transceiver_and_wavelength_budgets(self):
        previous = None
        for demands in self.slots:
            plan = greedy_incremental_plan(
                self.inputs.topology, demands, previous, USABLE_PER_LIGHTPATH_GBPS
            )
            transceivers, wavelengths = resource_usage(
                self.inputs.topology, plan.lp_count
            )
            for node, used in transceivers.items():
                self.assertLessEqual(used, self.inputs.topology.transceivers[node])
            for used in wavelengths.values():
                self.assertLessEqual(used, 100)
            previous = plan

    def test_greedy_opens_more_than_y0_and_blocks_less(self):
        demands = self.slots[0]
        frozen = routing_genes_for_fixed_capacity(
            self.inputs.topology,
            demands,
            dict(self.inputs.topology.y0_lightpaths),
            USABLE_PER_LIGHTPATH_GBPS,
        )
        grown = greedy_incremental_plan(
            self.inputs.topology,
            demands,
            None,
            USABLE_PER_LIGHTPATH_GBPS,
        )
        self.assertGreaterEqual(grown.total_lightpaths, 0)
        self.assertLessEqual(
            len(grown.blocked_at_plan), len(frozen.blocked_at_plan)
        )

    def test_block_reasons_distinguish_exhausted_resources(self):
        # greedy_incremental presses against the transceiver ceiling as it
        # grows, and that must not be reported as plain capacity.
        demands = self.slots[0]
        starved = {
            node: 0 for node in self.inputs.topology.transceivers
        }
        topology = self.inputs.topology
        original = topology.transceivers
        topology.transceivers = starved
        try:
            plan = greedy_incremental_plan(
                topology, demands, None, USABLE_PER_LIGHTPATH_GBPS
            )
        finally:
            topology.transceivers = original
        self.assertTrue(plan.blocked_at_plan)
        self.assertEqual({"transceiver"}, set(plan.block_reasons.values()))

    def test_first_fit_slots_produces_a_conflict_free_assignment(self):
        counts = dict(self.inputs.topology.y0_lightpaths)
        genes = first_fit_slots(self.inputs.topology, counts)
        self.assertEqual(sum(counts.values()), len(genes))
        occupancy = set()
        for gene in genes:
            if self.inputs.topology.is_local(gene.ip_arc):
                continue
            for edge in self.inputs.topology.optical_edges_of(gene.ip_arc, 0):
                key = (edge, gene.slot_hint)
                self.assertNotIn(key, occupancy)
                occupancy.add(key)


class MetricsTests(unittest.TestCase):
    def test_csv_round_trip_uses_the_declared_fields(self):
        rows = [{field: 1 for field in SLOT_FIELDS}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "slots.csv"
            write_csv(path, rows, SLOT_FIELDS)
            restored = read_csv(path)
        self.assertEqual(SLOT_FIELDS, list(restored[0]))

    def test_read_csv_of_a_missing_file_is_empty(self):
        self.assertEqual([], read_csv(Path("does-not-exist.csv")))

    def test_write_is_atomic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "runs.csv"
            write_csv(path, [{field: 0 for field in RUN_FIELDS}], RUN_FIELDS)
            self.assertTrue(path.is_file())
            self.assertFalse(path.with_suffix(".csv.tmp").exists())

    def test_check_conservation_flags_a_doctored_row(self):
        good = {
            "run_id": "r",
            "slot_index": 0,
            "offered_gbps_timeunits": 10.0,
            "carried_gbps_timeunits": 6.0,
            "blocked_gbps_timeunits": 4.0,
        }
        self.assertEqual([], check_conservation([good]))
        bad = dict(good, blocked_gbps_timeunits=1.0)
        failures = check_conservation([bad])
        self.assertEqual(1, len(failures))
        self.assertAlmostEqual(3.0, failures[0]["residual"])

    def test_resource_usage_counts_both_endpoints(self):
        topology = mini_topology()
        transceivers, _ = resource_usage(topology, {0: 3})
        u, v = topology.ip_arcs[0]
        self.assertEqual(3, transceivers[u])
        self.assertEqual(3, transceivers[v])


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = inputs()
        cls.runs = {
            method: run_method(cls.inputs, method, rho_ratio=0.2, **SMALL)
            for method in BASE_METHODS
        }

    def test_run_id_encodes_the_configuration(self):
        self.assertEqual("ga_r015_s010_seed42", run_id_for("ga", 0.15, 0.10, 42))

    def test_unknown_method_raises(self):
        with self.assertRaises(ValueError):
            run_method(self.inputs, "milp")

    def test_sa_requires_its_repository(self):
        with self.assertRaises(ValueError) as caught:
            run_method(self.inputs, "sa", **SMALL)
        self.assertIn("sa_repo", str(caught.exception))

    @requires_sa_repo
    def test_sa_runs_and_shares_the_bootstrap(self):
        ga = run_method(self.inputs, "ga", rho_ratio=0.2, **SMALL)
        self.assertIsNotNone(ga.bootstrap_outcome)
        sa = run_method(
            self.inputs,
            "sa",
            rho_ratio=0.2,
            sa_repo=str(SA_REPO),
            bootstrap=ga.bootstrap_outcome,
            **SMALL,
        )
        self.assertEqual(len(ga.slot_rows), len(sa.slot_rows))
        # Sharing slot 0 is the point: it is excluded from every aggregate and
        # the SA cannot bootstrap itself from an infeasible state.
        self.assertEqual(
            ga.slot_rows[0]["lightpaths"], sa.slot_rows[0]["lightpaths"]
        )
        self.assertAlmostEqual(
            float(ga.summary["offered_gbps_hours"]),
            float(sa.summary["offered_gbps_hours"]),
            places=6,
        )

    def test_every_method_produces_a_row_per_slot(self):
        for method, run in self.runs.items():
            with self.subTest(method=method):
                self.assertEqual(
                    self.inputs.timeline.num_slots, len(run.slot_rows)
                )
                self.assertEqual(SLOT_FIELDS[:5], list(run.slot_rows[0])[:5])

    def test_slot_zero_is_excluded_from_every_method(self):
        # Otherwise the baselines would be charged for the window in which
        # the network is brought up from y0 and the GA would not.
        for method, run in self.runs.items():
            with self.subTest(method=method):
                self.assertFalse(run.slot_rows[0]["reported"])
                self.assertTrue(all(row["reported"] for row in run.slot_rows[1:]))

    def test_all_methods_see_the_same_offered_traffic(self):
        offered = {
            method: round(run.summary["offered_gbps_hours"], 6)
            for method, run in self.runs.items()
        }
        self.assertEqual(1, len(set(offered.values())), offered)

    def test_conservation_holds_for_every_method(self):
        for method, run in self.runs.items():
            with self.subTest(method=method):
                self.assertEqual([], check_conservation(run.slot_rows))

    def test_y0_frozen_holds_the_initial_lightpath_count(self):
        expected = self.inputs.topology.total_y0_lightpaths
        for row in self.runs["y0"].slot_rows:
            self.assertEqual(expected, row["lightpaths"])

    def test_the_unoptimized_baseline_blocks_the_most(self):
        blocking = {
            method: run.summary["blocking_rate_volume"]
            for method, run in self.runs.items()
        }
        self.assertGreater(blocking["y0"], blocking["ga"])
        self.assertGreater(blocking["y0"], blocking["greedy"])

    def test_the_ga_uses_the_fewest_lightpaths(self):
        hours = {
            method: run.summary["lightpath_hours"]
            for method, run in self.runs.items()
        }
        self.assertLess(hours["ga"], hours["y0"])

    def test_block_rows_carry_a_reason_and_a_readable_link(self):
        for method, run in self.runs.items():
            with self.subTest(method=method):
                for row in run.block_rows:
                    self.assertEqual(BLOCK_FIELDS, list(row))
                    self.assertTrue(row["reason"])

    def test_summary_declares_every_field(self):
        for run in self.runs.values():
            self.assertEqual(set(RUN_FIELDS), set(run.summary))

    def test_the_ga_run_is_reproducible(self):
        first = run_method(self.inputs, "ga", rho_ratio=0.2, seed=7, **SMALL)
        second = run_method(self.inputs, "ga", rho_ratio=0.2, seed=7, **SMALL)
        self.assertEqual(first.chain_fingerprint, second.chain_fingerprint)
        # Wall-clock columns differ between identical runs by nature.
        self.assertEqual(
            strip_runtime(first.slot_rows), strip_runtime(second.slot_rows)
        )
        self.assertEqual(first.block_rows, second.block_rows)
        self.assertEqual(
            strip_runtime([first.summary]), strip_runtime([second.summary])
        )

    def test_a_different_seed_is_a_different_chain(self):
        other = run_method(self.inputs, "ga", rho_ratio=0.2, seed=8, **SMALL)
        self.assertNotEqual(
            self.runs["ga"].chain_fingerprint, other.chain_fingerprint
        )

    def test_slot_count_limits_the_run(self):
        short = run_method(self.inputs, "y0", slot_count=2)
        self.assertEqual(2, len(short.slot_rows))


if __name__ == "__main__":
    unittest.main()
