import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")

from dynamic.peering import OpticalDistanceCache
from dynamic.plots import (
    FIGURES,
    pick_runs,
    plot_blocking_breakdown,
    plot_gain_vs_initial,
    plot_method_comparison,
    plot_reconfiguration,
    plot_rho_sweep,
    plot_safety_pareto,
    plot_timeline,
    plot_timeline_methods,
    render_all,
)
from dynamic.study import StudyInputs, run_method

# "sa" needs the sibling repository; the plots do not care which solver ran.
PLOT_METHODS = ("ga", "greedy", "y0")

from tests.dynamic_fixtures import (
    mini_paths,
    mini_stream,
    mini_timeline,
    mini_topology,
)
from tests.snapshot_utils import tracked_artifact_hashes
from tests.test_cli_visualization_characterization import figure_signature


def vertical_markers(axis):
    """Count axvline-style lines: two points sharing one x value."""
    total = 0
    for line in axis.get_lines():
        xs = line.get_xdata()
        if len(xs) == 2 and xs[0] == xs[1]:
            total += 1
    return total


def study_rows():
    topology = mini_topology()
    inputs = StudyInputs(
        topology=topology,
        cache=OpticalDistanceCache(topology),
        stream=mini_stream(topology),
        timeline=mini_timeline(),
        dataset_hash=mini_paths().hash(),
    )
    slot_rows, run_rows = [], []
    for method in PLOT_METHODS:
        for ratio, margin in ((0.1, 0.0), (0.2, 0.1)):
            run = run_method(
                inputs,
                method,
                rho_ratio=ratio,
                safety_margin=margin,
                eval_budget=200,
                population=6,
                max_generations=15,
            )
            slot_rows.extend(run.slot_rows)
            run_rows.append(run.summary)
            if method != "ga":
                break
    return slot_rows, run_rows, inputs


class PlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slot_rows, cls.run_rows, cls.inputs = study_rows()
        cls.slots = cls.inputs.timeline.num_slots

    def test_every_plot_returns_none_on_empty_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.png"
            self.assertIsNone(plot_timeline([], path))
            self.assertIsNone(plot_timeline_methods([], path))
            self.assertIsNone(plot_method_comparison([], path))
            self.assertIsNone(plot_rho_sweep([], path))
            self.assertIsNone(plot_safety_pareto([], path))
            self.assertIsNone(plot_gain_vs_initial([], path))
            self.assertIsNone(plot_blocking_breakdown([], path))
            self.assertIsNone(plot_reconfiguration([], path))
            self.assertFalse(path.exists())

    def test_centrepiece_marks_every_reoptimization_instant(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "timeline.png"
            figure = plot_timeline(
                self.slot_rows, path, rho_ratio=0.1, y0_lightpaths=9
            )
        self.assertIsNotNone(figure)
        top, bottom = figure.axes[0], figure.axes[1]
        # One dashed line per re-optimization instant, on both panels.
        self.assertEqual(self.slots, vertical_markers(top))
        self.assertEqual(self.slots, vertical_markers(bottom))

    def test_centrepiece_has_a_throughput_curve_and_a_lightpath_step(self):
        with tempfile.TemporaryDirectory() as directory:
            figure = plot_timeline(
                self.slot_rows,
                Path(directory) / "timeline.png",
                rho_ratio=0.1,
                y0_lightpaths=9,
            )
        signature = figure_signature(figure)
        self.assertEqual(2, len(signature["axes"]))
        self.assertEqual("Lưu lượng (Gbps)", signature["axes"][0]["ylabel"])
        self.assertEqual("Số lightpath", signature["axes"][1]["ylabel"])
        self.assertEqual(
            "Thời gian quan sát (giờ)", signature["axes"][1]["xlabel"]
        )
        labels = set(signature["axes"][0]["legend_labels"]) | set(
            signature["axes"][1]["legend_labels"]
        )
        self.assertIn("Throughput", labels)
        self.assertIn("y⁰ ban đầu (9)", labels)

    def test_three_method_overlay_draws_one_curve_per_method(self):
        with tempfile.TemporaryDirectory() as directory:
            figure = plot_timeline_methods(
                self.slot_rows, Path(directory) / "methods.png", rho_ratio=0.1
            )
        self.assertIsNotNone(figure)
        labels = figure.axes[0].get_legend_handles_labels()[1]
        self.assertIn("GA (tái tối ưu)", labels)
        self.assertIn("y⁰ đóng băng (không tối ưu)", labels)
        self.assertIn("Tham lam tăng dần", labels)

    def test_sweeps_are_skipped_when_a_parameter_has_one_value(self):
        single = [row for row in self.run_rows if row["rho_ratio"] == 0.1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sweep.png"
            self.assertIsNone(plot_rho_sweep(single, path))
            self.assertIsNone(plot_safety_pareto(single, path))

    def test_sweeps_draw_when_there_are_several_values(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNotNone(
                plot_rho_sweep(self.run_rows, Path(directory) / "rho.png")
            )
            self.assertIsNotNone(
                plot_safety_pareto(self.run_rows, Path(directory) / "pareto.png")
            )

    def test_gain_chart_is_normalised_to_the_unoptimized_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            figure = plot_gain_vs_initial(
                self.run_rows, Path(directory) / "gain.png", rho_ratio=0.1
            )
        self.assertIsNotNone(figure)
        axis = figure.axes[0]
        self.assertEqual("So với y⁰ đóng băng (%)", axis.get_ylabel())
        self.assertEqual(
            ["Lightpath-giờ", "Lưu lượng bị chặn", "Lưu lượng chở được"],
            [label.get_text() for label in axis.get_xticklabels()],
        )

    def test_pick_runs_selects_one_run_per_method(self):
        chosen = pick_runs(self.slot_rows, rho_ratio=0.1)
        self.assertEqual({"ga", "greedy", "y0"}, set(chosen))
        for rows in chosen.values():
            self.assertEqual(self.slots, len(rows))

    def test_render_all_writes_files_and_leaves_tracked_art_alone(self):
        before = tracked_artifact_hashes()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            written = render_all(
                self.slot_rows, self.run_rows, output, rho_ratio=0.1, y0_lightpaths=9
            )
            self.assertEqual(set(FIGURES), set(written))
            for name in written:
                self.assertGreater((output / name).stat().st_size, 1000)
        self.assertEqual(before, tracked_artifact_hashes())


if __name__ == "__main__":
    unittest.main()
