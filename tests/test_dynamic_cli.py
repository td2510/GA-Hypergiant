import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.metrics import BLOCK_FIELDS, RUN_FIELDS, SLOT_FIELDS, read_csv

from run_dynamic_study import build_parser, main

from tests.dynamic_fixtures import MINI_ROOT
from tests.snapshot_utils import tracked_artifact_hashes

FIXTURE_ARGS = [
    "--dataset-root", str(MINI_ROOT),
    "--timeline", str(MINI_ROOT / "timeline.json"),
    "--eval-budget", "200",
    "--population", "6",
    "--generations", "20",
]


class ParserTests(unittest.TestCase):
    def test_unknown_method_is_rejected(self):
        parser = build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["--methods", "milp"])

    def test_lists_are_parsed(self):
        args = build_parser().parse_args(
            ["--rho-ratios", "0.05,0.2", "--seeds", "1,2", "--methods", "ga,y0"]
        )
        self.assertEqual([0.05, 0.2], args.rho_ratios)
        self.assertEqual([1, 2], args.seeds)
        self.assertEqual(["ga", "y0"], args.methods)

    def test_malformed_numbers_are_rejected(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["--rho-ratios", "a,b"])


class EndToEndTests(unittest.TestCase):
    def run_study(self, directory, *extra):
        return main(FIXTURE_ARGS + ["--study-dir", str(directory)] + list(extra))

    def test_a_full_fixture_study_writes_every_artifact(self):
        before = tracked_artifact_hashes()
        with tempfile.TemporaryDirectory() as directory:
            study = Path(directory)
            self.assertEqual(0, self.run_study(study))
            raw = study / "raw_results"

            slots = read_csv(raw / "slots.csv")
            self.assertEqual(SLOT_FIELDS, list(slots[0]))
            self.assertEqual(BLOCK_FIELDS, list(read_csv(raw / "blocks.csv")[0]))
            runs = read_csv(raw / "runs.csv")
            self.assertEqual(RUN_FIELDS, list(runs[0]))
            self.assertEqual({"ga", "greedy", "y0"}, {row["method"] for row in runs})

            # Conservation is asserted by the runner itself; the file exists
            # and is empty when nothing failed.
            self.assertEqual(
                "", (raw / "validation_failures.jsonl").read_text(encoding="utf-8")
            )

            manifest = json.loads(
                (study / "manifest" / "dynamic_manifest.json").read_text(encoding="utf-8")
            )
            for key in ("dataset_hash", "id_map_digest", "fingerprint", "timeline"):
                self.assertIn(key, manifest)
            self.assertIn("strict_rolling.py", manifest["fingerprint"]["implementation"])

            self.assertTrue((study / "z0" / "id_map.csv").is_file())
            self.assertTrue((study / "z0" / "z0_spectrum.csv").is_file())
        self.assertEqual(before, tracked_artifact_hashes())

    def test_resume_reuses_completed_tasks(self):
        with tempfile.TemporaryDirectory() as directory:
            study = Path(directory)
            self.run_study(study)
            tasks = sorted((study / "raw_results" / "tasks").glob("*.json"))
            self.assertTrue(tasks)
            stamps = {path: path.stat().st_mtime_ns for path in tasks}

            self.run_study(study, "--resume")
            for path, stamp in stamps.items():
                self.assertEqual(stamp, path.stat().st_mtime_ns, path.name)

    def test_a_changed_fingerprint_raises_rather_than_recomputing(self):
        with tempfile.TemporaryDirectory() as directory:
            study = Path(directory)
            self.run_study(study)
            with self.assertRaises(ValueError) as caught:
                main(
                    FIXTURE_ARGS
                    + ["--study-dir", str(study), "--resume", "--profile", "guided"]
                )
            self.assertIn("fingerprint", str(caught.exception))

    def test_slot_limit_shortens_the_run(self):
        with tempfile.TemporaryDirectory() as directory:
            study = Path(directory)
            self.run_study(study, "--slots", "2", "--methods", "y0")
            rows = read_csv(study / "raw_results" / "slots.csv")
            self.assertEqual(2, len(rows))

    def test_baselines_are_not_swept(self):
        # Only the GA responds to rho; running a baseline once per value
        # would waste most of a sweep.
        with tempfile.TemporaryDirectory() as directory:
            study = Path(directory)
            self.run_study(study, "--rho-ratios", "0.1,0.2,0.3")
            runs = read_csv(study / "raw_results" / "runs.csv")
            by_method = {}
            for row in runs:
                by_method.setdefault(row["method"], []).append(row)
            self.assertEqual(3, len(by_method["ga"]))
            self.assertEqual(1, len(by_method["greedy"]))
            self.assertEqual(1, len(by_method["y0"]))


class HelpTests(unittest.TestCase):
    def test_help_runs(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "run_dynamic_study.py"), "--help"],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.assertIn("--rho-ratios", completed.stdout)
        self.assertIn("--resume", completed.stdout)


if __name__ == "__main__":
    unittest.main()
