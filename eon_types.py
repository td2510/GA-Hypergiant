"""
DATA STRUCTURE
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any


@dataclass
class OpticalNode:
    id: int
    name: str


@dataclass
class IPNode:
    id: int
    name: str
    transceivers: int
    optical_node_id: int = 0


@dataclass
class FiberLink:
    from_node: int
    to_node: int
    wavelength_capacity: int  # w_mn — max lightpaths on this fiber
    spectrum_slots: int  # W_e
    length_km: float = 0.0


@dataclass
class IPLink:
    from_node: int
    to_node: int
    optical_paths: List[List[int]]


@dataclass
class Demand:
    id: int
    source: int
    destination: int
    volume: float  # Gbps


@dataclass
class GAParams:
    lightpath_capacity: float = 100.0  # C (Gbps)
    max_utilization: float = 0.5  # u_max
    reconfig_fraction: float = 0.5  # ρ
    transceivers_per_node: int = 20  # t_e
    wavelength_capacity: int = 20  # w_mn
    guardband: int = 1  # G_min
    spectrum_slots: int = 12  # W_e
    roadm_capacity: int = 20  # C_m
    k_paths: int = 3  # k


@dataclass
class NetworkData:
    ip_nodes: List[IPNode]
    fiber_links: List[FiberLink]
    ip_links: List[IPLink]
    demands: List[Demand]
    demand_paths: List[List[List[int]]]  # demand_paths[d][p] = list of IP node ids
    params: GAParams = field(default_factory=GAParams)
    optical_nodes: List[OpticalNode] = field(default_factory=list)


@dataclass
class Chromosome:
    routing_genes: List[int]  # path index per demand (0..k-1)
    lightpath_genes: List[int]  # lightpath count per IP link


@dataclass
class EvaluationResult:
    fitness: float = 0.0
    total_lightpaths: int = 0
    latency_cost: float = 0.0
    transceiver_penalty: float = 0.0
    capacity_penalty: float = 0.0
    spectrum_penalty: float = 0.0
    mbb_penalty: float = 0.0
    transceiver_usage: Dict[int, int] = field(default_factory=dict)
    transceiver_overflow: Dict[int, int] = field(default_factory=dict)
    mbb_overflow: Dict[int, int] = field(default_factory=dict)
    mbb_peak_usage: Dict[int, int] = field(default_factory=dict)
    link_loads: Dict[str, Dict[str, float]] = field(default_factory=dict)
    feasible: bool = False
    capacity_violations: int = 0
    transceiver_violations: int = 0
    mbb_violations: int = 0


@dataclass
class GAConfig:
    population_size: int = 100
    max_generations: int = 200
    mutation_rate: float = 0.3
    crossover_rate: float = 0.8
    elite_ratio: float = 0.1
    tournament_size: int = 3
    penalty_weight_tx: float = 10.0
    penalty_weight_cap: float = 10.0
    penalty_weight_spec: float = 5.0
    penalty_weight_mbb: float = 20.0
    alpha: float = 1.0  # weight for lightpath cost
    beta: float = 0.1  # weight for latency cost
    convergence_window: int = 30
    convergence_threshold: float = 0.001


@dataclass
class GenerationRecord:
    generation: int
    best_fitness: float
    avg_fitness: float
    feasibility_rate: float
    total_lightpaths: int
    tx_overflow: float = 0.0
    cap_violations: int = 0
    mbb_violations: int = 0


@dataclass
class GAResult:
    best_fitness: float
    best_chromosome: Optional[Chromosome]
    best_evaluation: Optional[EvaluationResult]
    history: List[GenerationRecord]
    generation: int
    converged: bool
    stopped_reason: str


# ── Temporal ─────────────────────────────────────────────────────────────────


@dataclass
class TimestepResult:
    """Result for one timestep of a temporal run."""

    timestep: int
    fitness: float
    lightpaths: int
    feasible: bool
    mbb_feasible: bool = True
    mbb_peak_usage: Dict[int, int] = field(default_factory=dict)
    reconfig_count: int = 0
    reconfig_penalty: float = 0.0
    chromosome: Optional[Chromosome] = None
    evaluation: Optional[EvaluationResult] = None
