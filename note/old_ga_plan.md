# Implementation Plan: Nâng cấp GA-EON theo ATC 2026 Paper + GA_PLAN

## Mục tiêu

Sửa project [ga-eon-optimization](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization) để:
1. Triển khai đúng mô hình bài toán ATC 2026 (Eq.3-16) theo thiết kế trong [GA_PLAN.txt](file:///d:/workspace/Hypergiant-isp/GA_PLAN.txt)
2. Khắc phục 5 vấn đề đã phát hiện (mục 2.1-2.5 trong [ga_results_analysis.md](file:///c:/Users/dinht/.gemini/antigravity-ide/brain/2901d84d-29e8-4dba-b70d-ef2d657ab47c/ga_results_analysis.md))
3. Dùng cùng bộ data đầu vào với SA (qua converter)
4. Chạy so sánh GA vs SA và output kết quả

## Tóm tắt vấn đề cần khắc phục

| # | Vấn đề | Giải pháp |
|---|---|---|
| 2.1 | Fitness không thuần minimize LP | Objective = `E_cost = p_trans * sum(LP)`, latency/penalties riêng |
| 2.2 | IP links full-mesh | Converter chỉ export sparse links (đã fix) |
| 2.3 | Spectrum check aggregate | Per-slot first-fit + conflict detection |
| 2.4 | Capacity check undirected | Directed capacity check per (u,v) |
| 2.5 | Hội tụ sớm | Adaptive mutation + random immigrants |

---

## Proposed Changes

### Phase 1: Data Structures ([eon_types.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/eon_types.py))

#### [MODIFY] [eon_types.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/eon_types.py)

**Thêm Optical Spectrum Gene vào Chromosome** (theo GA_PLAN Section 1):

Hiện tại Chromosome chỉ lưu `lightpath_genes[l] = count` (số LP per link). Cần mở rộng:

```python
@dataclass
class LightpathAlloc:
    """Một lightpath cụ thể trên IP link."""
    ip_link_idx: int        # index IP link
    opt_path_idx: int       # index optical candidate path (0..K-1)
    start_slot: int         # starting frequency slot (-1 = unassigned)

@dataclass 
class Chromosome:
    routing_genes: List[int]            # path index per demand (0..k-1)
    lightpath_genes: List[int]          # lightpath count per IP link (giữ lại cho compatibility)
    spectrum_genes: List[LightpathAlloc] # per-lightpath optical assignment (NEW)
```

**Thêm thống nhất config theo paper ATC 2026**:

```python
@dataclass
class GAParams:
    lightpath_capacity: float = 80.0    # C = 80 (match paper Table III)
    max_utilization: float = 1.0        # no utilization factor (match SA)
    spectrum_slots: int = 100           # W = 100 (match paper Table III)
    guardband: int = 0                  # guardband = 0 (paper: 1 slot per LP)
    k_paths: int = 10                   # k_shortest = 10 (match SA init)
    p_transponder: float = 1.0          # p_trans for energy cost
    rho_limit: int = 35                 # reconfiguration budget (Eq.16)
    # remove transceivers_per_node, wavelength_capacity, roadm_capacity 
    # (SA doesn't have these)
```

**Thêm `spectrum_violations` và `reconfig_violations` vào EvaluationResult**:

```python
@dataclass
class EvaluationResult:
    # ... existing fields ...
    spectrum_violations: int = 0        # NEW: per-slot conflicts
    reconfig_distance: int = 0          # NEW: total LP changes vs z0
    reconfig_violations: int = 0        # NEW: reconfig_distance > rho
```

---

### Phase 2: Evaluator ([evaluator.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/evaluator.py))

#### [MODIFY] [evaluator.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/evaluator.py)

**Thay đổi lớn nhất.** Viết lại `evaluate()` để:

**a) Objective = pure LP count (fix 2.1)**

```python
# Eq.5 from paper: E_cost = p_trans * sum(y_{uv,p})
total_lp = sum(chrom.lightpath_genes)
e_cost = self.p_transponder * total_lp
```

**b) Per-slot spectrum check (fix 2.3)**

Thêm method `_check_spectrum()`:
- Duyệt qua `chrom.spectrum_genes` (mỗi LightpathAlloc)
- Cho mỗi lightpath: lấy optical path -> danh sách fiber edges
- Track `occupied[fiber_edge] = set(slots)` 
- Kiểm tra overlap (Eq.8 paper: non-overlapping trên final state)
- Return `(spectrum_violations, penalty)`

```python
def _check_spectrum(self, spectrum_genes):
    """Per-slot spectrum conflict detection (paper Eq.8)."""
    occupied = defaultdict(set)  # (u,v) -> set of occupied slots
    violations = 0
    for lp_alloc in spectrum_genes:
        if lp_alloc.start_slot < 0:
            violations += 1  # unassigned LP
            continue
        opath = self.net.ip_links[lp_alloc.ip_link_idx].optical_paths[lp_alloc.opt_path_idx]
        slot_set = {lp_alloc.start_slot}  # 1 slot per LP (paper assumption)
        for j in range(len(opath) - 1):
            fiber_key = (opath[j], opath[j+1])
            if occupied[fiber_key] & slot_set:
                violations += 1
                break
            occupied[fiber_key] |= slot_set
    return violations
```

**c) Directed capacity check (fix 2.4)**

```python
# Thay max_loads = max(fwd, bwd) bằng check cả 2 chiều riêng
deficits_fwd = np.maximum(0.0, fwd_loads - capacities)
deficits_bwd = np.maximum(0.0, bwd_loads - capacities)
cap_violations = int(np.sum((deficits_fwd > 0) | (deficits_bwd > 0)))
p_cap = float(np.sum(deficits_fwd**1.5) + np.sum(deficits_bwd**1.5))
```

**d) MBB feasibility check (Eq.14 from paper)**

```python
def _check_mbb_spectrum(self, spectrum_genes, prev_spectrum_genes):
    """Check transient state z_bar = z0 + q+ (Eq.14).
    
    During MBB: new LPs are added BEFORE old LPs are removed.
    The transient state = all old LPs + all new LPs that weren't in z0.
    Must have no spectrum conflict in this transient state.
    """
    # z0 slots (from prev)
    occupied = self._build_slot_map(prev_spectrum_genes)
    # Add q+ (new LPs not in z0)
    new_lps = [lp for lp in spectrum_genes if lp not in prev_spectrum_genes]
    violations = 0
    for lp_alloc in new_lps:
        # ... check if lp_alloc.start_slot conflicts with occupied
    return violations
```

**e) Reconfiguration distance (Eq.16)**

```python
def _reconfig_distance(self, spectrum_genes, prev_spectrum_genes):
    """Count total LP changes: added + removed (Eq.16)."""
    old_set = set((lp.ip_link_idx, lp.opt_path_idx, lp.start_slot) for lp in prev_spectrum_genes)
    new_set = set((lp.ip_link_idx, lp.opt_path_idx, lp.start_slot) for lp in spectrum_genes)
    added = len(new_set - old_set)
    removed = len(old_set - new_set)
    return added + removed  # must be <= rho
```

**f) Fitness function mới (GA_PLAN Section 2)**

```python
fitness = e_cost + w_cap * p_cap + w_spec * p_spec + w_mbb * p_mbb + w_reconfig * p_reconfig
```

> [!IMPORTANT]
> `e_cost = p_trans * total_lp` là chi phí chính. Các penalty chỉ đẩy GA ra khỏi infeasible region. Feasible solution có fitness = `e_cost` thuần.

---

### Phase 3: GA Operators

#### [MODIFY] [ga_operators.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/ga_operators.py)

**a) Multi-zone Crossover (GA_PLAN Section 3.3)**

```python
def multi_zone_crossover(p1, p2):
    """IP zone: 2-point crossover. Optical zone: link-level crossover."""
    c1, c2 = copy(p1), copy(p2)
    
    # IP routing: 2-point crossover (existing)
    a, b = sorted(random.sample(range(D), 2))
    for i in range(a, b+1):
        c1.routing_genes[i], c2.routing_genes[i] = c2.routing_genes[i], c1.routing_genes[i]
    
    # Optical: link-level crossover
    # Choose random subset of IP links, swap entire LP config
    for link_idx in random.sample(range(L), L // 2):
        # Swap lightpath_genes[link_idx]
        c1.lightpath_genes[link_idx], c2.lightpath_genes[link_idx] = \
            c2.lightpath_genes[link_idx], c1.lightpath_genes[link_idx]
        # Swap corresponding spectrum_genes
        # ...swap all LightpathAlloc entries for this link...
    
    return c1, c2
```

**b) Optical Mutation (GA_PLAN Section 3.4)**

```python
def mutate_optical(chrom):
    """Spectrum shift or path change for a random lightpath."""
    if not chrom.spectrum_genes:
        return chrom
    lp = random.choice(chrom.spectrum_genes)
    if random.random() < 0.5:
        # Spectrum shift: try different start_slot
        lp.start_slot = find_available_slot(...)
    else:
        # Path change: try different optical path
        lp.opt_path_idx = random.randint(0, K-1)
        lp.start_slot = find_available_slot(...)
    return chrom
```

**c) MBB Repair Heuristic (GA_PLAN Section 4)**

```python
def mbb_repair(chrom, z0_spectrum):
    """Repair MBB violations by relocating conflicting new LPs."""
    # 1. Identify q+ (new LPs not in z0)
    # 2. Build transient state z_bar = z0 + q+
    # 3. For each conflict in z_bar:
    #    a. Find the new LP causing conflict
    #    b. Try first-fit to find alternative slot
    #    c. If found, update chrom.spectrum_genes
    #    d. If not found, leave penalty (GA will select against it)
    return chrom
```

#### [MODIFY] [ga_engine.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/ga_engine.py)

**d) Adaptive mutation + Random immigrants (fix 2.5)**

```python
def _next_generation(self, scored):
    # Adaptive mutation rate based on diversity
    fitness_vals = [ev.fitness for _, ev in scored]
    diversity = np.std(fitness_vals) / (np.mean(fitness_vals) + 1e-9)
    if diversity < 0.01:
        effective_mutation = min(0.8, self.cfg.mutation_rate * 3)
    else:
        effective_mutation = self.cfg.mutation_rate
    
    # ... existing selection/crossover with effective_mutation ...
    
    # Random immigrants: replace 5% worst with random individuals
    n_immigrants = max(1, int(self.cfg.population_size * 0.05))
    for i in range(n_immigrants):
        next_population[-(i+1)] = self._random_chromosome()
```

**e) Khởi tạo population theo GA_PLAN Section 3.1**

```python
def _init_population(self):
    pop = []
    # Candidate 1: z0 (initial state / previous solution)
    if self.prev:
        pop.append(copy(self.prev))
    
    # Rest: random routing + first-fit spectrum assignment
    while len(pop) < self.cfg.population_size:
        routing = [random.randint(0, K-1) for _ in demands]
        lp_counts = self._compute_required_lps(routing)
        spectrum = self._first_fit_assign(lp_counts)  # NEW: assign slots
        pop.append(Chromosome(routing, lp_counts, spectrum))
    return pop
```

---

### Phase 4: Converter + Data

#### [MODIFY] [converter_sa_to_ga.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/converter_sa_to_ga.py)

Cập nhật để match paper ATC 2026 Table III:

```python
# Match paper parameters
cfg = {
    "network": {
        "opt_nodes": 10, "opt_links": 14,
        "ip_nodes": 6, "ip_links": 8,
        "num_slots": 100,           # paper: 100 slots
        "lightpath_capacity": 80    # paper: 80 Gbps
    },
    "demands": {
        "bw_min": 10, "bw_max": 100  # paper: 10-100 Gbps
    }
}

# Generate sweep scenarios matching SA's DEMAND_POINTS
DEMAND_SWEEP = [5, 10, 20, 30, 40, 50, 60, 70, 80, 90]
for n_demands in DEMAND_SWEEP:
    cfg["demands"]["num_demands"] = n_demands
    generate_ga_json(f"sample_networks/sweep_{n_demands}d.json", cfg)
```

---

### Phase 5: So sánh GA vs SA

#### [NEW] [compare_ga_sa.py](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/compare_ga_sa.py)

Script chạy cả GA và SA trên cùng data, output CSV + figures:

```python
"""
Compare GA and SA on the same datasets.
Outputs:
  - results/comparison_summary.csv
  - figures/comparison_lightpaths.png
  - figures/comparison_cost.png
  - figures/comparison_convergence.png
"""

DEMAND_SWEEP = [5, 10, 20, 30, 40, 50, 60, 70, 80, 90]

for n_demands in DEMAND_SWEEP:
    # 1. Generate shared data (same seed)
    # 2. Run GA on data -> ga_result
    # 3. Run SA on same data -> sa_result  
    # 4. Compare: lightpaths, cost, time, feasibility
    # 5. Append to CSV

# Output comparison plots
```

**Metrics so sánh trong CSV**:

| Column | Ý nghĩa |
|---|---|
| `num_demands` | Số demands |
| `ga_lightpaths` | Số LP tối ưu bởi GA |
| `sa_lightpaths` | Số LP tối ưu bởi SA |
| `ga_initial_lps` | Số LP ban đầu (GA) |
| `sa_initial_lps` | Số LP ban đầu (SA) |
| `ga_improvement_%` | % cải thiện GA |
| `sa_improvement_%` | % cải thiện SA |
| `ga_time_s` | Thời gian GA |
| `sa_time_s` | Thời gian SA |
| `ga_feasible` | GA feasible? |
| `sa_feasible` | SA feasible? |
| `ga_reconfig_distance` | Khoảng cách reconfiguration GA |
| `sa_reconfig_distance` | Khoảng cách reconfiguration SA |

**Figures output**:
- `figures/comparison_lightpaths.png`: Bar chart GA vs SA lightpaths per demand level
- `figures/comparison_improvement.png`: Line chart improvement % per demand level
- `figures/comparison_time.png`: Line chart execution time per demand level
- `figures/ga_convergence_sweep.png`: GA convergence cho mỗi demand level

---

## Verification Plan

### Automated Tests
```bash
# 1. Generate sweep data
python converter_sa_to_ga.py

# 2. Run GA on single scenario to verify
python main.py --input sample_networks/sweep_20d.json --no-plot

# 3. Run full comparison
python compare_ga_sa.py

# 4. Check outputs exist
ls results/comparison_summary.csv
ls figures/comparison_*.png
```

### Manual Verification
- Kiểm tra GA tìm được feasible solution cho tất cả demand levels
- Kiểm tra spectrum_violations = 0 trong best solution
- So sánh LP count GA vs SA: GA nên cho kết quả tương đương hoặc tốt hơn SA
- Kiểm tra reconfig_distance <= rho_limit

---

## Open Questions

> [!IMPORTANT]
> **Q1: Directed IP links trong GA?**
> Paper ATC 2026 dùng directed IP graph ($G^{IP} = (V^{IP}, E^{IP})$). GA hiện tại dùng undirected. 
> - **Option A**: Giữ undirected nhưng check capacity 2 chiều riêng (đơn giản hơn, ít thay đổi)
> - **Option B**: Chuyển sang directed (match paper chính xác, nhưng cần sửa nhiều code)
> Tôi sẽ triển khai **Option A** trước (ít risk hơn). Bạn muốn Option B không?

> [!IMPORTANT]
> **Q2: rho_limit cho GA?**
> SA dùng `rho_limit = 35` (default) hoặc sweep [5, 15, 25, 35]. GA_PLAN không chỉ rõ giá trị.
> Tôi sẽ dùng `rho_limit = 35` mặc định, và cũng chạy rho sweep cho GA. OK?

> [!IMPORTANT]
> **Q3: Spectrum model - 1 slot per LP?**
> Paper nói: "each lightpath occupies one spectrum slot" (Table II). Nếu vậy, mỗi LP chỉ cần 1 slot, không có guardband, spectrum check = kiểm tra slot $s$ trên mỗi fiber edge của optical path. Tôi sẽ triển khai theo đúng paper (1 slot/LP, no guardband). Đồng ý?
