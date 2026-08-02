#!/usr/bin/env python3
"""Generate sample JSON network files from the predefined topologies.

Creates sample_networks/small.json, sample_networks/medium.json, sample_networks/large.json
in the user's JSON prototype format.
"""

import json
import os
import sys
from collections import defaultdict

# Add parent dir to path so we can import network.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from network import _TOPOLOGIES, k_shortest_paths, _adjacency


def _build_optical_node_list(N_ip, n_transit, params_k):
    """Build opticalNodes list: N_ip co-located + n_transit transit nodes."""
    nodes = []
    for i in range(N_ip):
        nodes.append({"id": i, "name": f"Opt_{i}"})
    for i in range(N_ip, N_ip + n_transit):
        nodes.append({"id": i, "name": f"Opt_{i}"})
    return nodes


def _build_ip_node_list(N_ip, tx):
    """Build ipNodes list."""
    nodes = []
    for i in range(N_ip):
        nodes.append({
            "id": i,
            "name": f"IP_{i}",
            "transceivers": tx,
            "opticalNodeId": i,  # co-located with optical node i
        })
    return nodes


def _build_optical_links(fibers, wavelength_capacity):
    """Build opticalLinks list from fiber tuples."""
    links = []
    for a, b in fibers:
        links.append({
            "src": a,
            "dst": b,
            "wavelengthCapacity": wavelength_capacity,
            "lengthKm": 0.0,  # not specified in original topologies
        })
    return links


def _build_candidate_ip_links(N_ip, fibers, k_paths):
    """Build candidateIpLinks with optical paths for all N*(N-1)/2 pairs."""
    opt_adj = _adjacency(list(fibers))
    links = []
    for i in range(N_ip):
        for j in range(i + 1, N_ip):
            # Compute k-shortest optical paths between i and j
            cpy = {k: set(v) for k, v in opt_adj.items()}
            paths = k_shortest_paths(cpy, i, j, k_paths)
            if not paths:
                paths = [[i, j]]

            # Convert each optical path to hop format
            optical_paths = []
            for path in paths:
                hops = []
                for k in range(len(path) - 1):
                    hops.append({"src": path[k], "dst": path[k + 1]})
                optical_paths.append(hops)

            links.append({
                "src": i,
                "dst": j,
                "opticalPaths": optical_paths,
            })
    return links


def _build_demands(demand_tuples):
    """Build demands list from (source, destination, volume) tuples."""
    return [
        {"source": s, "destination": d, "volume": v}
        for s, d, v in demand_tuples
    ]


def generate_json(name, cfg):
    """Generate a complete JSON dict for a topology."""
    N = cfg['ip_nodes']
    n_transit = cfg['transit_optical']
    fibers = cfg['fibers']
    demands = cfg['demands']
    tx = cfg['tx']
    k = 3  # k_paths

    data = {
        "parameters": {
            "lightpathCapacityTbps": 0.1,
            "lightpathCapacityGbps": 100.0,
            "maxUtilization": 0.5,
            "kPaths": k,
        },
        "opticalNodes": _build_optical_node_list(N, n_transit, k),
        "ipNodes": _build_ip_node_list(N, tx),
        "opticalLinks": _build_optical_links(fibers, 20),
        "candidateIpLinks": _build_candidate_ip_links(N, fibers, k),
        "demands": _build_demands(demands),
    }
    return data


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'sample_networks')
    os.makedirs(out_dir, exist_ok=True)

    for name in ['small', 'medium', 'large']:
        cfg = _TOPOLOGIES[name]
        data = generate_json(name, cfg)
        filepath = os.path.join(out_dir, f'{name}.json')
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        n_cand = len(data['candidateIpLinks'])
        print(f"  Created {filepath} ({len(data['opticalNodes'])} optical nodes, "
              f"{len(data['ipNodes'])} IP nodes, "
              f"{len(data['opticalLinks'])} fibers, "
              f"{n_cand} candidate IP links, "
              f"{len(data['demands'])} demands)")

    print("Done.")


if __name__ == '__main__':
    main()
