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
    """Hash every committed study artifact, so a test can prove it wrote none.

    Several tests render figures or run the CLI end to end.  Those must write
    into a temporary directory, never over the committed results in
    ``figures/dynamic_study`` — a test that quietly refreshed a published
    figure would make the repository disagree with the report built from it.
    Call this before and after such a test and compare.
    """
    study = ROOT / "figures" / "dynamic_study"
    paths = sorted(study.rglob("*.png")) + sorted(study.rglob("*.csv"))
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


def figure_signature(figure):
    """A stable, pixel-free description of a matplotlib figure.

    Comparing rendered images is brittle across matplotlib versions and
    platforms, so the plot tests compare structure instead: size, and per axis
    the titles, labels, legend entries and how many lines and patches were
    drawn.  That catches a chart losing a series or an axis label without
    failing because a font rendered a pixel differently.
    """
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
