"""Reproducible GA/SA study focused on reducing lightpaths.

The previous refinement artifacts are deliberately not read here.  This module
creates a locked, new 20--100 demand matrix, freezes each baseline before any
solver is invoked, and stores enough accounting to distinguish optimisation
time from checkpoint and wall-clock time.
"""

from __future__ import annotations

import csv
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import pickle
import random
from time import perf_counter
from typing import Any, Dict, Iterable, List, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from converter_sa_to_ga import _add_sa_repo, _k_paths, _ordered_route, load_sa_config
from sa_adapter import run_sa
from strict_decoder import StrictValidator
from strict_eon import (
    DecodedSolution,
    DemandSpec,
    LightpathAllocation,
    LightpathGene,
    StrictChromosome,
    StrictInstance,
    assign_hashes,
    load_instance,
    save_instance,
)
from strict_ga import StrictGAConfig, StrictGAEngine, StrictGAResult


ROOT = Path(__file__).resolve().parent
DEFAULT_SA_REPO = ROOT.parent / "Cross-Layer-Optimization_Hung_HUST"
BASELINES = ("random-k-shortest", "shortest-path")
TRAFFICS = ("uniform", "hotspot")
PHASES = {
    "pilot": {"demands": (20, 60, 100), "budget": 10_000, "offset": 710_000},
    "validation": {"demands": (20, 40, 60, 80, 90, 100), "budget": 33_409, "offset": 810_000},
}
GA_LABELS = {
    "complete": "GA_REFERENCE",
    "lightpath_move": "GA_MOVE",
    "lightpath_beam": "GA",
}

RUN_FIELDS = [
    "phase", "case_id", "traffic_profile", "baseline_strategy", "num_demands",
    "demand_seed", "baseline_seed", "algorithm_seed", "algorithm", "profile",
    "instance_hash", "initial_state_hash", "initial_lightpaths", "lightpaths", "feasible",
    "lightpath_lower_bound", "gap_to_lower_bound", "optimality_certified",
    "evaluations_to_bound", "runtime_to_bound_s", "stop_reason", "budget_completed",
    "candidate_requests", "full_evaluations", "cache_hits", "validator_calls",
    "surrogate_proposals", "optimization_runtime_s", "checkpoint_io_s", "wall_clock_s",
    "generations", "reconfiguration_distance", "delay_cost", "added_lightpaths",
    "removed_lightpaths", "accounting_basis", "parallel_workers", "algorithm_order", "status", "error",
]
HISTORY_FIELDS = [
    "phase", "case_id", "traffic_profile", "baseline_strategy", "num_demands", "algorithm_seed",
    "algorithm", "profile", "generation", "evaluations", "evaluation_requests", "cache_hits",
    "best_lightpaths", "lightpath_lower_bound", "gap_to_lower_bound", "feasible_rate",
    "unique_ratio", "routing_diversity", "lightpath_diversity", "diversity", "mutation_rate",
    "stagnant_generations", "immigrants",
]
OPERATOR_FIELDS = [
    "phase", "case_id", "traffic_profile", "baseline_strategy", "num_demands", "algorithm_seed",
    "algorithm", "profile", "operator", "calls", "proposals", "surrogate_improving", "generated",
    "feasible", "best_improving", "time_s",
]


def _file_hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def _atomic_json(path: Path, payload: Any) -> None:
    _atomic_bytes(path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def _atomic_pickle(path: Path, payload: Any) -> None:
    _atomic_bytes(path, pickle.dumps(payload, protocol=pickle.HIGHEST_PROTOCOL))


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, path)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _implementation_hashes() -> Dict[str, str]:
    names = ("lightpath_study.py", "strict_ga.py", "strict_decoder.py", "strict_eon.py", "sa_adapter.py")
    return {name: _file_hash(ROOT / name) for name in names}


def _case_seeds(phase: str, demand: int, baseline_index: int, traffic_index: int) -> Tuple[int, int]:
    # Phase offsets are deliberately disjoint.  The two baseline strategies
    # share traffic data but have distinct baseline RNG streams.
    demand_seed = PHASES[phase]["offset"] + demand * 100 + traffic_index
    baseline_seed = PHASES[phase]["offset"] + 50_000 + demand * 100 + traffic_index * 10 + baseline_index
    return int(demand_seed), int(baseline_seed)


def _algorithm_seed(phase: str, demand: int, baseline_index: int, traffic_index: int, replicate: int) -> int:
    return int(PHASES[phase]["offset"] + 200_000 + demand * 100 + baseline_index * 10 + traffic_index * 3 + replicate)


def _make_demands(nodes: Sequence[int], count: int, traffic: str, seed: int) -> List[DemandSpec]:
    rng = random.Random(seed)
    nodes = sorted(int(node) for node in nodes)
    hotspot_count = max(1, math.ceil(0.2 * len(nodes)))
    hotspots = set(rng.sample(nodes, hotspot_count)) if traffic == "hotspot" else set()
    demands: List[DemandSpec] = []
    for index in range(count):
        source = rng.choice(nodes)
        if traffic == "hotspot" and rng.random() < 0.60:
            destinations = sorted(hotspots - {source})
            destination = rng.choice(destinations or [node for node in nodes if node != source])
        else:
            destination = rng.choice([node for node in nodes if node != source])
        demands.append(DemandSpec(f"d{index}", source, destination, float(rng.randint(20, 100))))
    return demands


def _strict_baseline_decoded(instance: StrictInstance) -> DecodedSolution:
    allocations = [
        LightpathAllocation(gene.ip_arc, gene.optical_path, int(gene.slot_hint))
        for gene in instance.baseline.lightpaths if gene.slot_hint is not None
    ]
    return DecodedSolution(instance.baseline.copy(), allocations)


def _shortest_baseline(instance: StrictInstance) -> StrictChromosome:
    """Build shortest IP / shortest feasible optical / first-fit baseline."""
    routing = [0 for _ in instance.demands]
    arc_index = {arc: index for index, arc in enumerate(instance.ip_arcs)}
    loads: Dict[int, float] = {}
    for d_idx, demand in enumerate(instance.demands):
        path = instance.demand_paths[d_idx][0]
        for arc in zip(path, path[1:]):
            index = arc_index[arc]
            loads[index] = loads.get(index, 0.0) + demand.bandwidth
    occupied: Dict[Tuple[int, int], set[int]] = {}
    genes: List[LightpathGene] = []
    for arc in sorted(loads):
        required = max(0, math.ceil((loads[arc] - 1e-9) / instance.capacity))
        for _ in range(required):
            selected = None
            for path_index, path in enumerate(instance.optical_paths[arc]):
                edges = list(zip(path, path[1:]))
                for slot in range(instance.slots):
                    if all(slot not in occupied.setdefault(edge, set()) for edge in edges):
                        selected = (path_index, slot, edges)
                        break
                if selected is not None:
                    break
            if selected is None:
                raise ValueError(f"shortest-path baseline has no spectrum for IP arc {instance.ip_arcs[arc]}")
            path_index, slot, edges = selected
            for edge in edges:
                occupied.setdefault(edge, set()).add(slot)
            genes.append(LightpathGene(arc, path_index, slot))
    return StrictChromosome(routing, genes)


def build_study_instance(sa_repo: Path, config: Dict[str, Any], *, phase: str, demand: int,
                         traffic: str, baseline_strategy: str, demand_seed: int,
                         baseline_seed: int) -> StrictInstance:
    """Build one frozen instance and its strict-valid baseline without solver input."""
    _add_sa_repo(sa_repo)
    from src_hung.main import initialize_state_multilayer
    from src_hung.model.demand import Demand
    from src_hung.model.network import generate_multilayer_topology

    net = config["network"]
    k = int(config.get("initialization", {}).get("k_shortest", 10))
    physical, ip_graph, mapping = generate_multilayer_topology(
        opt_nodes=net["opt_nodes"], opt_links=net["opt_links"], ip_nodes=net["ip_nodes"],
        ip_links=net["ip_links"], num_slots=net["num_slots"],
        lightpath_capacity=net["lightpath_capacity"], seed=int(config.get("random_seed", 42)),
    )
    arcs = sorted((int(u), int(v)) for u, v in ip_graph.edges())
    arc_index = {arc: index for index, arc in enumerate(arcs)}
    optical_paths = [_k_paths(physical.graph, mapping[u], mapping[v], k) for u, v in arcs]
    demand_specs = _make_demands(sorted(ip_graph.nodes()), demand, traffic, demand_seed)
    demand_paths = [_k_paths(ip_graph, item.source, item.destination, k) for item in demand_specs]
    if any(not paths for paths in demand_paths) or any(not paths for paths in optical_paths):
        raise ValueError("Topology candidate-path policy cannot provision this study instance")

    parameters = {
        "lightpathCapacityGbps": float(net["lightpath_capacity"]), "spectrumSlots": int(net["num_slots"]),
        "kPaths": k, "rhoLimit": int(config.get("sa", {}).get("rho_limit", 50)),
        "pTransponder": float(config.get("objective", {}).get("p_transponder", 1.0)),
        "profile": "ga_lightpath_study", "topologySeed": int(config.get("random_seed", 42)),
        "studyPhase": phase, "trafficProfile": traffic, "baselineStrategy": baseline_strategy,
        "demandSeed": demand_seed, "baselineSeed": baseline_seed,
    }
    instance = StrictInstance(
        parameters=parameters,
        optical_nodes=sorted(int(node) for node in physical.graph.nodes()),
        optical_edges=sorted((int(u), int(v), float(data.get("weight", 1.0)))
                             for u, v, data in physical.graph.edges(data=True)),
        ip_nodes=sorted(int(node) for node in ip_graph.nodes()),
        ip_to_optical={int(key): int(value) for key, value in mapping.items()}, ip_arcs=arcs,
        optical_paths=optical_paths, demands=demand_specs, demand_paths=demand_paths,
        baseline=StrictChromosome([], []),
    )
    if baseline_strategy == "shortest-path":
        instance.baseline = _shortest_baseline(instance)
    elif baseline_strategy == "random-k-shortest":
        demands_sa = [Demand(item.id, item.source, item.destination, item.bandwidth) for item in demand_specs]
        initial = initialize_state_multilayer(
            ip_graph=ip_graph, opt_graph=physical.graph, ip_to_opt_map=mapping, demands=demands_sa,
            lightpath_capacity=instance.capacity, num_slots=instance.slots, k_shortest=k, seed=baseline_seed,
        )
        routes: List[int] = []
        for index, demand_sa in enumerate(demands_sa):
            route = _ordered_route(initial, demand_sa)
            if route not in instance.demand_paths[index]:
                instance.demand_paths[index].append(route)
            routes.append(instance.demand_paths[index].index(route))
        genes: List[LightpathGene] = []
        for lightpath in initial.lightpath_info.values():
            arc = (int(lightpath.ip_link[0]), int(lightpath.ip_link[1]))
            index = arc_index[arc]
            path = list(lightpath.opt_path)
            if path not in instance.optical_paths[index]:
                instance.optical_paths[index].append(path)
            genes.append(LightpathGene(index, instance.optical_paths[index].index(path), int(lightpath.slot_start)))
        instance.baseline = StrictChromosome(routes, sorted(genes, key=lambda gene: (gene.ip_arc, gene.optical_path, gene.slot_hint or -1)))
    else:
        raise ValueError(f"Unknown baseline strategy: {baseline_strategy}")
    assign_hashes(instance)
    report = StrictValidator(instance).evaluate(_strict_baseline_decoded(instance))
    if not report.feasible:
        raise ValueError(f"Baseline is not strict-feasible: {report.as_dict()}")
    return instance


def prepare_manifest(root: Path, sa_repo: Path, phase: str) -> Dict[str, Any]:
    if phase not in PHASES:
        raise ValueError(f"Unknown phase: {phase}")
    manifest_path = root / "manifest" / f"{phase}_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in manifest["instances"]:
            if item["status"] == "ready":
                path = root / item["instance_file"]
                if not path.exists() or _file_hash(path) != item["file_hash"]:
                    raise ValueError(f"Locked manifest input changed: {path}")
        return manifest
    config = load_sa_config(sa_repo, sa_repo / "config" / "default.yaml")
    entries: List[Dict[str, Any]] = []
    for demand in PHASES[phase]["demands"]:
        for baseline_index, baseline in enumerate(BASELINES):
            for traffic_index, traffic in enumerate(TRAFFICS):
                demand_seed, baseline_seed = _case_seeds(phase, demand, baseline_index, traffic_index)
                case_id = f"{phase}_{demand}d_{traffic}_{baseline}"
                relative = Path("instances") / phase / f"{case_id}.json"
                target = root / relative
                item: Dict[str, Any] = {
                    "case_id": case_id, "phase": phase, "num_demands": demand,
                    "traffic_profile": traffic, "baseline_strategy": baseline,
                    "demand_seed": demand_seed, "baseline_seed": baseline_seed,
                    "instance_file": str(relative).replace("\\", "/"),
                }
                try:
                    instance = build_study_instance(
                        sa_repo, config, phase=phase, demand=demand, traffic=traffic,
                        baseline_strategy=baseline, demand_seed=demand_seed, baseline_seed=baseline_seed,
                    )
                    save_instance(target, instance)
                    item.update({"status": "ready", "instance_hash": instance.instance_hash,
                                 "initial_state_hash": instance.initial_state_hash,
                                 "initial_lightpaths": len(instance.baseline.lightpaths),
                                 "file_hash": _file_hash(target)})
                except Exception as exc:  # retained as an auditable excluded pair
                    item.update({"status": "baseline_error", "error": str(exc)})
                entries.append(item)
    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "phase": phase,
        "topology": {"capacity_gbps": 100, "spectrum_slots": 120, "rho": 50, "candidate_paths": 10},
        "traffic": {"uniform_bandwidth_gbps": [20, 100], "hotspot_destination_share": 0.60,
                    "hotspot_node_share": 0.20},
        "instances": entries, "implementation_hashes": _implementation_hashes(),
    }
    _atomic_json(manifest_path, manifest)
    return manifest


def _result_payload(result: StrictGAResult, instance: StrictInstance, entry: Dict[str, Any],
                    algorithm_seed: int, profile: str, workers: int, order: Sequence[str]) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    report = result.best_report
    row = {
        "phase": entry["phase"], "case_id": entry["case_id"], "traffic_profile": entry["traffic_profile"],
        "baseline_strategy": entry["baseline_strategy"], "num_demands": entry["num_demands"],
        "demand_seed": entry["demand_seed"], "baseline_seed": entry["baseline_seed"],
        "algorithm_seed": algorithm_seed, "algorithm": GA_LABELS[profile], "profile": profile,
        "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
        "initial_lightpaths": len(instance.baseline.lightpaths), "lightpaths": report.total_lightpaths,
        "feasible": report.feasible, "lightpath_lower_bound": result.lightpath_lower_bound,
        "gap_to_lower_bound": result.gap_to_lower_bound, "optimality_certified": result.optimality_certified,
        "evaluations_to_bound": result.evaluations_to_bound or "",
        "runtime_to_bound_s": "" if result.runtime_to_bound_s is None else result.runtime_to_bound_s,
        "stop_reason": result.stop_reason, "budget_completed": result.budget_completed,
        "candidate_requests": result.evaluation_requests, "full_evaluations": result.evaluations,
        "cache_hits": result.cache_hits, "validator_calls": result.validator_calls,
        "surrogate_proposals": result.surrogate_proposals, "optimization_runtime_s": result.runtime_s,
        "checkpoint_io_s": result.checkpoint_io_s, "wall_clock_s": result.wall_clock_s,
        "generations": result.generations, "reconfiguration_distance": report.reconfiguration_distance,
        "delay_cost": report.delay_cost, "added_lightpaths": report.added_lightpaths,
        "removed_lightpaths": report.removed_lightpaths, "accounting_basis": "instrumented_unique_decode_validate",
        "parallel_workers": workers, "algorithm_order": ",".join(order), "status": "ok", "error": "",
    }
    prefix = {key: row[key] for key in ("phase", "case_id", "traffic_profile", "baseline_strategy", "num_demands", "algorithm_seed", "algorithm", "profile")}
    history = [{**prefix, **asdict(item)} for item in result.history]
    operators = []
    for name, values in result.operator_stats.items():
        operators.append({**prefix, "operator": name, **values})
    solution = {
        "run": row, "routing_genes": result.best_chromosome.routing_genes,
        "lightpath_genes": [asdict(gene) for gene in result.best_chromosome.lightpaths],
        "allocations": [asdict(allocation) for allocation in result.best_decoded.allocations],
        "constraint_report": report.as_dict(),
    }
    return row, history, operators, solution


def _ga_fingerprint(instance: StrictInstance, profile: str, algorithm_seed: int, budget: int) -> str:
    payload = {
        "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
        "profile": profile, "algorithm_seed": algorithm_seed, "population": 20,
        "budget": budget, "max_generations": 10_000, "checkpoint_evaluations": [33_177, 33_409],
        "implementation_hashes": _implementation_hashes(),
    }
    return sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _run_ga(instance: StrictInstance, entry: Dict[str, Any], *, profile: str, algorithm_seed: int,
            budget: int, study_root: Path, workers: int, order: Sequence[str], resume: bool,
            log_path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    fingerprint = _ga_fingerprint(instance, profile, algorithm_seed, budget)
    prefix = f"{entry['case_id']}_seed{algorithm_seed}_{profile}"
    checkpoint = study_root / "raw_results" / "checkpoints" / entry["phase"] / f"{prefix}.pkl"
    completed = checkpoint.with_suffix(".complete.pkl")
    if resume and completed.exists():
        payload = pickle.loads(completed.read_bytes())
        if payload.get("fingerprint") != fingerprint:
            raise ValueError(f"Incompatible completed checkpoint: {completed}")
        result = payload["result"]
        return _result_payload(result, instance, entry, algorithm_seed, profile, workers, order)

    def save_progress(state: Dict[str, Any]) -> None:
        _atomic_pickle(checkpoint, {"fingerprint": fingerprint, "state": state})

    def progress(message: Dict[str, Any]) -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        message = {"at_utc": datetime.now(timezone.utc).isoformat(), "profile": profile, **message}
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(message, sort_keys=True) + "\n")

    state = None
    if resume and checkpoint.exists():
        payload = pickle.loads(checkpoint.read_bytes())
        if payload.get("fingerprint") != fingerprint:
            raise ValueError(f"Incompatible progress checkpoint: {checkpoint}")
        state = payload["state"]
    config = StrictGAConfig(
        population_size=20, evaluation_budget=budget, max_generations=10_000,
        crossover_rate=0.85, mutation_rate=0.25, elite_ratio=0.10, tournament_size=3,
        local_search_trials=0, immigrant_fraction=0.08, stagnation_window=20, restart_interval=100,
        seed=algorithm_seed, profile=profile, stop_on_bound=True,
        checkpoint_evaluations=(33_177, 33_409), checkpoint_interval_s=300.0,
        checkpoint_callback=save_progress, progress_interval_s=10.0, progress_callback=progress,
    )
    result = StrictGAEngine(instance, config).run(state)
    _atomic_pickle(completed, {"fingerprint": fingerprint, "result": result,
                                "completed_at_utc": datetime.now(timezone.utc).isoformat()})
    return _result_payload(result, instance, entry, algorithm_seed, profile, workers, order)


def _run_sa_payload(instance: StrictInstance, entry: Dict[str, Any], *, algorithm_seed: int,
                    budget: int, sa_repo: Path, workers: int, order: Sequence[str]) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    result = run_sa(instance, sa_repo, seed=algorithm_seed, t_max=1500.0, t_min=1.0,
                    cooling_rate=0.95, iterations_per_temperature=3,
                    evaluation_budget=budget, stop_on_bound=True)
    report = result.report
    lower = max(0, len(instance.baseline.lightpaths) - instance.rho)
    certified = report.feasible and report.total_lightpaths == lower
    row = {
        "phase": entry["phase"], "case_id": entry["case_id"], "traffic_profile": entry["traffic_profile"],
        "baseline_strategy": entry["baseline_strategy"], "num_demands": entry["num_demands"],
        "demand_seed": entry["demand_seed"], "baseline_seed": entry["baseline_seed"],
        "algorithm_seed": algorithm_seed, "algorithm": "SA", "profile": "sa_current_schedule",
        "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
        "initial_lightpaths": len(instance.baseline.lightpaths), "lightpaths": report.total_lightpaths,
        "feasible": report.feasible, "lightpath_lower_bound": lower,
        "gap_to_lower_bound": report.total_lightpaths - lower if report.feasible else "",
        "optimality_certified": certified, "evaluations_to_bound": result.evaluations if certified else "",
        "runtime_to_bound_s": result.runtime_s if certified else "", "stop_reason": result.stats.get("stop_reason", ""),
        "budget_completed": result.evaluations >= budget, "candidate_requests": result.stats.get("candidate_requests", ""),
        "full_evaluations": result.evaluations, "cache_hits": 0,
        "validator_calls": result.stats.get("strict_validator_calls", ""), "surrogate_proposals": 0,
        "optimization_runtime_s": result.runtime_s, "checkpoint_io_s": 0.0, "wall_clock_s": result.runtime_s,
        "generations": len(result.history), "reconfiguration_distance": report.reconfiguration_distance,
        "delay_cost": report.delay_cost, "added_lightpaths": report.added_lightpaths,
        "removed_lightpaths": report.removed_lightpaths, "accounting_basis": "direct_strict_cost_instrumentation",
        "parallel_workers": workers, "algorithm_order": ",".join(order), "status": "ok", "error": "",
    }
    history = []
    for index, value in enumerate(result.history):
        history.append({
            "phase": entry["phase"], "case_id": entry["case_id"], "traffic_profile": entry["traffic_profile"],
            "baseline_strategy": entry["baseline_strategy"], "num_demands": entry["num_demands"],
            "algorithm_seed": algorithm_seed, "algorithm": "SA", "profile": "sa_current_schedule",
            "generation": index, "evaluations": min(result.evaluations, 2 + index * 3),
            "evaluation_requests": min(result.stats.get("candidate_requests", result.evaluations), 2 + index * 3),
            "cache_hits": 0, "best_lightpaths": value, "lightpath_lower_bound": lower,
            "gap_to_lower_bound": value - lower, "feasible_rate": "", "unique_ratio": "",
            "routing_diversity": "", "lightpath_diversity": "", "diversity": "", "mutation_rate": "",
            "stagnant_generations": "", "immigrants": "",
        })
    solution = {
        "run": row,
        "routing_genes": result.decoded.chromosome.routing_genes,
        "lightpath_genes": [asdict(gene) for gene in result.decoded.chromosome.lightpaths],
        "allocations": [asdict(allocation) for allocation in result.decoded.allocations],
        "constraint_report": report.as_dict(),
    }
    return row, history, [], solution


def _run_case_task(task: Dict[str, Any]) -> Path:
    root = Path(task["root"])
    entry = task["entry"]
    instance = load_instance(root / entry["instance_file"])
    StrictValidator(instance).evaluate(_strict_baseline_decoded(instance))
    definitions = task["definitions"]
    rotation = task["replicate"] % len(definitions)
    order = definitions[rotation:] + definitions[:rotation]
    runs: List[Dict[str, Any]] = []
    history: List[Dict[str, Any]] = []
    operators: List[Dict[str, Any]] = []
    solutions: Dict[str, Any] = {}
    log_path = root / "raw_results" / "logs" / entry["phase"] / f"{entry['case_id']}_seed{task['algorithm_seed']}.jsonl"
    try:
        for kind in order:
            if kind == "SA":
                output = _run_sa_payload(instance, entry, algorithm_seed=task["algorithm_seed"], budget=task["budget"],
                                         sa_repo=Path(task["sa_repo"]), workers=task["workers"], order=order)
            else:
                output = _run_ga(instance, entry, profile=kind, algorithm_seed=task["algorithm_seed"],
                                 budget=task["budget"], study_root=root, workers=task["workers"],
                                 order=order, resume=task["resume"], log_path=log_path)
            row, each_history, each_operators, solution = output
            runs.append(row); history.extend(each_history); operators.extend(each_operators)
            solution_key = f"{entry['case_id']}_seed{task['algorithm_seed']}_{row['algorithm']}"
            solutions[solution_key] = solution
    except Exception as exc:
        runs.append({
            "phase": entry["phase"], "case_id": entry["case_id"], "traffic_profile": entry["traffic_profile"],
            "baseline_strategy": entry["baseline_strategy"], "num_demands": entry["num_demands"],
            "demand_seed": entry["demand_seed"], "baseline_seed": entry["baseline_seed"],
            "algorithm_seed": task["algorithm_seed"], "algorithm": "TASK", "profile": "",
            "instance_hash": instance.instance_hash, "initial_state_hash": instance.initial_state_hash,
            "status": "error", "error": repr(exc), "parallel_workers": task["workers"],
        })
    task_file = root / "raw_results" / "tasks" / entry["phase"] / f"{entry['case_id']}_seed{task['algorithm_seed']}.json"
    _atomic_json(task_file, {"task": task, "runs": runs, "history": history, "operators": operators, "solutions": solutions})
    return task_file


def _collect_phase(root: Path, phase: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    runs: List[Dict[str, Any]] = []
    history: List[Dict[str, Any]] = []
    operators: List[Dict[str, Any]] = []
    solutions: Dict[str, Any] = {}
    for path in sorted((root / "raw_results" / "tasks" / phase).glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        runs.extend(payload["runs"]); history.extend(payload["history"]); operators.extend(payload["operators"])
        # Older interrupted workers may have used an algorithm-only dict key;
        # derive the storage name from immutable run metadata instead.
        for solution in payload["solutions"].values():
            run = solution.get("run", {})
            key = f"{run.get('case_id')}_seed{run.get('algorithm_seed')}_{run.get('algorithm')}"
            solutions[key] = solution
    _write_csv(root / "raw_results" / f"{phase}_runs.csv", runs, RUN_FIELDS)
    _write_csv(root / "raw_results" / f"{phase}_convergence.csv", history, HISTORY_FIELDS)
    _write_csv(root / "raw_results" / f"{phase}_operator_stats.csv", operators, OPERATOR_FIELDS)
    solution_dir = root / "raw_results" / "best_solutions" / phase
    for name, solution in solutions.items():
        _atomic_json(solution_dir / f"{name}.json", solution)
    return runs, history, operators, solutions


def _validate_collected_results(root: Path, phase: str, manifest: Dict[str, Any],
                                rows: Sequence[Dict[str, Any]], solutions: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Independently revalidate each emitted solution and paired input hash."""
    failures: List[Dict[str, Any]] = []
    entries = {entry["case_id"]: entry for entry in manifest["instances"] if entry["status"] == "ready"}
    expected_per_seed = 4 if phase == "pilot" else 3
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for row in rows:
        if row.get("status") == "ok":
            grouped.setdefault((row["case_id"], str(row["algorithm_seed"])), []).append(row)
    for key, group in grouped.items():
        hashes = {(row.get("instance_hash"), row.get("initial_state_hash")) for row in group}
        if len(group) != expected_per_seed or len(hashes) != 1:
            failures.append({"phase": phase, "type": "paired_hash_or_count", "case_id": key[0],
                             "algorithm_seed": key[1], "runs": len(group), "hashes": list(hashes)})
    for key, solution in solutions.items():
        run = solution.get("run", {})
        entry = entries.get(run.get("case_id"))
        if entry is None:
            failures.append({"phase": phase, "type": "unknown_case", "solution": key})
            continue
        try:
            instance = load_instance(root / entry["instance_file"])
            chromosome = StrictChromosome(
                [int(value) for value in solution["routing_genes"]],
                [LightpathGene(int(gene["ip_arc"]), int(gene["optical_path"]),
                               None if gene.get("slot_hint") is None else int(gene["slot_hint"]))
                 for gene in solution["lightpath_genes"]],
            )
            decoded = DecodedSolution(
                chromosome,
                [LightpathAllocation(int(value["ip_arc"]), int(value["optical_path"]), int(value["slot"]))
                 for value in solution["allocations"]],
            )
            report = StrictValidator(instance).evaluate(decoded)
            if not report.feasible or report.total_lightpaths != int(run["lightpaths"]):
                failures.append({"phase": phase, "type": "strict_validation", "solution": key,
                                 "case_id": run.get("case_id"), "report": report.as_dict()})
            if run.get("instance_hash") != instance.instance_hash or run.get("initial_state_hash") != instance.initial_state_hash:
                failures.append({"phase": phase, "type": "solution_input_hash", "solution": key})
        except Exception as exc:
            failures.append({"phase": phase, "type": "solution_read", "solution": key, "error": repr(exc)})
    target = root / "raw_results" / "validation_failures.jsonl"
    previous = []
    if target.exists():
        previous = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()
                    and json.loads(line).get("phase") != phase]
    rendered = "".join(json.dumps(value, sort_keys=True) + "\n" for value in previous + failures)
    _atomic_bytes(target, rendered.encode("utf-8"))
    return failures


def _number(row: Dict[str, Any], field: str) -> float:
    value = row.get(field, "")
    return float(value) if value not in ("", None) else math.nan


def _valid_rows(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [row for row in rows if row.get("status") == "ok" and str(row.get("feasible")).lower() == "true"]


def _aggregate(rows: Sequence[Dict[str, Any]], algorithm: str, baseline: str, traffic: str,
               demand: int, field: str) -> Tuple[float, float, float]:
    values = [_number(row, field) for row in _valid_rows(rows)
              if row["algorithm"] == algorithm and row["baseline_strategy"] == baseline
              and row["traffic_profile"] == traffic and int(row["num_demands"]) == demand]
    values = [value for value in values if math.isfinite(value)]
    return (sum(values) / len(values), min(values), max(values)) if values else (math.nan, math.nan, math.nan)


def _plot_comparison(rows: Sequence[Dict[str, Any]], root: Path, phase: str, field: str,
                     filename: str, ylabel: str, logarithmic: bool = False) -> None:
    demands = PHASES[phase]["demands"]
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.0), sharex=True)
    for row_index, baseline in enumerate(BASELINES):
        for column_index, traffic in enumerate(TRAFFICS):
            ax = axes[row_index][column_index]
            for algorithm, color, marker in (("GA", "#2563eb", "o"), ("SA", "#dc2626", "s")):
                means, mins, maxs = zip(*[_aggregate(rows, algorithm, baseline, traffic, demand, field) for demand in demands])
                ax.plot(demands, means, color=color, marker=marker, linewidth=2, label=algorithm)
                ax.fill_between(demands, mins, maxs, color=color, alpha=0.14)
            ax.set_title(f"{baseline}; {traffic}", fontsize=10)
            ax.grid(alpha=0.25)
            if logarithmic:
                ax.set_yscale("log")
            if row_index == 1:
                ax.set_xlabel("Số demand")
            if column_index == 0:
                ax.set_ylabel(ylabel)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2)
    fig.suptitle(f"GA và SA — {phase} (trung bình, min–max của 3 seed)", y=0.98)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(root / filename, dpi=180)
    plt.close(fig)


def _plot_ablation(rows: Sequence[Dict[str, Any]], root: Path) -> None:
    demands = PHASES["pilot"]["demands"]
    labels = (("GA_REFERENCE", "GA đối chứng"), ("GA_MOVE", "GA + move"), ("GA", "GA + beam"))
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.0), sharex=True)
    for row_index, baseline in enumerate(BASELINES):
        for column_index, traffic in enumerate(TRAFFICS):
            ax = axes[row_index][column_index]
            for algorithm, label in labels:
                means = [_aggregate(rows, algorithm, baseline, traffic, demand, "lightpaths")[0] for demand in demands]
                ax.plot(demands, means, marker="o", linewidth=2, label=label)
            ax.set_title(f"{baseline}; {traffic}", fontsize=10); ax.grid(alpha=0.25)
            if row_index == 1: ax.set_xlabel("Số demand")
            if column_index == 0: ax.set_ylabel("Lightpaths")
    handles, labels = axes[0][0].get_legend_handles_labels(); fig.legend(handles, labels, loc="upper center", ncol=3)
    fig.suptitle("Pilot ablation: số lightpath cuối", y=0.98); fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(root / "ga_ablation_lightpaths.png", dpi=180); plt.close(fig)


def _plot_diagnostics(history: Sequence[Dict[str, Any]], rows: Sequence[Dict[str, Any]], root: Path) -> None:
    selected = [row for row in history if row.get("algorithm") == "GA" and row.get("profile") == "lightpath_beam"]
    for field, filename, title, ylabel in (
        ("best_lightpaths", "convergence.png", "Hội tụ GA mới", "Best lightpaths"),
        ("gap_to_lower_bound", "gap_to_bound.png", "Gap tới cận dưới", "Lightpath gap"),
    ):
        fig, ax = plt.subplots(figsize=(8.6, 4.8))
        for demand in PHASES["validation"]["demands"]:
            values = [row for row in selected if int(row["num_demands"]) == demand]
            if not values:
                continue
            values.sort(key=lambda row: (int(row["algorithm_seed"]), int(row["evaluations"])))
            first_seed = values[0]["algorithm_seed"]
            curve = [row for row in values if row["algorithm_seed"] == first_seed]
            ax.plot([int(row["evaluations"]) for row in curve], [_number(row, field) for row in curve], label=f"{demand} demand")
        ax.set(title=title + " (một seed đại diện mỗi demand)", xlabel="Full evaluations", ylabel=ylabel)
        ax.grid(alpha=0.25); ax.legend(ncol=2, fontsize=8); fig.tight_layout(); fig.savefig(root / filename, dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    beam_rows = [row for row in _valid_rows(rows) if row["algorithm"] == "GA"]
    for baseline in BASELINES:
        values = []
        for demand in PHASES["validation"]["demands"]:
            subset = [row for row in beam_rows if row["baseline_strategy"] == baseline and int(row["num_demands"]) == demand]
            reached = [_number(row, "evaluations_to_bound") for row in subset if row.get("evaluations_to_bound") not in ("", None)]
            values.append(sum(reached) / len(reached) if reached else math.nan)
        ax.plot(PHASES["validation"]["demands"], values, marker="o", label=baseline)
    ax.set(title="Evaluations tới cận dưới (GA mới)", xlabel="Số demand", ylabel="Full evaluations")
    ax.grid(alpha=0.25); ax.legend(); fig.tight_layout(); fig.savefig(root / "evaluations_to_bound.png", dpi=180); plt.close(fig)


def _paired_summary(rows: Sequence[Dict[str, Any]], comparator: str) -> Dict[str, Any]:
    beam = {(row["case_id"], row["algorithm_seed"]): row for row in _valid_rows(rows) if row["algorithm"] == "GA"}
    other = {(row["case_id"], row["algorithm_seed"]): row for row in _valid_rows(rows) if row["algorithm"] == comparator}
    diffs = []
    for key, ga in beam.items():
        if key in other:
            diffs.append(_number(ga, "lightpaths") - _number(other[key], "lightpaths"))
    return {
        "pairs": len(diffs), "wins": sum(value < 0 for value in diffs), "draws": sum(value == 0 for value in diffs),
        "losses": sum(value > 0 for value in diffs), "mean_difference": sum(diffs) / len(diffs) if diffs else None,
    }


def _write_report(root: Path, phase: str, rows: Sequence[Dict[str, Any]]) -> None:
    valid = _valid_rows(rows)
    errors = [row for row in rows if row.get("status") != "ok"]
    comparison = _paired_summary(rows, "GA_REFERENCE")
    move = _paired_summary(rows, "GA_MOVE") if phase == "pilot" else {}
    sa = _paired_summary(rows, "SA")
    by_bound = sum(str(row.get("optimality_certified")).lower() == "true" for row in valid)
    lines = [
        f"# Báo cáo {phase}: GA hướng trực tiếp vào giảm lightpath", "",
        "Mỗi dòng so sánh dùng cùng instance hash, baseline hash và algorithm seed. Baseline được tạo và strict-validate trước khi gọi GA hoặc SA.", "",
        f"- Run feasible hoàn tất: **{len(valid)}**; lỗi hoặc bị loại: **{len(errors)}**.",
        f"- Nghiệm chạm cận `L(z0) - rho`: **{by_bound}/{len(valid)}**.",
        "- GA có cache; SA có thể đánh giá lại trạng thái trùng. Cùng số evaluation không đồng nghĩa chi phí CPU hoàn toàn tương đương.",
        "- Runtime được đo trong hai process có thể chạy song song; bảng/ảnh tách `optimization_runtime_s`, `checkpoint_io_s` và `wall_clock_s`.", "",
        "## So sánh ghép cặp", "",
        "| Đối chiếu GA mới trừ đối chiếu | Số cặp | Thắng | Hòa | Thua | Chênh lệch LP trung bình |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, data in (("GA đối chứng", comparison), ("GA + move", move), ("SA", sa)):
        if data:
            mean = "—" if data["mean_difference"] is None else f"{data['mean_difference']:.3f}"
            lines.append(f"| {name} | {data['pairs']} | {data['wins']} | {data['draws']} | {data['losses']} | {mean} |")
    if phase == "validation" and comparison:
        feasible_by_key = {}
        for row in rows:
            if row.get("algorithm") in {"GA", "GA_REFERENCE"} and row.get("status") == "ok":
                feasible_by_key[(row["case_id"], row["algorithm_seed"], row["algorithm"])] = str(row.get("feasible")).lower() == "true"
        feasibility_loss = any(
            feasible_by_key.get((case_id, seed, "GA_REFERENCE"), False)
            and not feasible_by_key.get((case_id, seed, "GA"), False)
            for case_id, seed, _algorithm in feasible_by_key
            if _algorithm == "GA_REFERENCE"
        )
        success = (comparison["mean_difference"] is not None and comparison["mean_difference"] < 0
                   and comparison["wins"] > comparison["losses"] and not feasibility_loss)
        lines.extend(["", "## Kết luận theo tiêu chí đã khóa", "",
                      "GA mới **đạt** tiêu chí cải thiện so với GA đối chứng." if success else
                      "GA mới **chưa đạt** tiêu chí cải thiện so với GA đối chứng; không diễn giải runtime thay cho cải thiện lightpath."])
    if errors:
        lines.extend(["", "## Lỗi/loại trừ", ""] + [f"- `{row.get('case_id')}`: {row.get('error')}" for row in errors])
    _atomic_bytes(root / f"{phase}_report.md", ("\n".join(lines) + "\n").encode("utf-8"))


def run_phase(root: Path, sa_repo: Path, phase: str, *, workers: int = 2, resume: bool = False) -> None:
    manifest = prepare_manifest(root, sa_repo, phase)
    _atomic_json(root / "raw_results" / f"{phase}_execution.json", {
        "phase": phase, "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "budget": PHASES[phase]["budget"], "population": 20, "max_generations": 10_000,
        "checkpoint_evaluations": [33_177, 33_409], "checkpoint_interval_s": 300,
        "workers": workers, "resume": resume, "implementation_hashes": _implementation_hashes(),
        "manifest_file_hash": _file_hash(root / "manifest" / f"{phase}_manifest.json"),
    })
    ready = [entry for entry in manifest["instances"] if entry["status"] == "ready"]
    definitions = ["complete", "lightpath_move", "lightpath_beam", "SA"] if phase == "pilot" else ["complete", "lightpath_beam", "SA"]
    tasks = []
    for entry in ready:
        baseline_index = BASELINES.index(entry["baseline_strategy"])
        traffic_index = TRAFFICS.index(entry["traffic_profile"])
        for replicate in range(3):
            task_file = root / "raw_results" / "tasks" / phase / f"{entry['case_id']}_seed{_algorithm_seed(phase, entry['num_demands'], baseline_index, traffic_index, replicate)}.json"
            if resume and task_file.exists():
                continue
            tasks.append({
                "root": str(root.resolve()), "entry": entry, "definitions": definitions,
                "replicate": replicate,
                "algorithm_seed": _algorithm_seed(phase, entry["num_demands"], baseline_index, traffic_index, replicate),
                "budget": PHASES[phase]["budget"], "workers": workers, "resume": resume, "sa_repo": str(sa_repo.resolve()),
            })
    if workers <= 1:
        for task in tasks:
            _run_case_task(task)
    else:
        with ProcessPoolExecutor(max_workers=min(2, workers)) as pool:
            futures = [pool.submit(_run_case_task, task) for task in tasks]
            for future in as_completed(futures):
                future.result()
    runs, history, operators, solutions = _collect_phase(root, phase)
    _validate_collected_results(root, phase, manifest, runs, solutions)
    _write_report(root, phase, runs)
    if phase == "pilot":
        _plot_ablation(runs, root)
    else:
        _plot_comparison(runs, root, phase, "lightpaths", "comparison_lightpaths.png", "Lightpaths")
        _plot_comparison(runs, root, phase, "optimization_runtime_s", "comparison_runtime.png", "Optimization time (s, log)", True)
        _plot_comparison(runs, root, phase, "wall_clock_s", "comparison_wallclock.png", "Wall-clock time (s, log)", True)
        _plot_diagnostics(history, runs, root)


def prepare_all(root: Path, sa_repo: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for phase in ("pilot", "validation"):
        prepare_manifest(root, sa_repo, phase)
    _atomic_json(root / "source_hashes.json", _implementation_hashes())
    plan = root / "implementation_plan.md"
    if not plan.exists():
        _atomic_bytes(plan, """# Cải tiến GA hướng trực tiếp vào giảm lightpath

## Thiết kế đã khóa

- Topology hiện có; capacity 100 Gbps, spectrum 120 slots, `rho=50`, strict-MBB và tập 10 candidate paths.
- Mỗi phase dùng hai baseline strict-valid: `random-k-shortest` và `shortest-path`; traffic gồm `uniform` và `hotspot` (60% đích thuộc 20% IP node).
- Pilot: demand 20/60/100, 3 seed, GA đối chứng + GA move + GA beam + SA. Kiểm chứng: 20/40/60/80/90/100, 3 seed, GA đối chứng + GA beam + SA.
- `complete` là GA đối chứng đóng băng. `lightpath_move` thử tối đa 12 route thay thế để vượt ngưỡng capacity; `lightpath_beam` thêm beam width 4/depth 4, tối đa 8 demand và 12 mở rộng mỗi mức.
- Mọi ứng viên cuối đều repair, decode spectrum và strict-validate; surrogate chỉ chọn hướng, không chứng nhận feasibility.
- GA/SA dùng cùng instance và baseline hash. GA checkpoint theo ranh giới thế hệ mỗi 300 s; state, RNG, cache và hash cấu hình được giữ để resume.

## Accounting và tiêu chí

Ghi candidate request, full evaluation, cache hit, validator call, surrogate proposal, thời gian operator, optimisation, checkpoint và wall-clock. Dừng sớm chỉ khi nghiệm feasible chạm cận chứng minh `L(z0)-rho`; nếu cận không đạt, tiêu hết budget. Kết luận cải thiện lightpath chỉ khi chênh lệch ghép cặp trung bình âm, số thắng lớn hơn thua và feasibility không giảm.
""".encode("utf-8"))
