"""Shared strict-GA fixture.

``threshold_instance`` is a hand-built three-arc instance sized so that moving
one small demand off the direct arc drops the lightpath count by exactly one.
That knife-edge is what makes it useful: a guided mutation either finds the
move or it does not, so the case pins operator behaviour precisely.

It lived in the old ``test_ga_refinement`` module, which covered the retired
single-shot refinement study.  Three modules that remain still depend on it
(``strict_golden``, ``test_strict_ga_extensions``, ``test_strict_model_extensions``),
so it is kept here rather than inside any one test file.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strict_eon import (
    DemandSpec,
    LightpathGene,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
)


def threshold_instance(grouped=False):
    arcs = [(0, 1), (0, 2), (2, 1)]
    if grouped:
        demands = [
            DemandSpec("fixed-direct", 0, 1, 79),
            DemandSpec("move-a", 0, 1, 3),
            DemandSpec("move-b", 0, 1, 3),
            DemandSpec("fixed-detour", 0, 1, 74),
        ]
        paths = [
            [[0, 1]],
            [[0, 1], [0, 2, 1]],
            [[0, 1], [0, 2, 1]],
            [[0, 2, 1]],
        ]
        routing = [0, 0, 0, 0]
    else:
        demands = [
            DemandSpec("fixed-direct", 0, 1, 78),
            DemandSpec("move", 0, 1, 3),
            DemandSpec("fixed-detour", 0, 1, 77),
        ]
        paths = [[[0, 1]], [[0, 1], [0, 2, 1]], [[0, 2, 1]]]
        routing = [0, 0, 0]
    instance = StrictInstance(
        parameters={"lightpathCapacityGbps": 80, "spectrumSlots": 8, "rhoLimit": 1, "pTransponder": 1},
        optical_nodes=[0, 1, 2],
        optical_edges=[(0, 1, 1), (0, 2, 1), (2, 1, 1)],
        ip_nodes=[0, 1, 2],
        ip_to_optical={0: 0, 1: 1, 2: 2},
        ip_arcs=arcs,
        optical_paths=[[[0, 1]], [[0, 2]], [[2, 1]]],
        demands=demands,
        demand_paths=paths,
        baseline=StrictChromosome(
            routing,
            [
                LightpathGene(0, 0, 0),
                LightpathGene(0, 0, 1),
                LightpathGene(1, 0, 2),
                LightpathGene(2, 0, 3),
            ],
        ),
    )
    assign_hashes(instance)
    return instance
