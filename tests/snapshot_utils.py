import dataclasses
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"


def normalize(value):
    if dataclasses.is_dataclass(value):
        return {
            field.name: normalize(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, dict):
        return {str(key): normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(item) for item in value]
    return value


def assert_snapshot(test_case, name, value):
    path = SNAPSHOT_DIR / f"{name}.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    test_case.assertEqual(expected, normalize(value))


def write_snapshot(name, value):
    path = SNAPSHOT_DIR / f"{name}.json"
    path.write_text(
        json.dumps(normalize(value), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def random_state_digest():
    payload = repr(random.getstate()).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def tracked_artifact_hashes():
    paths = sorted((ROOT / "sample_networks").glob("*.json"))
    paths += sorted((ROOT / "figures").glob("*.png"))
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }
