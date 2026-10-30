"""Shared, strict IP-over-EON data model used by GA and SA benchmarks.

This module deliberately does not reuse the legacy count-only chromosome.  A
lightpath is an individual object and all arcs are directed, matching the
formulation in the ATC paper and the SA implementation.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple


Arc = Tuple[int, int]
Signature = Tuple[int, int, int]  # ip_arc_index, optical_path_id, slot

# A lightpath between two routers sharing a PoP crosses no fibre, so it holds
# no wavelength.  It still burns a transceiver at each end and still counts
# towards the objective and the reconfiguration distance.
LOCAL_SLOT = -1

# ``StrictInstance.rho`` is an int, so float("inf") would raise OverflowError.
# The bootstrap slot uses this instead.
RHO_UNLIMITED = 10 ** 9


@dataclass(frozen=True)
class ObjectiveWeights:
    """Weights on the rolling objective.

    The defaults reproduce the single-period paper model exactly: with
    ``alpha=1.0`` and the other two zero, ``objective_cost`` is bit-identical
    to ``float(total_lightpaths)``, which is what ``rank`` used before the
    rolling work, in the same tuple position.
    """

    alpha: float = 1.0  # total lightpaths
    gamma: float = 0.0  # reconfiguration distance q+ + q-
    delta: float = 0.0  # demands rerouted versus the previous slot

    @property
    def is_lightpath_only(self) -> bool:
        return self.alpha == 1.0 and self.gamma == 0.0 and self.delta == 0.0


DEFAULT_OBJECTIVE_WEIGHTS = ObjectiveWeights()


@dataclass(frozen=True)
class DemandSpec:
    id: str
    source: int
    destination: int
    bandwidth: float


@dataclass(frozen=True)
class LightpathGene:
    ip_arc: int
    optical_path: int
    slot_hint: Optional[int] = None


@dataclass
class StrictChromosome:
    routing_genes: List[int]
    lightpaths: List[LightpathGene]

    def copy(self) -> "StrictChromosome":
        return StrictChromosome(list(self.routing_genes), list(self.lightpaths))


@dataclass(frozen=True)
class LightpathAllocation:
    ip_arc: int
    optical_path: int
    slot: int

    @property
    def signature(self) -> Signature:
        return (self.ip_arc, self.optical_path, self.slot)


@dataclass
class DecodedSolution:
    chromosome: StrictChromosome
    allocations: List[LightpathAllocation]
    decode_failures: int = 0
    decode_notes: List[str] = field(default_factory=list)


@dataclass
class ConstraintReport:
    feasible: bool
    total_lightpaths: int
    energy_cost: float
    delay_cost: float
    flow_violations: int = 0
    capacity_violations: int = 0
    capacity_excess: float = 0.0
    mapping_violations: int = 0
    spectrum_violations: int = 0
    mbb_spectrum_violations: int = 0
    mbb_capacity_violations: int = 0
    reconfiguration_distance: int = 0
    reconfiguration_violations: int = 0
    added_lightpaths: int = 0
    removed_lightpaths: int = 0
    decode_failures: int = 0
    notes: List[str] = field(default_factory=list)
    # Hard like the other violation counters: a solution needing more
    # transceivers than a router has is not buildable.
    transceiver_violations: int = 0
    transceiver_excess: int = 0
    mbb_transceiver_violations: int = 0
    mbb_transceiver_excess: int = 0
    local_lightpaths: int = 0
    # Soft: priced in the objective only, never in feasibility, so that
    # delta=0 reproduces the paper model exactly.
    reroute_count: int = 0
    weights: ObjectiveWeights = DEFAULT_OBJECTIVE_WEIGHTS

    @property
    def violation_score(self) -> float:
        return (
            self.flow_violations
            + self.capacity_violations
            + self.mapping_violations
            + self.spectrum_violations
            + self.mbb_spectrum_violations
            + self.mbb_capacity_violations
            + self.transceiver_violations
            + self.mbb_transceiver_violations
            + self.reconfiguration_violations
            + self.decode_failures
            + self.capacity_excess / 80.0
            # Magnitude gradient, the same role capacity_excess plays above.
            # Without it a hub over its limit by nine transceivers ranks
            # identically to the same hub over by one, so selection cannot
            # tell an almost-repaired solution from a hopeless one and the
            # population drifts.  Zero whenever no limits are configured.
            + self.transceiver_excess / 10.0
            + self.mbb_transceiver_excess / 10.0
        )

    @property
    def objective_cost(self) -> float:
        weights = self.weights
        return (
            weights.alpha * self.total_lightpaths
            + weights.gamma * self.reconfiguration_distance
            + weights.delta * self.reroute_count
        )

    def rank(self) -> Tuple[float, ...]:
        """Deb-style constraint domination rank for a minimisation GA.

        With default weights ``objective_cost`` *is* ``float(total_lightpaths)``
        -- ``1.0 * n`` is exact for any int below 2**53 and adding 0.0 twice
        changes nothing -- so the tuples are unchanged from the single-period
        model without branching on whether the weights are default.
        """
        if self.feasible:
            return (0.0, self.objective_cost, float(self.reconfiguration_distance), self.delay_cost)
        return (1.0, self.violation_score, self.objective_cost, float(self.reconfiguration_distance))

    def as_dict(self) -> Dict[str, Any]:
        return {
            "feasible": self.feasible,
            "total_lightpaths": self.total_lightpaths,
            "energy_cost": self.energy_cost,
            "delay_cost": self.delay_cost,
            "flow_violations": self.flow_violations,
            "capacity_violations": self.capacity_violations,
            "capacity_excess": self.capacity_excess,
            "mapping_violations": self.mapping_violations,
            "spectrum_violations": self.spectrum_violations,
            "mbb_spectrum_violations": self.mbb_spectrum_violations,
            "mbb_capacity_violations": self.mbb_capacity_violations,
            "reconfiguration_distance": self.reconfiguration_distance,
            "reconfiguration_violations": self.reconfiguration_violations,
            "added_lightpaths": self.added_lightpaths,
            "removed_lightpaths": self.removed_lightpaths,
            "decode_failures": self.decode_failures,
            "violation_score": self.violation_score,
            "transceiver_violations": self.transceiver_violations,
            "transceiver_excess": self.transceiver_excess,
            "mbb_transceiver_violations": self.mbb_transceiver_violations,
            "mbb_transceiver_excess": self.mbb_transceiver_excess,
            "local_lightpaths": self.local_lightpaths,
            "reroute_count": self.reroute_count,
            "objective_cost": self.objective_cost,
            "objective_alpha": self.weights.alpha,
            "objective_gamma": self.weights.gamma,
            "objective_delta": self.weights.delta,
            "notes": self.notes,
        }


@dataclass
class StrictInstance:
    parameters: Dict[str, Any]
    optical_nodes: List[int]
    optical_edges: List[Tuple[int, int, float]]
    ip_nodes: List[int]
    ip_to_optical: Dict[int, int]
    ip_arcs: List[Arc]
    optical_paths: List[List[List[int]]]  # indexed by IP arc then candidate path
    demands: List[DemandSpec]
    demand_paths: List[List[List[int]]]  # indexed by demand then candidate path
    baseline: StrictChromosome
    instance_hash: str = ""
    initial_state_hash: str = ""
    # --- rolling extensions; every default reproduces the single-period model.
    # An empty mapping means "unconstrained", so the validator skips the check
    # and existing instances are unaffected.
    transceivers: Dict[int, int] = field(default_factory=dict)
    # Demand id -> the node path it actually used in the previous slot, for the
    # reroute term.  Empty when there is no previous slot.
    previous_routes: Dict[str, Tuple[int, ...]] = field(default_factory=dict)
    objective_weights: ObjectiveWeights = DEFAULT_OBJECTIVE_WEIGHTS
    # Arcs whose endpoints share an optical node: no fibre, no wavelength.
    local_arcs: FrozenSet[int] = frozenset()
    slot_index: Optional[int] = None
    _baseline_cache: Optional[Counter] = field(
        default=None, init=False, repr=False, compare=False
    )

    @property
    def capacity(self) -> float:
        return float(self.parameters["lightpathCapacityGbps"])

    @property
    def link_model(self) -> str:
        """``"directed"`` (default) or ``"undirected"``.

        The dynamic dataset keeps one lightpath count per *undirected* IP link
        and aggregates both directions onto it, so a hop in either orientation
        must charge the same arc.
        """
        return str(self.parameters.get("linkModel", "directed"))

    @property
    def is_undirected(self) -> bool:
        return self.link_model == "undirected"

    @property
    def has_transceiver_limits(self) -> bool:
        return bool(self.transceivers)

    def arc_lookup(self) -> Dict[Arc, int]:
        """Hop -> arc index; an undirected instance accepts either orientation.

        Shared by the validator and the GA so the two can never disagree about
        which arc a hop charges.
        """
        lookup = {arc: index for index, arc in enumerate(self.ip_arcs)}
        if self.is_undirected:
            for arc, index in list(lookup.items()):
                lookup.setdefault((arc[1], arc[0]), index)
        return lookup

    def invalidate_baseline_cache(self) -> None:
        self._baseline_cache = None

    @property
    def slots(self) -> int:
        return int(self.parameters["spectrumSlots"])

    @property
    def rho(self) -> int:
        return int(self.parameters["rhoLimit"])

    @property
    def p_transponder(self) -> float:
        return float(self.parameters.get("pTransponder", 1.0))

    def baseline_signatures(self) -> Counter[Signature]:
        """Cached: the decoder and both MBB checks each ask for this per
        evaluation, and rebuilding a few-hundred-element Counter three times
        dominated the hot path at the dynamic dataset's scale.
        """
        if self._baseline_cache is None:
            self._baseline_cache = Counter(
                (g.ip_arc, g.optical_path, int(g.slot_hint))
                for g in self.baseline.lightpaths
                if g.slot_hint is not None
            )
        return self._baseline_cache

    def optical_edges_for(self, alloc: LightpathAllocation) -> List[Arc]:
        try:
            path = self.optical_paths[alloc.ip_arc][alloc.optical_path]
        except (IndexError, TypeError):
            return []
        edges = [(path[i], path[i + 1]) for i in range(len(path) - 1)]
        if self.is_undirected:
            # A fibre's wavelengths are shared by both directions, so the two
            # orientations must collide in the occupancy map rather than
            # occupying separate keys.
            return [(a, b) if a <= b else (b, a) for a, b in edges]
        return edges

    def chromosome_key(self, chrom: StrictChromosome) -> Tuple[Any, ...]:
        return (
            tuple(chrom.routing_genes),
            tuple(sorted((g.ip_arc, g.optical_path, -1 if g.slot_hint is None else g.slot_hint) for g in chrom.lightpaths)),
        )


def _canonical_payload(data: Dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _hash(data: Dict[str, Any]) -> str:
    return sha256(_canonical_payload(data)).hexdigest()


def _rolling_extensions(instance: StrictInstance) -> Dict[str, Any]:
    """Keys emitted only when a rolling field departs from its default.

    This is what keeps the schema extension non-breaking: an instance built by
    the single-period pipeline produces the exact v2 payload it always did, so
    ``instance_hash`` and ``initial_state_hash`` are unchanged for every
    committed dataset, stored benchmark row and checkpoint fingerprint.
    """
    extras: Dict[str, Any] = {}
    if instance.transceivers:
        extras["transceivers"] = [
            {"ipNodeId": node, "limit": int(limit)}
            for node, limit in sorted(instance.transceivers.items())
        ]
    if instance.previous_routes:
        extras["previousRoutes"] = [
            {"demandId": key, "path": list(path)}
            for key, path in sorted(instance.previous_routes.items())
        ]
    if instance.objective_weights != DEFAULT_OBJECTIVE_WEIGHTS:
        extras["objectiveWeights"] = {
            "alpha": instance.objective_weights.alpha,
            "gamma": instance.objective_weights.gamma,
            "delta": instance.objective_weights.delta,
        }
    if instance.local_arcs:
        extras["localArcs"] = sorted(int(arc) for arc in instance.local_arcs)
    if instance.slot_index is not None:
        extras["slotIndex"] = int(instance.slot_index)
    return extras


def instance_to_dict(instance: StrictInstance) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schemaVersion": 2,
        "parameters": instance.parameters,
        "opticalNodes": instance.optical_nodes,
        "opticalLinks": [{"src": u, "dst": v, "lengthKm": w} for u, v, w in instance.optical_edges],
        "ipNodes": [{"id": n, "opticalNodeId": instance.ip_to_optical[n]} for n in instance.ip_nodes],
        "candidateIpLinks": [
            {"src": u, "dst": v, "opticalPaths": paths}
            for (u, v), paths in zip(instance.ip_arcs, instance.optical_paths)
        ],
        "demands": [
            {"id": d.id, "source": d.source, "destination": d.destination, "volume": d.bandwidth,
             "candidatePaths": instance.demand_paths[i]}
            for i, d in enumerate(instance.demands)
        ],
        "initialState": {
            "routingGenes": instance.baseline.routing_genes,
            "lightpaths": [
                {"ipArc": g.ip_arc, "opticalPath": g.optical_path, "slot": g.slot_hint}
                for g in instance.baseline.lightpaths
            ],
        },
        "instanceHash": instance.instance_hash,
        "initialStateHash": instance.initial_state_hash,
    }
    extras = _rolling_extensions(instance)
    if extras:
        payload["schemaVersion"] = 3
        payload.update(extras)
    return payload


def save_instance(path: str | Path, instance: StrictInstance) -> None:
    payload = instance_to_dict(instance)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def load_instance(path: str | Path) -> StrictInstance:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("schemaVersion") not in (2, 3):
        raise ValueError(
            "Strict pipeline requires schemaVersion 2 or 3 shared instance JSON"
        )

    params = dict(data["parameters"])
    ip_nodes = [int(item["id"]) for item in data["ipNodes"]]
    mapping = {int(item["id"]): int(item["opticalNodeId"]) for item in data["ipNodes"]}
    arcs: List[Arc] = []
    optical_paths: List[List[List[int]]] = []
    for item in data["candidateIpLinks"]:
        arcs.append((int(item["src"]), int(item["dst"])))
        optical_paths.append([[int(n) for n in path] for path in item["opticalPaths"]])

    demands: List[DemandSpec] = []
    demand_paths: List[List[List[int]]] = []
    for i, item in enumerate(data["demands"]):
        demands.append(DemandSpec(str(item.get("id", f"d{i}")), int(item["source"]), int(item["destination"]), float(item["volume"])))
        demand_paths.append([[int(n) for n in path] for path in item["candidatePaths"]])

    initial = data["initialState"]
    baseline = StrictChromosome(
        [int(x) for x in initial["routingGenes"]],
        [LightpathGene(int(x["ipArc"]), int(x["opticalPath"]), int(x["slot"])) for x in initial["lightpaths"]],
    )
    optical_edges = [(int(x["src"]), int(x["dst"]), float(x.get("lengthKm", 1.0))) for x in data["opticalLinks"]]
    weights_payload = data.get("objectiveWeights")
    weights = (
        ObjectiveWeights(
            alpha=float(weights_payload.get("alpha", 1.0)),
            gamma=float(weights_payload.get("gamma", 0.0)),
            delta=float(weights_payload.get("delta", 0.0)),
        )
        if weights_payload
        else DEFAULT_OBJECTIVE_WEIGHTS
    )
    instance = StrictInstance(
        parameters=params,
        optical_nodes=[int(x) for x in data["opticalNodes"]],
        optical_edges=optical_edges,
        ip_nodes=ip_nodes,
        ip_to_optical=mapping,
        ip_arcs=arcs,
        optical_paths=optical_paths,
        demands=demands,
        demand_paths=demand_paths,
        baseline=baseline,
        instance_hash=str(data.get("instanceHash", "")),
        initial_state_hash=str(data.get("initialStateHash", "")),
        transceivers={
            int(item["ipNodeId"]): int(item["limit"])
            for item in data.get("transceivers", [])
        },
        previous_routes={
            str(item["demandId"]): tuple(int(node) for node in item["path"])
            for item in data.get("previousRoutes", [])
        },
        objective_weights=weights,
        local_arcs=frozenset(int(arc) for arc in data.get("localArcs", [])),
        slot_index=(
            int(data["slotIndex"]) if data.get("slotIndex") is not None else None
        ),
    )
    if not instance.instance_hash or not instance.initial_state_hash:
        assign_hashes(instance)
    return instance


def assign_hashes(instance: StrictInstance) -> None:
    payload = instance_to_dict(instance)
    payload.pop("instanceHash", None)
    payload.pop("initialStateHash", None)
    initial = payload["initialState"]
    instance.initial_state_hash = _hash(initial)
    instance.instance_hash = _hash(payload)


# ── Lightpath lower bounds ───────────────────────────────────────────────────
#
# Defined here rather than in the engine so that the GA, ``ga_refinement``'s SA
# rows and the rolling controller cannot report different bounds for the same
# instance.

def reconfiguration_lightpath_lower_bound(instance: StrictInstance) -> int:
    """Each removal spends one unit of rho, so this many must remain."""
    return max(0, len(instance.baseline.lightpaths) - instance.rho)


def flow_lightpath_lower_bound(instance: StrictInstance) -> int:
    """Offered arc-traffic divided by what one lightpath can carry.

    Every demand must traverse at least its shortest candidate path, and no
    lightpath carries more than ``capacity``.  Unlike the reconfiguration
    bound this one stays meaningful when demand *grows* past the initial
    state, which is the normal case in a rolling run.
    """
    total = 0.0
    for index, demand in enumerate(instance.demands):
        hops = [len(path) - 1 for path in instance.demand_paths[index] if len(path) >= 2]
        if not hops:
            continue
        total += demand.bandwidth * min(hops)
    if total <= 1e-9:
        return 0
    return max(0, math.ceil((total - 1e-9) / instance.capacity))


def lightpath_lower_bound(
    instance: StrictInstance, mode: str = "auto"
) -> Tuple[int, str]:
    """Return ``(bound, source)`` with source in {flow, reconfiguration, tie}."""
    if mode not in {"auto", "legacy", "flow", "reconfiguration"}:
        raise ValueError(f"Unknown lower bound mode: {mode}")
    reconfiguration = reconfiguration_lightpath_lower_bound(instance)
    if mode in {"legacy", "reconfiguration"}:
        return reconfiguration, "reconfiguration"
    flow = flow_lightpath_lower_bound(instance)
    if mode == "flow":
        return flow, "flow"
    if flow > reconfiguration:
        return flow, "flow"
    if reconfiguration > flow:
        return reconfiguration, "reconfiguration"
    return flow, "tie"
