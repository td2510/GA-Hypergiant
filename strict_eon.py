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
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


Arc = Tuple[int, int]
Signature = Tuple[int, int, int]  # ip_arc_index, optical_path_id, slot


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

    @property
    def violation_score(self) -> float:
        return (
            self.flow_violations
            + self.capacity_violations
            + self.mapping_violations
            + self.spectrum_violations
            + self.mbb_spectrum_violations
            + self.mbb_capacity_violations
            + self.reconfiguration_violations
            + self.decode_failures
            + self.capacity_excess / 80.0
        )

    def rank(self) -> Tuple[float, ...]:
        """Deb-style constraint domination rank for a minimisation GA."""
        if self.feasible:
            return (0.0, float(self.total_lightpaths), float(self.reconfiguration_distance), self.delay_cost)
        return (1.0, self.violation_score, float(self.total_lightpaths), float(self.reconfiguration_distance))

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

    @property
    def capacity(self) -> float:
        return float(self.parameters["lightpathCapacityGbps"])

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
        return Counter((g.ip_arc, g.optical_path, int(g.slot_hint)) for g in self.baseline.lightpaths if g.slot_hint is not None)

    def optical_edges_for(self, alloc: LightpathAllocation) -> List[Arc]:
        try:
            path = self.optical_paths[alloc.ip_arc][alloc.optical_path]
        except (IndexError, TypeError):
            return []
        return [(path[i], path[i + 1]) for i in range(len(path) - 1)]

    def chromosome_key(self, chrom: StrictChromosome) -> Tuple[Any, ...]:
        return (
            tuple(chrom.routing_genes),
            tuple(sorted((g.ip_arc, g.optical_path, -1 if g.slot_hint is None else g.slot_hint) for g in chrom.lightpaths)),
        )


def _canonical_payload(data: Dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _hash(data: Dict[str, Any]) -> str:
    return sha256(_canonical_payload(data)).hexdigest()


def instance_to_dict(instance: StrictInstance) -> Dict[str, Any]:
    return {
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


def save_instance(path: str | Path, instance: StrictInstance) -> None:
    payload = instance_to_dict(instance)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def load_instance(path: str | Path) -> StrictInstance:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("schemaVersion") != 2:
        raise ValueError("Strict pipeline requires schemaVersion=2 shared instance JSON")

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
