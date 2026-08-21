"""Spectrum decoder and independent strict-MBB validator."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
import random
from typing import DefaultDict, Dict, Iterable, List, Optional, Tuple

from strict_eon import (
    Arc, ConstraintReport, DecodedSolution, LightpathAllocation, LightpathGene,
    Signature, StrictChromosome, StrictInstance,
)


def _reserve(occupancy: DefaultDict[Arc, set[int]], edges: List[Arc], slot: int) -> None:
    for edge in edges:
        occupancy[edge].add(slot)


def _free(occupancy: DefaultDict[Arc, set[int]], edges: List[Arc], slot: int) -> bool:
    return all(slot not in occupancy[edge] for edge in edges)


class SpectrumDecoder:
    """Decode path genes into one-slot EON allocations.

    The old baseline spectrum is retained while every q+ allocation is made.
    A successful decode is therefore strict-MBB spectrum feasible by
    construction, not merely feasible after old lightpaths have been removed.
    """

    def __init__(self, instance: StrictInstance, policy: str = "least_fragmentation", seed: int = 0):
        if policy not in {"first_fit", "least_fragmentation"}:
            raise ValueError(f"Unknown decoder policy: {policy}")
        self.instance = instance
        self.policy = policy
        self.rng = random.Random(seed)

    def decode(self, chrom: StrictChromosome) -> DecodedSolution:
        baseline = self.instance.baseline_signatures()
        occupancy: DefaultDict[Arc, set[int]] = defaultdict(set)
        for arc, path, slot in baseline.elements():
            _reserve(occupancy, self.instance.optical_edges_for(LightpathAllocation(arc, path, slot)), slot)

        reusable = Counter(baseline)
        allocations: List[LightpathAllocation] = []
        unresolved: List[LightpathGene] = []

        # Preserve an exact old assignment whenever a gene requests it.  It
        # makes z0 an exact elite seed and reduces q+ + q- naturally.
        for gene in chrom.lightpaths:
            if gene.slot_hint is not None and reusable[(gene.ip_arc, gene.optical_path, gene.slot_hint)] > 0:
                reusable[(gene.ip_arc, gene.optical_path, gene.slot_hint)] -= 1
                allocations.append(LightpathAllocation(gene.ip_arc, gene.optical_path, gene.slot_hint))
            else:
                unresolved.append(gene)

        notes: List[str] = []
        failures = 0
        for gene in unresolved:
            candidate = self._assign_new(gene, occupancy)
            if candidate is None:
                failures += 1
                notes.append(f"no strict-MBB slot for arc={gene.ip_arc}, path={gene.optical_path}")
            else:
                allocations.append(candidate)
                _reserve(occupancy, self.instance.optical_edges_for(candidate), candidate.slot)

        return DecodedSolution(chromosome=chrom, allocations=allocations, decode_failures=failures, decode_notes=notes)

    def _assign_new(self, gene: LightpathGene, occupancy: DefaultDict[Arc, set[int]]) -> Optional[LightpathAllocation]:
        if gene.ip_arc < 0 or gene.ip_arc >= len(self.instance.ip_arcs):
            return None
        if gene.optical_path < 0 or gene.optical_path >= len(self.instance.optical_paths[gene.ip_arc]):
            return None
        candidate = LightpathAllocation(gene.ip_arc, gene.optical_path, 0)
        edges = self.instance.optical_edges_for(candidate)
        if not edges:
            return None
        slots = list(range(self.instance.slots))
        if gene.slot_hint is not None and 0 <= gene.slot_hint < self.instance.slots:
            slots.remove(gene.slot_hint)
            slots.insert(0, gene.slot_hint)

        feasible = [slot for slot in slots if _free(occupancy, edges, slot)]
        if not feasible:
            return None
        if self.policy == "first_fit":
            slot = feasible[0]
        else:
            # Prefer a slot already densely occupied outside this route.  This
            # limits fragmentation while retaining deterministic tie breaking.
            def score(slot: int) -> Tuple[int, int]:
                adjacent = 0
                for edge in edges:
                    used = occupancy[edge]
                    adjacent += int(slot - 1 in used) + int(slot + 1 in used)
                return (-adjacent, slot)
            slot = min(feasible, key=score)
        return LightpathAllocation(gene.ip_arc, gene.optical_path, slot)


class StrictValidator:
    """Checks the ATC provisioning and strict-MBB constraints independently."""

    def __init__(self, instance: StrictInstance):
        self.instance = instance
        self.arc_index = {arc: i for i, arc in enumerate(instance.ip_arcs)}

    def evaluate(self, decoded: DecodedSolution) -> ConstraintReport:
        flow_v, loads, delay = self._route_loads(decoded.chromosome)
        cap_v, excess = self._capacity(loads, decoded.allocations)
        mapping_v = self._mapping(decoded.allocations)
        spectrum_v = self._spectrum(decoded.allocations)
        qplus, qminus = self._changes(decoded.allocations)
        mbb_spectrum_v = self._mbb_spectrum(qplus)
        mbb_cap_v = self._mbb_capacity(loads, qplus)
        distance = sum(qplus.values()) + sum(qminus.values())
        rho_v = max(0, distance - self.instance.rho)
        feasible = all(v == 0 for v in (
            flow_v, cap_v, mapping_v, spectrum_v, mbb_spectrum_v, mbb_cap_v,
            rho_v, decoded.decode_failures,
        ))
        return ConstraintReport(
            feasible=feasible,
            total_lightpaths=len(decoded.allocations),
            energy_cost=self.instance.p_transponder * len(decoded.allocations),
            delay_cost=delay,
            flow_violations=flow_v,
            capacity_violations=cap_v,
            capacity_excess=excess,
            mapping_violations=mapping_v,
            spectrum_violations=spectrum_v,
            mbb_spectrum_violations=mbb_spectrum_v,
            mbb_capacity_violations=mbb_cap_v,
            reconfiguration_distance=distance,
            reconfiguration_violations=rho_v,
            added_lightpaths=sum(qplus.values()),
            removed_lightpaths=sum(qminus.values()),
            decode_failures=decoded.decode_failures,
            notes=list(decoded.decode_notes),
        )

    def _route_loads(self, chrom: StrictChromosome) -> Tuple[int, Dict[int, float], float]:
        loads: Dict[int, float] = defaultdict(float)
        violations = 0
        delay = 0.0
        if len(chrom.routing_genes) != len(self.instance.demands):
            violations += abs(len(chrom.routing_genes) - len(self.instance.demands)) + 1
        for i, demand in enumerate(self.instance.demands):
            if i >= len(chrom.routing_genes):
                violations += 1
                continue
            route_idx = chrom.routing_genes[i]
            candidates = self.instance.demand_paths[i]
            if route_idx < 0 or route_idx >= len(candidates):
                violations += 1
                continue
            path = candidates[route_idx]
            if len(path) < 2 or path[0] != demand.source or path[-1] != demand.destination:
                violations += 1
                continue
            delay += demand.bandwidth * (len(path) - 1)
            for u, v in zip(path, path[1:]):
                arc = self.arc_index.get((u, v))
                if arc is None:
                    violations += 1
                else:
                    loads[arc] += demand.bandwidth
        return violations, loads, delay

    def _capacity(self, loads: Dict[int, float], allocations: List[LightpathAllocation]) -> Tuple[int, float]:
        counts: Dict[int, int] = defaultdict(int)
        for alloc in allocations:
            counts[alloc.ip_arc] += 1
        violations = 0
        excess = 0.0
        for arc, load in loads.items():
            delta = load - counts[arc] * self.instance.capacity
            if delta > 1e-9:
                violations += 1
                excess += delta
        return violations, excess

    def _mapping(self, allocations: List[LightpathAllocation]) -> int:
        violations = 0
        physical = {(u, v) for u, v, _ in self.instance.optical_edges}
        for alloc in allocations:
            if alloc.ip_arc < 0 or alloc.ip_arc >= len(self.instance.ip_arcs):
                violations += 1
                continue
            if alloc.optical_path < 0 or alloc.optical_path >= len(self.instance.optical_paths[alloc.ip_arc]):
                violations += 1
                continue
            u, v = self.instance.ip_arcs[alloc.ip_arc]
            path = self.instance.optical_paths[alloc.ip_arc][alloc.optical_path]
            if not path or path[0] != self.instance.ip_to_optical[u] or path[-1] != self.instance.ip_to_optical[v]:
                violations += 1
                continue
            if alloc.slot < 0 or alloc.slot >= self.instance.slots:
                violations += 1
            violations += sum(1 for edge in zip(path, path[1:]) if edge not in physical)
        return violations

    def _spectrum(self, allocations: Iterable[LightpathAllocation]) -> int:
        used: DefaultDict[Arc, set[int]] = defaultdict(set)
        violations = 0
        for alloc in allocations:
            for edge in self.instance.optical_edges_for(alloc):
                if alloc.slot in used[edge]:
                    violations += 1
                used[edge].add(alloc.slot)
        return violations

    def _changes(self, allocations: Iterable[LightpathAllocation]) -> Tuple[Counter[Signature], Counter[Signature]]:
        final = Counter(alloc.signature for alloc in allocations)
        baseline = self.instance.baseline_signatures()
        return final - baseline, baseline - final

    def _mbb_spectrum(self, qplus: Counter[Signature]) -> int:
        transient: List[LightpathAllocation] = []
        for arc, path, slot in self.instance.baseline_signatures().elements():
            transient.append(LightpathAllocation(arc, path, slot))
        for arc, path, slot in qplus.elements():
            transient.append(LightpathAllocation(arc, path, slot))
        return self._spectrum(transient)

    def _mbb_capacity(self, loads: Dict[int, float], qplus: Counter[Signature]) -> int:
        counts: Dict[int, int] = defaultdict(int)
        for arc, _, _ in self.instance.baseline_signatures().elements():
            counts[arc] += 1
        for arc, _, _ in qplus.elements():
            counts[arc] += 1
        return sum(1 for arc, load in loads.items() if load > counts[arc] * self.instance.capacity + 1e-9)

