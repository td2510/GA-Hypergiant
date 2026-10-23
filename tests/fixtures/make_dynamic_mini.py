"""Build the miniature dynamic dataset used by the rolling tests.

Run manually; the generated CSVs are committed:

    python tests/fixtures/make_dynamic_mini.py --write

The tree mirrors the real generator's ``Output/`` exactly -- same directories,
same headers, same string-id conventions -- so nothing in ``dynamic/`` needs a
special case for it.  It is deliberately under-provisioned (y0 = 9 lightpaths)
so that blocking actually occurs, and ip_4/ip_5 share a PoP so the
``local_collocation`` path is exercised.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import random
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

OUT = Path(__file__).resolve().parent / "dynamic_mini"

SEED = 20241023
LIGHTPATH_CAPACITY = 100
MAX_UTILIZATION = 0.5
USABLE = LIGHTPATH_CAPACITY * MAX_UTILIZATION  # 50 Gbps
TRANSCEIVERS = 10
FIBER_SLOTS = 10
K_PATHS = 3

WARMUP, HORIZON, WINDOW = 10.0, 26.0, 4.0

# optical id -> (x, y)
OPTICAL = {f"opt_{i}": (100.0 * i, 50.0 * (i % 3)) for i in range(5)}
FIBERS: List[Tuple[str, str]] = [
    ("opt_0", "opt_1"),
    ("opt_1", "opt_2"),
    ("opt_2", "opt_3"),
    ("opt_3", "opt_4"),
    ("opt_0", "opt_2"),
    ("opt_1", "opt_3"),
]

# ip id -> optical id.  ip_4 and ip_5 share opt_4 -> intra-PoP IP link.
IP_TO_OPT = {
    "ip_0": "opt_0",
    "ip_1": "opt_1",
    "ip_2": "opt_2",
    "ip_3": "opt_3",
    "ip_4": "opt_4",
    "ip_5": "opt_4",
}
# Generator rule: index divisible by 3 is a peering router.
ROLE = {
    "ip_0": "cdn_peering",
    "ip_1": "core",
    "ip_2": "user_access",
    "ip_3": "cdn_peering",
    "ip_4": "user_access",
    "ip_5": "core",
}
PEERING_ROUTERS = [name for name, role in ROLE.items() if role == "cdn_peering"]

IP_LINKS: List[Tuple[str, str]] = [
    ("ip_0", "ip_1"),
    ("ip_1", "ip_2"),
    ("ip_2", "ip_3"),
    ("ip_3", "ip_4"),
    ("ip_0", "ip_2"),
    ("ip_1", "ip_5"),
    ("ip_4", "ip_5"),  # local collocation
]

HYPERGIANTS = ["hg_0", "hg_1"]
# cdn id -> (hypergiant, peering router, capacity Gbps)
CDNS = {
    "cdn_0": ("hg_0", "ip_0", 150.0),
    "cdn_1": ("hg_0", "ip_3", 100.0),
    "cdn_2": ("hg_1", "ip_0", 100.0),
    "cdn_3": ("hg_1", "ip_3", 150.0),
}
USERS = {
    "user_0": ("ip_2", 400_000, 120),
    "user_1": ("ip_4", 250_000, 80),
    "user_2": ("ip_5", 600_000, 160),
}

# arc index -> lightpaths, summing to 9.
Y0 = {
    ("ip_0", "ip_1"): 2,
    ("ip_1", "ip_2"): 2,
    ("ip_2", "ip_3"): 1,
    ("ip_3", "ip_4"): 1,
    ("ip_0", "ip_2"): 1,
    ("ip_1", "ip_5"): 1,
    ("ip_4", "ip_5"): 1,
}

NUM_REQUESTS = 40
MEAN_BANDWIDTH = 12.0
MEAN_DURATION = 7.0


def _fmt(value: float) -> str:
    return f"{value:.3f}"


def _euclid(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _write(relative: str, rows: Sequence[dict], fields: Sequence[str]) -> None:
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _link_id(a: str, b: str) -> str:
    for index, (u, v) in enumerate(IP_LINKS):
        if {u, v} == {a, b}:
            return f"ip_link_{index}"
    raise KeyError(f"No IP link between {a} and {b}")


def _fiber_id(a: str, b: str) -> str:
    for index, (u, v) in enumerate(FIBERS):
        if {u, v} == {a, b}:
            return f"of_{index}"
    raise KeyError(f"No fibre between {a} and {b}")


def _fiber_length(a: str, b: str) -> float:
    return _euclid(OPTICAL[a], OPTICAL[b])


def _optical_paths(source: str, target: str) -> List[List[str]]:
    if source == target:
        return [[source]]
    adjacency: Dict[str, List[str]] = {name: [] for name in OPTICAL}
    for u, v in FIBERS:
        adjacency[u].append(v)
        adjacency[v].append(u)
    found: List[Tuple[float, List[str]]] = []

    def walk(path: List[str]) -> None:
        if path[-1] == target:
            length = sum(_fiber_length(a, b) for a, b in zip(path, path[1:]))
            found.append((length, list(path)))
            return
        if len(path) > len(OPTICAL):
            return
        for nxt in sorted(adjacency[path[-1]]):
            if nxt not in path:
                walk(path + [nxt])

    walk([source])
    found.sort(key=lambda item: (item[0], item[1]))
    return [path for _, path in found]


def _ip_adjacency() -> Dict[str, List[str]]:
    adjacency: Dict[str, List[str]] = {name: [] for name in IP_TO_OPT}
    for u, v in IP_LINKS:
        adjacency[u].append(v)
        adjacency[v].append(u)
    return adjacency


def _ip_paths(source: str, target: str, forbidden_transit: Sequence[str]) -> List[List[str]]:
    """Simple paths honouring the generator's transit rules (README 2.4)."""
    adjacency = _ip_adjacency()
    blocked = set(forbidden_transit) - {source, target}
    found: List[Tuple[int, float, List[str]]] = []

    def walk(path: List[str]) -> None:
        if path[-1] == target:
            optical_hops = sum(
                max(0, len(_optical_paths(IP_TO_OPT[a], IP_TO_OPT[b])[0]) - 1)
                for a, b in zip(path, path[1:])
            )
            km = sum(
                sum(
                    _fiber_length(x, y)
                    for x, y in zip(
                        _optical_paths(IP_TO_OPT[a], IP_TO_OPT[b])[0],
                        _optical_paths(IP_TO_OPT[a], IP_TO_OPT[b])[0][1:],
                    )
                )
                for a, b in zip(path, path[1:])
            )
            found.append((optical_hops, km, list(path)))
            return
        if len(path) > len(IP_TO_OPT):
            return
        for nxt in sorted(adjacency[path[-1]]):
            if nxt in path or nxt in blocked:
                continue
            walk(path + [nxt])

    walk([source])
    found.sort(key=lambda item: (item[0], len(item[2]), item[1], item[2]))
    return [path for _, _, path in found][:K_PATHS]


def _candidate_scopes() -> Dict[Tuple[str, str, str], List[List[str]]]:
    """(scope, src, dst) -> ranked IP paths."""
    result: Dict[Tuple[str, str, str], List[List[str]]] = {}
    routers = sorted(IP_TO_OPT)
    for src, dst in itertools.permutations(routers, 2):
        paths = _ip_paths(src, dst, PEERING_ROUTERS)
        if paths:
            result[("BG", src, dst)] = paths
    user_routers = sorted({router for router, _, _ in USERS.values()})
    for hg in HYPERGIANTS:
        own = [router for _, (owner, router, _) in CDNS.items() if owner == hg]
        for peering in sorted(set(own)):
            for dst in user_routers:
                if peering == dst:
                    continue
                paths = _ip_paths(peering, dst, own)
                if paths:
                    result[(hg, peering, dst)] = paths
    return result


def build() -> None:
    rng = random.Random(SEED)

    _write(
        "Topology/Nodes/optical_nodes.csv",
        [
            {
                "optical_node_id": name,
                "pop_id": f"pop_{index}",
                "x": _fmt(xy[0]),
                "y": _fmt(xy[1]),
                "node_type": "roadm",
            }
            for index, (name, xy) in enumerate(sorted(OPTICAL.items()))
        ],
        ["optical_node_id", "pop_id", "x", "y", "node_type"],
    )

    pop_of = {name: f"pop_{int(name.split('_')[1])}" for name in OPTICAL}
    _write(
        "Topology/Nodes/ip_nodes.csv",
        [
            {
                "ip_node_id": name,
                "pop_id": pop_of[IP_TO_OPT[name]],
                "optical_node_id": IP_TO_OPT[name],
                "role": ROLE[name],
                "x": _fmt(OPTICAL[IP_TO_OPT[name]][0] + 2.0),
                "y": _fmt(OPTICAL[IP_TO_OPT[name]][1] + 2.0),
                "transceivers": TRANSCEIVERS,
            }
            for name in sorted(IP_TO_OPT)
        ],
        ["ip_node_id", "pop_id", "optical_node_id", "role", "x", "y", "transceivers"],
    )

    _write(
        "Topology/Mapping/ip_optical_collocation.csv",
        [
            {
                "ip_node_id": name,
                "pop_id": pop_of[IP_TO_OPT[name]],
                "optical_node_id": IP_TO_OPT[name],
                "collocation_type": "same_pop",
                "distance_to_optical": _fmt(2.83),
            }
            for name in sorted(IP_TO_OPT)
        ],
        ["ip_node_id", "pop_id", "optical_node_id", "collocation_type", "distance_to_optical"],
    )

    _write(
        "Topology/Links/optical_physical_links.csv",
        [
            {
                "optical_link_id": f"of_{index}",
                "src_optical_node_id": u,
                "dst_optical_node_id": v,
                "length_km": _fmt(_fiber_length(u, v)),
                "fiber_capacity_lightpaths": FIBER_SLOTS,
            }
            for index, (u, v) in enumerate(FIBERS)
        ],
        [
            "optical_link_id",
            "src_optical_node_id",
            "dst_optical_node_id",
            "length_km",
            "fiber_capacity_lightpaths",
        ],
    )

    _write(
        "Topology/Links/initial_ip_links.csv",
        [
            {
                "ip_link_id": f"ip_link_{index}",
                "src_ip_node_id": u,
                "dst_ip_node_id": v,
                "length_geo": _fmt(_euclid(OPTICAL[IP_TO_OPT[u]], OPTICAL[IP_TO_OPT[v]])),
                "link_role": "initial_topology",
            }
            for index, (u, v) in enumerate(IP_LINKS)
        ],
        ["ip_link_id", "src_ip_node_id", "dst_ip_node_id", "length_geo", "link_role"],
    )

    _write(
        "Topology/Mapping/cdn_ip_peering.csv",
        [
            {
                "cdn_node_id": cdn,
                "hypergiant_id": hg,
                "peering_ip_node_id": router,
                "peering_pop_id": pop_of[IP_TO_OPT[router]],
                "peering_capacity_gbps": int(capacity),
                "distance_to_ip": _fmt(10.0),
            }
            for cdn, (hg, router, capacity) in sorted(CDNS.items())
        ],
        [
            "cdn_node_id",
            "hypergiant_id",
            "peering_ip_node_id",
            "peering_pop_id",
            "peering_capacity_gbps",
            "distance_to_ip",
        ],
    )

    _write(
        "Topology/Mapping/end_user_ip_mapping.csv",
        [
            {
                "end_user_node_id": user,
                "ip_node_id": router,
                "pop_id": pop_of[IP_TO_OPT[router]],
                "user_group_size": size,
                "demand_scale_gbps": scale,
                "distance_to_ip": _fmt(15.0),
            }
            for user, (router, size, scale) in sorted(USERS.items())
        ],
        [
            "end_user_node_id",
            "ip_node_id",
            "pop_id",
            "user_group_size",
            "demand_scale_gbps",
            "distance_to_ip",
        ],
    )

    optical_rows = []
    for src, dst in itertools.permutations(sorted(IP_TO_OPT), 2):
        a, b = IP_TO_OPT[src], IP_TO_OPT[dst]
        path = _optical_paths(a, b)[0]
        km = sum(_fiber_length(x, y) for x, y in zip(path, path[1:]))
        optical_rows.append(
            {
                "ip_src": src,
                "ip_dst": dst,
                "path_id": f"{src}_{dst}_p0",
                "path_rank": 0,
                "src_optical_node_id": a,
                "dst_optical_node_id": b,
                "optical_path": "-".join(path),
                "optical_hops": len(path) - 1,
                "total_length_km": _fmt(km),
            }
        )
    _write(
        "Topology/Candidate_Paths/candidate_optical_paths.csv",
        optical_rows,
        [
            "ip_src",
            "ip_dst",
            "path_id",
            "path_rank",
            "src_optical_node_id",
            "dst_optical_node_id",
            "optical_path",
            "optical_hops",
            "total_length_km",
        ],
    )

    candidates = _candidate_scopes()
    ip_path_rows = []
    for (scope, src, dst), paths in sorted(candidates.items()):
        for rank, path in enumerate(paths):
            links = [_link_id(a, b) for a, b in zip(path, path[1:])]
            optical_hops = 0
            km = 0.0
            for a, b in zip(path, path[1:]):
                segment = _optical_paths(IP_TO_OPT[a], IP_TO_OPT[b])[0]
                optical_hops += len(segment) - 1
                km += sum(_fiber_length(x, y) for x, y in zip(segment, segment[1:]))
            ip_path_rows.append(
                {
                    "scope": scope,
                    "src_ip_node_id": src,
                    "dst_ip_node_id": dst,
                    "ip_path_id": f"{scope}_{src}_{dst}_ip{rank}",
                    "path_rank": rank,
                    "ip_path": "-".join(path),
                    "ip_link_path": "-".join(links),
                    "ip_hops": len(path) - 1,
                    "optical_weight_hops": optical_hops,
                    "optical_length_km": _fmt(km),
                }
            )
    _write(
        "Topology/Candidate_Paths/candidate_ip_paths.csv",
        ip_path_rows,
        [
            "scope",
            "src_ip_node_id",
            "dst_ip_node_id",
            "ip_path_id",
            "path_rank",
            "ip_path",
            "ip_link_path",
            "ip_hops",
            "optical_weight_hops",
            "optical_length_km",
        ],
    )

    baseline_rows = []
    load_rows = []
    lightpath_counter = 0
    for index, (u, v) in enumerate(IP_LINKS):
        count = Y0[(u, v)]
        link_id = f"ip_link_{index}"
        load_rows.append(
            {
                "ip_link_id": link_id,
                "src_ip_node_id": u,
                "dst_ip_node_id": v,
                "selected_path_id": f"{u}_{v}_p0",
                "initial_lightpaths": 1,
                "num_lightpaths": count,
                "added_lightpaths": count - 1,
                "capacity_gbps": LIGHTPATH_CAPACITY,
                "usable_capacity_gbps": _fmt(USABLE),
                "load_gbps": _fmt(0.0),
                "utilization_of_allowed_capacity": _fmt(0.0),
            }
        )
        a, b = IP_TO_OPT[u], IP_TO_OPT[v]
        segment = _optical_paths(a, b)[0]
        for _ in range(count):
            name = f"lp_{lightpath_counter}"
            lightpath_counter += 1
            if a == b:
                baseline_rows.append(
                    {
                        "lightpath_id": name,
                        "ip_link_id": link_id,
                        "segment_order": 0,
                        "optical_link_id": "local_collocation",
                        "src_optical_node_id": a,
                        "dst_optical_node_id": a,
                        "slot_index": "",
                        "status": "local",
                    }
                )
                continue
            for order, (x, y) in enumerate(zip(segment, segment[1:])):
                baseline_rows.append(
                    {
                        "lightpath_id": name,
                        "ip_link_id": link_id,
                        "segment_order": order,
                        "optical_link_id": _fiber_id(x, y),
                        "src_optical_node_id": x,
                        "dst_optical_node_id": y,
                        "slot_index": "",
                        "status": "planned",
                    }
                )
    _write(
        "Topology/Lightpaths/baseline_optical_lightpaths.csv",
        baseline_rows,
        [
            "lightpath_id",
            "ip_link_id",
            "segment_order",
            "optical_link_id",
            "src_optical_node_id",
            "dst_optical_node_id",
            "slot_index",
            "status",
        ],
    )
    _write(
        "Traffict/Initial_All_Traffict/all_initial_ip_lightpath_loads.csv",
        load_rows,
        [
            "ip_link_id",
            "src_ip_node_id",
            "dst_ip_node_id",
            "selected_path_id",
            "initial_lightpaths",
            "num_lightpaths",
            "added_lightpaths",
            "capacity_gbps",
            "usable_capacity_gbps",
            "load_gbps",
            "utilization_of_allowed_capacity",
        ],
    )

    bg_pairs = sorted(
        {(src, dst) for scope, src, dst in candidates if scope == "BG"}
    )
    h_targets = sorted({router for router, _, _ in USERS.values()})
    user_of = {router: user for user, (router, _, _) in USERS.items()}
    requests = []
    for index in range(NUM_REQUESTS):
        is_h = index % 10 < 7  # ~70% hypergiant traffic, like the real generator
        arrival = round(rng.uniform(0.0, HORIZON - 1.0), 3)
        duration = round(rng.expovariate(1.0 / MEAN_DURATION) + 0.5, 3)
        end = round(min(arrival + duration, HORIZON + 6.0), 3)
        bandwidth = round(max(2.0, rng.gauss(MEAN_BANDWIDTH, 3.0)), 3)
        if is_h:
            hg = rng.choice(HYPERGIANTS)
            cdn = rng.choice([c for c, (owner, _, _) in CDNS.items() if owner == hg])
            src = CDNS[cdn][1]
            dst = rng.choice([router for router in h_targets if router != src])
            requests.append(
                {
                    "request_id": f"h_dyn_{index}",
                    "traffic_type": "H",
                    "arrival_time": _fmt(arrival),
                    "duration": _fmt(end - arrival),
                    "end_time": _fmt(end),
                    "bandwidth_gbps": _fmt(bandwidth),
                    "hypergiant_id": hg,
                    "cdn_node_id": cdn,
                    "end_user_node_id": user_of[dst],
                    "src_ip_node_id": src,
                    "dst_ip_node_id": dst,
                    "src_optical_node_id": IP_TO_OPT[src],
                    "dst_optical_node_id": IP_TO_OPT[dst],
                    "shortest_hops": 1,
                }
            )
        else:
            src, dst = rng.choice(bg_pairs)
            requests.append(
                {
                    "request_id": f"bg_dyn_{index}",
                    "traffic_type": "BG",
                    "arrival_time": _fmt(arrival),
                    "duration": _fmt(end - arrival),
                    "end_time": _fmt(end),
                    "bandwidth_gbps": _fmt(bandwidth),
                    "hypergiant_id": "",
                    "cdn_node_id": "",
                    "end_user_node_id": "",
                    "src_ip_node_id": src,
                    "dst_ip_node_id": dst,
                    "src_optical_node_id": IP_TO_OPT[src],
                    "dst_optical_node_id": IP_TO_OPT[dst],
                    "shortest_hops": 1,
                }
            )
    requests.sort(key=lambda row: (float(row["arrival_time"]), row["request_id"]))
    _write(
        "Traffict/all_dynamic_requests.csv",
        requests,
        [
            "request_id",
            "traffic_type",
            "arrival_time",
            "duration",
            "end_time",
            "bandwidth_gbps",
            "hypergiant_id",
            "cdn_node_id",
            "end_user_node_id",
            "src_ip_node_id",
            "dst_ip_node_id",
            "src_optical_node_id",
            "dst_optical_node_id",
            "shortest_hops",
        ],
    )

    (OUT / "timeline.json").write_text(
        '{\n  "warmup": %s,\n  "horizon": %s,\n  "window": %s,\n'
        '  "minutes_per_unit": 15.0\n}\n' % (WARMUP, HORIZON, WINDOW),
        encoding="utf-8",
    )

    print(f"Wrote miniature dataset to {OUT}")
    print(f"  optical nodes {len(OPTICAL)}, fibres {len(FIBERS)}")
    print(f"  IP nodes {len(IP_TO_OPT)}, IP links {len(IP_LINKS)}")
    print(f"  candidate path keys {len(candidates)}")
    print(f"  y0 lightpaths {sum(Y0.values())}")
    print(f"  requests {len(requests)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.write:
        parser.error("Pass --write to regenerate the miniature dataset")
    build()


if __name__ == "__main__":
    main()
