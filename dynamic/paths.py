"""Locate and validate the generator's CSV output tree.

Resolution precedence, highest first:

1. an explicit path passed by the caller (``--dataset-root``),
2. the ``GA_EON_DATASET_ROOT`` environment variable,
3. ``dataset_root`` in ``configs/dynamic_study.json``,
4. the sibling-repository default, mirroring ``run_ga_experiment.DEFAULT_SA_REPO``.

No machine-specific path is hard coded anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "configs" / "dynamic_study.json"
ENV_VAR = "GA_EON_DATASET_ROOT"
DEFAULT_DATASET_ROOT = (
    ROOT.parent / "Cross-Layer-Optimization_Data_Gen" / "Data_Generation" / "Output"
)

# Logical name -> path relative to the Output root.
REQUIRED_FILES: Dict[str, str] = {
    "ip_nodes": "Topology/Nodes/ip_nodes.csv",
    "optical_nodes": "Topology/Nodes/optical_nodes.csv",
    "ip_links": "Topology/Links/initial_ip_links.csv",
    "optical_links": "Topology/Links/optical_physical_links.csv",
    "ip_optical": "Topology/Mapping/ip_optical_collocation.csv",
    "cdn_peering": "Topology/Mapping/cdn_ip_peering.csv",
    "end_user_mapping": "Topology/Mapping/end_user_ip_mapping.csv",
    "candidate_ip_paths": "Topology/Candidate_Paths/candidate_ip_paths.csv",
    "candidate_optical_paths": "Topology/Candidate_Paths/candidate_optical_paths.csv",
    "baseline_optical_lightpaths": "Topology/Lightpaths/baseline_optical_lightpaths.csv",
    "initial_lightpath_loads": (
        "Traffict/Initial_All_Traffict/all_initial_ip_lightpath_loads.csv"
    ),
    "dynamic_requests": "Traffict/all_dynamic_requests.csv",
}

# Present in the full dataset, used only by cross-validation tests.
OPTIONAL_FILES: Dict[str, str] = {
    "snapshot_windows": "Traffict/Snapshots/snapshot_windows.csv",
    "h_snapshot_demands": "Traffict/Snapshots/h_snapshot_demands.csv",
    "initial_routing": "Traffict/Initial_All_Traffict/all_initial_routing.csv",
}

PROBE_FILE = REQUIRED_FILES["dynamic_requests"]


@dataclass(frozen=True)
class DatasetPaths:
    """Resolved, validated locations of the generator's CSV files."""

    root: Path
    files: Dict[str, Path]

    def __getitem__(self, name: str) -> Path:
        try:
            return self.files[name]
        except KeyError:
            raise KeyError(
                f"Unknown dataset file {name!r}; known names: {sorted(self.files)}"
            ) from None

    def has(self, name: str) -> bool:
        return name in self.files

    def hash(self) -> str:
        """Content hash over every resolved file, order independent."""
        digest = hashlib.sha256()
        for name in sorted(self.files):
            digest.update(name.encode("utf-8"))
            digest.update(b"\0")
            digest.update(_file_hash(self.files[name]).encode("utf-8"))
            digest.update(b"\0")
        return digest.hexdigest()

    def file_hashes(self) -> Dict[str, str]:
        return {name: _file_hash(path) for name, path in sorted(self.files.items())}


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _config_dataset_root() -> Optional[Path]:
    if not CONFIG_FILE.is_file():
        return None
    try:
        payload = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    value = payload.get("dataset_root")
    if not value:
        return None
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (ROOT / candidate)


def _config_label() -> str:
    try:
        return str(CONFIG_FILE.relative_to(ROOT))
    except ValueError:
        return str(CONFIG_FILE)


def candidate_roots(explicit: str | Path | None = None) -> List[tuple[str, Path]]:
    """Every location that would be tried, in precedence order."""
    candidates: List[tuple[str, Path]] = []
    if explicit:
        candidates.append(("--dataset-root", Path(explicit)))
    env = os.environ.get(ENV_VAR)
    if env:
        candidates.append((f"${ENV_VAR}", Path(env)))
    configured = _config_dataset_root()
    if configured is not None:
        candidates.append((_config_label(), configured))
    candidates.append(("sibling-repository default", DEFAULT_DATASET_ROOT))
    return candidates


def resolve_dataset_root(explicit: str | Path | None = None) -> Path:
    """The highest-precedence source that was actually configured.

    Whichever source names a path, that path is used -- never a silent fall
    through to a different dataset because the named one was wrong, which would
    attribute results to the wrong input.  Only the built-in sibling-repository
    location is a true fallback, and it is returned even when absent so the
    error message names a concrete path.
    """
    candidates = candidate_roots(explicit)
    chosen = candidates[0][1]
    return chosen.resolve() if chosen.exists() else chosen


def load_dataset_paths(
    explicit: str | Path | None = None, *, require: bool = True
) -> DatasetPaths:
    """Resolve the dataset root and check every required file exists.

    ``require=False`` returns whatever was found, omitting missing entries,
    which lets callers probe without raising.
    """
    root = resolve_dataset_root(explicit)
    files: Dict[str, Path] = {}
    missing: List[str] = []
    for name, relative in REQUIRED_FILES.items():
        path = root / relative
        if path.is_file():
            files[name] = path
        else:
            missing.append(relative)
    for name, relative in OPTIONAL_FILES.items():
        path = root / relative
        if path.is_file():
            files[name] = path

    if missing and require:
        searched = "\n".join(
            f"    {source}: {candidate}" for source, candidate in candidate_roots(explicit)
        )
        listing = "\n".join(f"    {relative}" for relative in missing)
        raise FileNotFoundError(
            f"Dataset root {root} is missing {len(missing)} required file(s):\n"
            f"{listing}\n"
            f"Searched, in precedence order:\n{searched}\n"
            f"Point at a generator Output tree with --dataset-root, "
            f"${ENV_VAR}, or 'dataset_root' in configs/dynamic_study.json."
        )
    return DatasetPaths(root=root, files=files)


def dataset_available(explicit: str | Path | None = None) -> bool:
    """True when every required file is present; for @unittest.skipUnless."""
    try:
        load_dataset_paths(explicit, require=True)
    except FileNotFoundError:
        return False
    return True
