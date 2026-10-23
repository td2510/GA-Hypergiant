import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic import paths as dynamic_paths
from dynamic.paths import (
    DEFAULT_DATASET_ROOT,
    ENV_VAR,
    REQUIRED_FILES,
    candidate_roots,
    dataset_available,
    load_dataset_paths,
    resolve_dataset_root,
)

from tests.dynamic_fixtures import MINI_ROOT, requires_real_dataset


class DatasetPathTests(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.pop(ENV_VAR, None)

    def tearDown(self):
        if self._saved is None:
            os.environ.pop(ENV_VAR, None)
        else:
            os.environ[ENV_VAR] = self._saved

    def test_explicit_argument_wins(self):
        os.environ[ENV_VAR] = str(ROOT)
        self.assertEqual(
            MINI_ROOT.resolve(), resolve_dataset_root(MINI_ROOT)
        )

    def test_environment_variable_is_used_when_no_argument(self):
        os.environ[ENV_VAR] = str(MINI_ROOT)
        self.assertEqual(MINI_ROOT.resolve(), resolve_dataset_root())

    def test_candidate_order_is_argument_env_config_default(self):
        os.environ[ENV_VAR] = str(MINI_ROOT)
        sources = [source for source, _ in candidate_roots("somewhere")]
        self.assertEqual("--dataset-root", sources[0])
        self.assertEqual(f"${ENV_VAR}", sources[1])
        self.assertEqual("sibling-repository default", sources[-1])
        self.assertEqual(DEFAULT_DATASET_ROOT, candidate_roots()[-1][1])

    def test_missing_files_name_every_gap_and_every_searched_location(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError) as caught:
                load_dataset_paths(directory)
        message = str(caught.exception)
        for relative in REQUIRED_FILES.values():
            self.assertIn(relative, message)
        self.assertIn("sibling-repository default", message)
        self.assertIn(ENV_VAR, message)

    def test_require_false_reports_what_it_found(self):
        with tempfile.TemporaryDirectory() as directory:
            resolved = load_dataset_paths(directory, require=False)
        self.assertEqual({}, resolved.files)

    def test_dataset_available_is_false_for_an_empty_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertFalse(dataset_available(directory))

    def test_mini_fixture_satisfies_every_required_file(self):
        resolved = load_dataset_paths(MINI_ROOT)
        self.assertEqual(set(REQUIRED_FILES), set(resolved.files) & set(REQUIRED_FILES))
        for name in REQUIRED_FILES:
            self.assertTrue(resolved[name].is_file())

    def test_unknown_logical_name_raises_with_the_known_names(self):
        resolved = load_dataset_paths(MINI_ROOT)
        with self.assertRaises(KeyError) as caught:
            resolved["not_a_file"]
        self.assertIn("ip_nodes", str(caught.exception))

    def test_hash_is_stable_and_content_sensitive(self):
        resolved = load_dataset_paths(MINI_ROOT)
        first = resolved.hash()
        self.assertEqual(first, load_dataset_paths(MINI_ROOT).hash())
        self.assertEqual(64, len(first))
        self.assertEqual(set(resolved.files), set(resolved.file_hashes()))

    def test_config_file_entry_is_consulted(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "dynamic_study.json"
            config.write_text(
                '{"dataset_root": %s}' % repr(str(MINI_ROOT)).replace("'", '"'),
                encoding="utf-8",
            )
            original = dynamic_paths.CONFIG_FILE
            dynamic_paths.CONFIG_FILE = config
            try:
                self.assertEqual(MINI_ROOT.resolve(), resolve_dataset_root())
            finally:
                dynamic_paths.CONFIG_FILE = original

    @requires_real_dataset
    def test_real_dataset_resolves_and_validates(self):
        resolved = load_dataset_paths()
        self.assertTrue(resolved.has("snapshot_windows"))
        self.assertEqual(64, len(resolved.hash()))


if __name__ == "__main__":
    unittest.main()
