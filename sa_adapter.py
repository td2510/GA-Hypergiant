"""Adapter that runs the existing SA on a schema-v2 instance.

The adapter uses a strict validator in its cost calculator, so a candidate
that is only final-state feasible but violates zbar=z0+q+ is rejected by SA.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import sys
from time import perf_counter
from typing import Dict, List, Tuple

import networkx as nx

from strict_decoder import StrictValidator
from strict_eon import DecodedSolution, LightpathAllocation, StrictChromosome, StrictInstance


def _import_sa(sa_repo: str | Path):
    root = str(Path(sa_repo).resolve())
    if root not in sys.path:
        sys.path.insert(0, root)
    from src_hung.algorithms.sa import CrossLayerSA
    from src_hung.algorithms.spectrum import SpectrumAllocator
    from src_hung.main import compute_traffic_on_ip_link
    from src_hung.model.demand import Demand
    from src_hung.model.lightpath import Lightpath
    from src_hung.model.state import MultiLayerState
    from src_hung.objective.cost_func import CostCalculator
    return CrossLayerSA, SpectrumAllocator, Demand, Lightpath, MultiLayerState, CostCalculator


def _graphs(instance: StrictInstance):
    optical = nx.DiGraph()
    optical.add_nodes_from(instance.optical_nodes)
    for u, v, weight in instance.optical_edges:
        optical.add_edge(u, v, weight=weight, capacity=instance.capacity)
    ip = nx.DiGraph()
    ip.add_nodes_from(instance.ip_nodes)
    for u, v in instance.ip_arcs:
        ip.add_edge(u, v, weight=nx.shortest_path_length(optical, instance.ip_to_optical[u], instance.ip_to_optical[v], weight="weight"))
    return ip, optical


def _state_from_baseline(instance: StrictInstance, Demand, Lightpath, MultiLayerState):
    demands = [Demand(d.id, d.source, d.destination, d.bandwidth) for d in instance.demands]
    state = MultiLayerState(demands=demands)
    for i, demand in enumerate(demands):
        path = instance.demand_paths[i][instance.baseline.routing_genes[i]]
        state.set_demand_path(demand.id, path)
    for ident, gene in enumerate(instance.baseline.lightpaths):
        arc = instance.ip_arcs[gene.ip_arc]
        path = instance.optical_paths[gene.ip_arc][gene.optical_path]
        state.add_lightpath(Lightpath(ident, arc, list(path), int(gene.slot_hint), 1, gene.optical_path))
    state.set_baseline_y0()
    return demands, state


def _decoded_from_state(instance: StrictInstance, state) -> DecodedSolution:
    arc_idx = {arc: i for i, arc in enumerate(instance.ip_arcs)}
    routing: List[int] = []
    for demand in instance.demands:
        outgoing = {u: v for (d, u, v), value in state.x.items() if d == demand.id and value == 1}
        path = [demand.source]
        while path[-1] != demand.destination and path[-1] in outgoing and len(path) <= len(instance.ip_nodes):
            path.append(outgoing[path[-1]])
        try:
            routing.append(instance.demand_paths[len(routing)].index(path))
        except ValueError:
            routing.append(-1)
    allocations: List[LightpathAllocation] = []
    genes = []
    failures = 0
    for lp in state.lightpath_info.values():
        arc = tuple(lp.ip_link)
        index = arc_idx.get(arc)
        if index is None or list(lp.opt_path) not in instance.optical_paths[index]:
            failures += 1
            continue
        path_id = instance.optical_paths[index].index(list(lp.opt_path))
        allocation = LightpathAllocation(index, path_id, int(lp.slot_start))
        allocations.append(allocation)
        genes.append((index, path_id, int(lp.slot_start)))
    from strict_eon import LightpathGene
    return DecodedSolution(StrictChromosome(routing, [LightpathGene(*g) for g in genes]), allocations, failures)


def _strict_cost_class(CostCalculator, instance: StrictInstance):
    validator = StrictValidator(instance)

    class StrictSACost(CostCalculator):
        def calculate_objective(self, state, return_details: bool = False):
            value, details = super().calculate_objective(state, return_details=True)
            if math.isfinite(value):
                report = validator.evaluate(_decoded_from_state(instance, state))
                details["strict_mbb_report"] = report.as_dict()
                if not report.feasible:
                    value = math.inf
                    details["feasible"] = False
            return (value, details) if return_details else value

        def is_feasible(self, state, check_reconfiguration: bool = True):
            if not check_reconfiguration:
                return super().is_feasible(state, check_reconfiguration=False)
            return math.isfinite(self.calculate_objective(state))
    return StrictSACost


@dataclass
class SAAdapterResult:
    decoded: DecodedSolution
    report: object
    history: List[float]
    evaluations: int
    runtime_s: float
    stats: Dict[str, int]


def run_sa(instance: StrictInstance, sa_repo: str | Path, *, seed: int = 42,
           t_max: float = 1000.0, t_min: float = 1.0, cooling_rate: float = 0.95,
           iterations_per_temperature: int = 80) -> SAAdapterResult:
    CrossLayerSA, SpectrumAllocator, Demand, Lightpath, MultiLayerState, CostCalculator = _import_sa(sa_repo)
    ip, optical = _graphs(instance)
    demands, initial = _state_from_baseline(instance, Demand, Lightpath, MultiLayerState)
    StrictSACost = _strict_cost_class(CostCalculator, instance)
    cost = StrictSACost(
        demands, ip, optical, instance.ip_to_optical, lightpath_capacity=instance.capacity,
        num_slots=instance.slots, p_transponder=instance.p_transponder, rho_limit=instance.rho,
    )
    sa = CrossLayerSA(
        initial_state=initial, demands=demands, ip_graph=ip, opt_graph=optical,
        ip_to_opt_map=instance.ip_to_optical, cost_calculator=cost,
        spectrum_allocator=SpectrumAllocator(instance.slots, guardband=0),
        lightpath_capacity=instance.capacity, T_max=t_max, T_min=t_min,
        cooling_rate=cooling_rate, iterations_per_temperature=iterations_per_temperature, seed=seed,
    )
    start = perf_counter()
    best = sa.run()
    decoded = _decoded_from_state(instance, best)
    report = StrictValidator(instance).evaluate(decoded)
    evaluations = 1 + len(sa.history) * iterations_per_temperature
    return SAAdapterResult(decoded, report, list(sa.history), evaluations, perf_counter() - start, dict(sa.stats))

