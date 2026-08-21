"""Create schema-v2 benchmark instances from the SA implementation.

Unlike the old converter this preserves every directed arc and exports the
exact SA initial state z0.  It intentionally has no machine-specific path.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import sys
from typing import Dict, List, Tuple

import networkx as nx

from strict_eon import DemandSpec, LightpathGene, StrictChromosome, StrictInstance, assign_hashes, save_instance

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _add_sa_repo(path: str | Path) -> Path:
    root = Path(path).resolve()
    if not (root / "src_hung").is_dir():
        raise FileNotFoundError(f"SA repository not found: {root}")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


def _k_paths(graph: nx.DiGraph, source: int, target: int, k: int) -> List[List[int]]:
    try:
        return [list(path) for _, path in zip(range(k), nx.shortest_simple_paths(graph, source, target, weight="weight"))]
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []


def _ordered_route(state, demand) -> List[int]:
    outgoing: Dict[int, int] = {}
    for demand_id, u, v in state.x:
        if demand_id == demand.id and state.x[(demand_id, u, v)] == 1:
            outgoing[u] = v
    path = [demand.s]
    while path[-1] != demand.t:
        nxt = outgoing.get(path[-1])
        if nxt is None or nxt in path:
            raise ValueError(f"Could not reconstruct initial route for {demand.id}")
        path.append(nxt)
    return path


def build_shared_instance(sa_repo: str | Path, config: dict, num_demands: int, case_seed: int) -> StrictInstance:
    _add_sa_repo(sa_repo)
    from src_hung.main import initialize_state_multilayer
    from src_hung.model.demand import generate_random_demands
    from src_hung.model.network import generate_multilayer_topology

    net_cfg = config["network"]
    init_cfg = config.get("initialization", {})
    sa_cfg = config.get("sa", {})
    k = int(init_cfg.get("k_shortest", 10))
    physical, ip_graph, mapping = generate_multilayer_topology(
        opt_nodes=net_cfg["opt_nodes"], opt_links=net_cfg["opt_links"],
        ip_nodes=net_cfg["ip_nodes"], ip_links=net_cfg["ip_links"],
        num_slots=net_cfg["num_slots"], lightpath_capacity=net_cfg["lightpath_capacity"],
        seed=int(config.get("random_seed", 42)),
    )
    demands_sa = generate_random_demands(
        num_demands=num_demands, num_ip_nodes=net_cfg["ip_nodes"],
        bw_min=config["demands"]["bw_min"], bw_max=config["demands"]["bw_max"], seed=case_seed,
    )
    initial = initialize_state_multilayer(
        ip_graph=ip_graph, opt_graph=physical.graph, ip_to_opt_map=mapping,
        demands=demands_sa, lightpath_capacity=net_cfg["lightpath_capacity"],
        num_slots=net_cfg["num_slots"], k_shortest=k, seed=case_seed,
    )

    arcs = sorted((int(u), int(v)) for u, v in ip_graph.edges())
    arc_idx = {arc: i for i, arc in enumerate(arcs)}
    optical_paths = [_k_paths(physical.graph, mapping[u], mapping[v], k) for u, v in arcs]
    demand_specs = [DemandSpec(d.id, d.s, d.t, float(d.bandwidth)) for d in demands_sa]
    demand_paths = [_k_paths(ip_graph, d.s, d.t, k) for d in demands_sa]
    route_genes: List[int] = []
    for i, demand in enumerate(demands_sa):
        route = _ordered_route(initial, demand)
        if route not in demand_paths[i]:
            demand_paths[i].append(route)
        route_genes.append(demand_paths[i].index(route))

    baseline: List[LightpathGene] = []
    for lp in initial.lightpath_info.values():
        arc = (int(lp.ip_link[0]), int(lp.ip_link[1]))
        index = arc_idx[arc]
        if lp.opt_path not in optical_paths[index]:
            optical_paths[index].append(list(lp.opt_path))
        baseline.append(LightpathGene(index, optical_paths[index].index(lp.opt_path), int(lp.slot_start)))
    baseline.sort(key=lambda g: (g.ip_arc, g.optical_path, g.slot_hint if g.slot_hint is not None else -1))

    obj = config.get("objective", {})
    instance = StrictInstance(
        parameters={
            "lightpathCapacityGbps": float(net_cfg["lightpath_capacity"]),
            "spectrumSlots": int(net_cfg["num_slots"]),
            "kPaths": k,
            "rhoLimit": int(sa_cfg.get("rho_limit", 35)),
            "pTransponder": float(obj.get("p_transponder", 1.0)),
            "profile": str(config.get("profile", "sa_repo_default")),
            "topologySeed": int(config.get("random_seed", 42)),
            "caseSeed": int(case_seed),
        },
        optical_nodes=sorted(int(x) for x in physical.graph.nodes()),
        optical_edges=sorted((int(u), int(v), float(data.get("weight", 1.0))) for u, v, data in physical.graph.edges(data=True)),
        ip_nodes=sorted(int(x) for x in ip_graph.nodes()),
        ip_to_optical={int(k0): int(v0) for k0, v0 in mapping.items()},
        ip_arcs=arcs,
        optical_paths=optical_paths,
        demands=demand_specs,
        demand_paths=demand_paths,
        baseline=StrictChromosome(route_genes, baseline),
    )
    assign_hashes(instance)
    return instance


def load_sa_config(sa_repo: str | Path, config_path: str | Path) -> dict:
    _add_sa_repo(sa_repo)
    from src_hung.main import load_config
    return load_config(str(config_path))


def parse_points(value: str) -> List[int]:
    return [int(x.strip()) for x in value.split(",") if x.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Export shared strict GA/SA instances")
    parser.add_argument("--sa-repo", required=True, help="Path to Cross-Layer-Optimization_Hung_HUST")
    parser.add_argument("--config", default=None, help="SA YAML config; defaults to <sa-repo>/config/default.yaml")
    parser.add_argument("--demand-points", default="2,4,6,8,10,12,15,18,20,25,30,40,50")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--output-dir", default="datasets/sa_repo_default")
    args = parser.parse_args()
    sa_repo = Path(args.sa_repo).resolve()
    config_path = Path(args.config) if args.config else sa_repo / "config" / "default.yaml"
    config = load_sa_config(sa_repo, config_path)
    output = Path(args.output_dir)
    for demand_count in parse_points(args.demand_points):
        for rep in range(max(1, args.repetitions)):
            seed = int(config.get("random_seed", 42)) + 1000 * demand_count + rep
            instance = build_shared_instance(sa_repo, config, demand_count, seed)
            target = output / f"case_{demand_count}d_seed_{seed}.json"
            save_instance(target, instance)
            print(f"{target}: hash={instance.instance_hash[:12]}, z0={instance.initial_state_hash[:12]}, LPs={len(instance.baseline.lightpaths)}")


if __name__ == "__main__":
    main()
