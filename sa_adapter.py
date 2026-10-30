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
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from strict_decoder import StrictValidator
from strict_eon import DecodedSolution, LightpathAllocation, StrictChromosome, StrictInstance


def _import_sa(sa_repo: str | Path):
    root = str(Path(sa_repo).resolve())
    if root not in sys.path:
        sys.path.insert(0, root)
    # The module is SA.py upstream.  It used to be importable as `sa` on a
    # case-insensitive filesystem; spell it as it is so the import does not
    # depend on that.
    from src_hung.algorithms.SA import CrossLayerSA
    from src_hung.algorithms.spectrum import SpectrumAllocator
    from src_hung.main import compute_traffic_on_ip_link
    from src_hung.model.demand import Demand
    from src_hung.model.lightpath import Lightpath
    from src_hung.model.state import MultiLayerState
    from src_hung.objective.cost_func import CostCalculator
    return CrossLayerSA, SpectrumAllocator, Demand, Lightpath, MultiLayerState, CostCalculator


def _graphs(instance: StrictInstance):
    """Directed working graphs for the SA.

    An undirected instance stores one canonical arc per link and one canonical
    edge per fibre; both have to be expanded here, or the optical graph is
    disconnected and half the IP links simply do not exist for the SA.
    """
    both_ways = instance.is_undirected
    optical = nx.DiGraph()
    optical.add_nodes_from(instance.optical_nodes)
    for u, v, weight in instance.optical_edges:
        optical.add_edge(u, v, weight=weight, capacity=instance.capacity)
        if both_ways:
            optical.add_edge(v, u, weight=weight, capacity=instance.capacity)
    ip = nx.DiGraph()
    ip.add_nodes_from(instance.ip_nodes)
    for u, v in instance.ip_arcs:
        length = nx.shortest_path_length(
            optical, instance.ip_to_optical[u], instance.ip_to_optical[v], weight="weight"
        )
        ip.add_edge(u, v, weight=length)
        if both_ways:
            ip.add_edge(v, u, weight=length)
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
    # Shared helper, so a lightpath the SA placed on the reverse orientation of
    # an undirected link resolves to that link rather than being discarded as
    # a decode failure.
    arc_idx = instance.arc_lookup()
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
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.instrumentation: Dict[str, int] = {
                "candidate_requests": 0,
                "strict_validator_calls": 0,
                "full_evaluations": 0,
                "feasibility_checks": 0,
            }
            self.last_report = None

        def calculate_objective(self, state, return_details: bool = False):
            self.instrumentation["candidate_requests"] += 1
            value, details = super().calculate_objective(state, return_details=True)
            if math.isfinite(value):
                self.instrumentation["strict_validator_calls"] += 1
                self.instrumentation["full_evaluations"] += 1
                report = validator.evaluate(_decoded_from_state(instance, state))
                self.last_report = report
                details["strict_mbb_report"] = report.as_dict()
                if not report.feasible:
                    value = math.inf
                    details["feasible"] = False
            return (value, details) if return_details else value

        def is_feasible(self, state, check_reconfiguration: bool = True):
            self.instrumentation["feasibility_checks"] += 1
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
           iterations_per_temperature: int = 80, evaluation_budget: Optional[int] = None,
           stop_on_bound: bool = False) -> SAAdapterResult:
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
    # This is the original SA schedule, written out here solely to expose
    # direct counters and a certified-bound stop.  Neighbour generation and
    # Metropolis acceptance remain methods of the unchanged SA class.
    start = perf_counter()
    current_cost = cost.calculate_objective(sa.current_state)
    best_cost = cost.calculate_objective(sa.best_state)
    if not math.isfinite(current_cost):
        raise ValueError("Initial state is infeasible. SA needs a feasible baseline.")
    sa.history.append(best_cost)
    lower_bound = max(0, len(instance.baseline.lightpaths) - instance.rho)
    stop_reason = "temperature_schedule"
    bound_hit = bool(cost.last_report and cost.last_report.feasible
                     and cost.last_report.total_lightpaths == lower_bound)
    while sa.T > sa.T_min and not (stop_on_bound and bound_hit):
        for _ in range(sa.iterations_per_temperature):
            if evaluation_budget is not None and cost.instrumentation["full_evaluations"] >= evaluation_budget:
                stop_reason = "evaluation_budget"
                break
            new_state = sa.generate_neighbor(sa.current_state)
            new_cost = cost.calculate_objective(new_state)
            if not math.isfinite(new_cost):
                sa.stats["rejected_infeasible_moves"] += 1
                continue
            delta = new_cost - current_cost
            if sa._accept(delta):
                sa.current_state = new_state
                current_cost = new_cost
                sa.stats["accepted_moves"] += 1
                if current_cost < best_cost:
                    sa.best_state = new_state.deepcopy()
                    best_cost = current_cost
                    report_now = cost.last_report
                    bound_hit = bool(report_now and report_now.feasible
                                      and report_now.total_lightpaths == lower_bound)
                    if stop_on_bound and bound_hit:
                        stop_reason = "optimal_bound"
                        break
        sa.history.append(best_cost)
        if stop_reason in {"evaluation_budget", "optimal_bound"}:
            break
        sa.T *= sa.cooling_rate
    best = sa.best_state
    decoded = _decoded_from_state(instance, best)
    report = StrictValidator(instance).evaluate(decoded)
    stats: Dict[str, Any] = dict(sa.stats)
    stats.update(cost.instrumentation)
    stats["stop_reason"] = stop_reason
    stats["optimality_certified"] = report.feasible and report.total_lightpaths == lower_bound
    return SAAdapterResult(
        decoded, report, list(sa.history), int(cost.instrumentation["full_evaluations"]),
        perf_counter() - start, stats,
    )

