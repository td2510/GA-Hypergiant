import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import EvaluationResult, GAResult, GenerationRecord, TimestepResult
from network import create_network
from visualization import (
    plot_batch,
    plot_ga_convergence,
    plot_mbb,
    plot_network,
    plot_temporal,
    plot_transceivers,
)

from tests.snapshot_utils import assert_snapshot, tracked_artifact_hashes


def fixed_ga_result():
    evaluation = EvaluationResult(
        fitness=12.5,
        total_lightpaths=10,
        latency_cost=25.0,
        transceiver_usage={0: 4, 1: 5, 2: 3},
        transceiver_overflow={1: 1},
        mbb_peak_usage={0: 5, 1: 6, 2: 4},
        link_loads={"0-1": {"fwd": 40.0, "bwd": 10.0}},
        feasible=False,
        transceiver_violations=1,
    )
    history = [
        GenerationRecord(0, 20.0, 25.0, 0.25, 14, 2, 1, 0),
        GenerationRecord(1, 12.5, 18.0, 0.75, 10, 1, 0, 0),
    ]
    return GAResult(12.5, None, evaluation, history, 1, False, "fixture")


def fixed_temporal_results():
    return [
        TimestepResult(0, 12.5, 10, True),
        TimestepResult(
            1,
            14.0,
            11,
            False,
            mbb_feasible=False,
            mbb_peak_usage={0: 5, 1: 6, 2: 4},
            reconfig_count=2,
            reconfig_penalty=10.0,
        ),
    ]


def figure_signature(figure):
    return {
        "size": list(figure.get_size_inches()),
        "axes": [
            {
                "title": axis.get_title(),
                "xlabel": axis.get_xlabel(),
                "ylabel": axis.get_ylabel(),
                "line_count": len(axis.lines),
                "patch_count": len(axis.patches),
                "legend_labels": axis.get_legend_handles_labels()[1],
            }
            for axis in figure.axes
        ],
    }


class CliCharacterizationTests(unittest.TestCase):
    def test_help_output(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--help"],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert_snapshot(
            self,
            "cli_help",
            completed.stdout.replace(str(ROOT), "<ROOT>").splitlines(),
        )


class VisualizationCharacterizationTests(unittest.TestCase):
    def test_plot_structure_and_temporary_output(self):
        before = tracked_artifact_hashes()
        ga_result = fixed_ga_result()
        temporal_results = fixed_temporal_results()
        network = create_network("small")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            figures = {
                "ga": plot_ga_convergence(
                    ga_result, 1250.0, str(output / "ga.png")
                ),
                "network": plot_network(
                    network, ga_result, str(output / "network.png")
                ),
                "temporal": plot_temporal(
                    temporal_results, 2500.0, str(output / "temporal.png")
                ),
                "mbb": plot_mbb(
                    temporal_results, network, str(output / "mbb.png")
                ),
                "transceivers": plot_transceivers(
                    ga_result, network, str(output / "tx.png")
                ),
                "batch": plot_batch(
                    [12.5, 14.0, 16.0],
                    [10, 11, 12],
                    total_duration_ms=3000.0,
                    filepath=str(output / "batch.png"),
                ),
            }
            self.assertEqual(
                {"batch.png", "ga.png", "mbb.png", "network.png", "temporal.png", "tx.png"},
                {path.name for path in output.glob("*.png")},
            )
            signatures = {
                name: figure_signature(figure)
                for name, figure in figures.items()
            }

        assert_snapshot(self, "visualization", signatures)
        self.assertEqual(before, tracked_artifact_hashes())

    def test_empty_results_return_none(self):
        self.assertIsNone(plot_ga_convergence(GAResult(0, None, None, [], 0, False, "")))
        self.assertIsNone(plot_temporal([]))
        self.assertIsNone(plot_mbb([]))
        self.assertIsNone(plot_transceivers(GAResult(0, None, None, [], 0, False, "")))


if __name__ == "__main__":
    unittest.main()
