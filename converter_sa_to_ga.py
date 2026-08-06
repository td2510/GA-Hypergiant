import json
import sys
import os
import networkx as nx

# Add SA repo to path so we can import its topology/demand generation
sa_repo_path = r"d:\workspace\Hypergiant-isp\Cross-Layer-Optimization_Hung_HUST"
sys.path.append(sa_repo_path)

from src_hung.model.network import generate_multilayer_topology
from src_hung.model.demand import generate_random_demands

def k_shortest_simple_paths(graph, source, target, k=3):
    try:
        generator = nx.shortest_simple_paths(graph, source, target, weight="weight")
        paths = []
        for _, path in zip(range(k), generator):
            paths.append(path)
        return paths
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []

def generate_ga_json(output_path, config):
    seed = config.get("random_seed", 42)
    net_cfg = config["network"]
    demand_cfg = config["demands"]

    print(f"Generating SA topology for {output_path} (Seed: {seed})...")
    physical_net, ip_graph, ip_to_opt_map = generate_multilayer_topology(
        opt_nodes=net_cfg["opt_nodes"],
        opt_links=net_cfg["opt_links"],
        ip_nodes=net_cfg["ip_nodes"],
        ip_links=net_cfg["ip_links"],
        num_slots=net_cfg["num_slots"],
        lightpath_capacity=net_cfg["lightpath_capacity"],
        seed=seed,
    )
    opt_graph = physical_net.graph

    print(f"Generating {demand_cfg['num_demands']} demands...")
    demands = generate_random_demands(
        num_demands=demand_cfg["num_demands"],
        num_ip_nodes=net_cfg["ip_nodes"],
        bw_min=demand_cfg["bw_min"],
        bw_max=demand_cfg["bw_max"],
        seed=seed,
    )

    ga_json = {
        "parameters": {
            "lightpathCapacityGbps": float(net_cfg["lightpath_capacity"]),
            "maxUtilization": 1.0,  # Match SA logic (no util cap)
            "kPaths": 3,
            "spectrumSlots": net_cfg["num_slots"],
            "guardband": 0,
        },
        "opticalNodes": [
            {"id": n, "name": f"Opt_{n}"} for n in opt_graph.nodes()
        ],
        "ipNodes": [
            {
                "id": n, 
                "name": f"IP_{n}",
                "transceivers": 999, # SA has no transceiver limit
                "opticalNodeId": ip_to_opt_map[n]
            }
            for n in ip_graph.nodes()
        ],
        "opticalLinks": [],
        "candidateIpLinks": [],
        "demands": []
    }

    # Optical Links
    for u, v, data in opt_graph.edges(data=True):
        if u < v: # Add each undirected edge once
            ga_json["opticalLinks"].append({
                "src": u,
                "dst": v,
                "wavelengthCapacity": 999, # SA doesn't limit lightpaths per fiber except by spectrum slots
                "spectrumSlots": net_cfg["num_slots"],
                "lengthKm": float(data.get("weight", 10.0))
            })

    # IP Links (Sparse)
    for u, v in ip_graph.edges():
        if u < v: # Undirected IP edges
            opt_paths = k_shortest_simple_paths(opt_graph, ip_to_opt_map[u], ip_to_opt_map[v], k=3)
            formatted_paths = []
            for path in opt_paths:
                hops = []
                for i in range(len(path) - 1):
                    hops.append({"src": path[i], "dst": path[i+1]})
                formatted_paths.append(hops)
            
            ga_json["candidateIpLinks"].append({
                "src": u,
                "dst": v,
                "opticalPaths": formatted_paths
            })

    # Demands
    for d in demands:
        ga_json["demands"].append({
            "source": d.s,
            "destination": d.t,
            "volume": float(d.bandwidth)
        })

    with open(output_path, 'w') as f:
        json.dump(ga_json, f, indent=2)
    print(f"Successfully generated {output_path}")
    print(f"IP Nodes: {len(ga_json['ipNodes'])}, IP Links: {len(ga_json['candidateIpLinks'])}")
    print(f"Demands: {len(ga_json['demands'])}\n")

if __name__ == '__main__':
    # Test Scenario 1: Small config (few demands)
    cfg_small = {
        "random_seed": 42,
        "network": {
            "opt_nodes": 10, "opt_links": 14,
            "ip_nodes": 6, "ip_links": 8,
            "num_slots": 70, "lightpath_capacity": 80
        },
        "demands": {
            "num_demands": 10, "bw_min": 20, "bw_max": 100
        }
    }
    
    # Test Scenario 2: Large config (110 demands matching SA's yaml)
    cfg_large = {
        "random_seed": 42,
        "network": {
            "opt_nodes": 10, "opt_links": 14,
            "ip_nodes": 6, "ip_links": 8,
            "num_slots": 70, "lightpath_capacity": 80
        },
        "demands": {
            "num_demands": 110, "bw_min": 20, "bw_max": 100
        }
    }
    
    os.makedirs("sample_networks", exist_ok=True)
    generate_ga_json("sample_networks/sa_small.json", cfg_small)
    generate_ga_json("sample_networks/sa_large.json", cfg_large)
