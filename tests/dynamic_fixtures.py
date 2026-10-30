"""Shared helpers for the rolling-reoptimization tests.

Every test runs on the committed miniature dataset so the suite stays fast and
passes without the generator repository present.  Checks that genuinely need
the real 2036-request dataset guard themselves with ``requires_real_dataset``.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynamic.paths import DatasetPaths, dataset_available, load_dataset_paths
from dynamic.requests import RequestStream, load_requests
from dynamic.timeline import Timeline
from dynamic.topology import StaticTopology, load_static_topology

MINI_ROOT = Path(__file__).resolve().parent / "fixtures" / "dynamic_mini"
MINI_TIMELINE = MINI_ROOT / "timeline.json"


def mini_paths() -> DatasetPaths:
    return load_dataset_paths(MINI_ROOT)


def mini_timeline() -> Timeline:
    return Timeline.from_json(MINI_TIMELINE)


def mini_topology(*, optical_k: int = 3, stretch: float = 2.0) -> StaticTopology:
    return load_static_topology(
        mini_paths(), optical_k=optical_k, optical_stretch_max=stretch
    )


def mini_stream(topology: Optional[StaticTopology] = None) -> RequestStream:
    topology = topology or mini_topology()
    return load_requests(mini_paths()["dynamic_requests"], topology.idmap)


def real_paths() -> DatasetPaths:
    return load_dataset_paths()


requires_real_dataset = unittest.skipUnless(
    dataset_available(), "Generator dataset not available"
)

# The simulated-annealing comparison needs the sibling SA repository.
SA_REPO = ROOT.parent / "Cross-Layer-Optimization_Hung_HUST"


def sa_repo_available() -> bool:
    return (SA_REPO / "src_hung" / "algorithms" / "SA.py").is_file()


requires_sa_repo = unittest.skipUnless(
    sa_repo_available(), "SA repository not available"
)
