# Phân tích so sánh: GA-EON vs SA Cross-Layer Optimization

## 1. Bài toán chung

Cả hai repo cùng giải quyết bài toán **Cross-Layer Optimization cho mạng quang đàn hồi (EON)**: tối ưu hóa đồng thời routing tầng IP và cấp phát tài nguyên quang (lightpath, spectrum) sao cho **minimize số lightpath** (tương đương minimize transponder/energy cost), đảm bảo mọi demand được phục vụ đủ bandwidth.

---

## 2. So sánh Mô hình (Model)

### 2.1. Kiến trúc mạng

| Khía cạnh | GA repo | SA repo |
|---|---|---|
| **Tầng quang** | `OpticalNode`, `FiberLink` - chứa `wavelength_capacity`, `spectrum_slots`, `length_km` | `PhysicalNetwork` dùng `nx.DiGraph` - edge có `weight` (length) và `capacity` |
| **Tầng IP** | `IPNode` (có `transceivers`), `IPLink` (có `optical_paths`) | `nx.DiGraph` riêng biệt, không có khái niệm transceiver rõ ràng |
| **Mapping IP->Quang** | IP node **đồng vị trí** (co-located) với Optical node thông qua `opticalNodeId`. Mỗi `IPLink` chứa sẵn danh sách `optical_paths` ứng viên | Dùng `ip_to_opt_map: dict[int, int]` mapping IP node -> Optical node. Optical path được tìm **động** qua `nx.shortest_simple_paths()` |
| **Cấu trúc dữ liệu** | Dataclass thuần (`eon_types.py`) - không dùng networkx | Dùng `networkx.DiGraph` cho cả quang lẫn IP |
| **Hướng link** | **Vô hướng** (link key = `min(a,b)-max(a,b)`) nhưng track tải **theo chiều** (fwd/bwd) | **Có hướng** (DiGraph) - mỗi undirected link tạo 2 directed edge |

### 2.2. Biến quyết định

| Biến | GA repo | SA repo |
|---|---|---|
| **Routing IP (x)** | `routing_genes[d]` = index đường đi (0..k-1) trong `demand_paths[d]`. Mỗi demand chọn **1 path index** | `state.x[(demand_id, u_ip, v_ip)] = 1` nếu demand đi qua IP link đó. Lưu **tập edge** |
| **Số lightpath (y)** | `lightpath_genes[l]` = số lightpath trên IP link `l`. **Chỉ là con số nguyên**, không track từng lightpath riêng | `state.y[(u_ip, v_ip, path_id)]` = số LP theo từng (IP link, optical path). Có `state.lightpath_info[k]` = `Lightpath` object đầy đủ |
| **Routing quang (z)** | Không mô hình hóa rõ ràng. Optical paths **đã cho trước** trong `IPLink.optical_paths`, chỉ dùng để tính spectrum | `state.z[(lightpath_id, edge)] = 1` nếu LP k đi qua fiber edge. Quản lý rõ ràng |
| **Spectrum (s)** | Chỉ kiểm tra tổng `slots_needed = lp * (1 + guardband)` vs `link_min_spectrum`. Không track slot cụ thể | `state.s[lightpath_id] = slot_start`. First-fit allocation, track conflict cụ thể từng slot trên từng fiber |

> [!IMPORTANT]
> **Khác biệt cốt lõi**: GA mã hóa nghiệm thành vector số nguyên (chromosome), trong khi SA dùng state object phức tạp quản lý từng lightpath, từng slot spectrum riêng biệt.

### 2.3. Mô hình Lightpath

| Khía cạnh | GA repo | SA repo |
|---|---|---|
| **Biểu diễn** | Chỉ lưu **số lượng** LP trên mỗi IP link (`lightpath_genes[l]`) | Mỗi LP là `Lightpath` object: `id`, `ip_link`, `opt_path`, `slot_start`, `slots`, `path_id` |
| **Capacity** | `C * u_max` (lightpath_capacity * max_utilization). Default: `100 * 0.5 = 50 Gbps` effective | `lightpath_capacity` trực tiếp. Default: `80 Gbps`, không có `max_utilization` |
| **Quản lý** | Toàn cục qua mảng genes | Thêm/xóa từng LP object |

---

## 3. So sánh Ràng buộc (Constraints)

### 3.1. GA repo - Penalty-based (soft constraints)

GA dùng hàm fitness với penalty nặng cho vi phạm:

```
fitness = alpha * totalLightpaths + beta * latencyCost
        + w_tx  * sum(overflow^1.5)    // Transceiver penalty
        + w_cap * sum(deficit^1.5)     // Capacity penalty  
        + w_spec * failures * 10       // Spectrum penalty
        + w_mbb * sum(mbb_overflow^1.5)// MBB penalty
```

| Ràng buộc | Cách xử lý | Chi tiết |
|---|---|---|
| **Capacity** | `deficit = max(0, max_load - lp * eff_cap)`, penalty = `sum(deficit^1.5)` | `max_load = max(fwd_load, bwd_load)` trên từng IP link |
| **Transceiver** | `usage = node_link_inc @ lp`, `overflow = max(0, usage - tx_limit)`, penalty = `sum(overflow^1.5)` | Mỗi LP trên link dùng 1 TX ở mỗi đầu node |
| **Spectrum** | `slots_needed = lp * (1 + guardband)` vs `link_min_spectrum`, penalty = `failures * 10` | Kiểm tra aggregated, không per-slot |
| **MBB** | `peak_per_link = max(prev_lp, new_lp)`, `peak_usage = inc @ peak`, penalty = `sum(mbb_overflow^1.5)` | Đảm bảo transition không vượt TX capacity |
| **Feasible** | Tất cả violations = 0 | Nhưng infeasible solution vẫn tồn tại trong population |

### 3.2. SA repo - Hard constraints (infeasible -> reject)

SA dùng **hard constraints**: nếu neighbor state infeasible (cost = `inf`), neighbor bị reject hoàn toàn.

| Ràng buộc | Cách xử lý | Chi tiết |
|---|---|---|
| **Flow conservation** | Kiểm tra single-path hợp lệ: từ source đến destination, mỗi node trung gian chỉ có 1 outgoing edge | Nếu vi phạm -> `flow_violations += 1` |
| **Capacity** | `load <= installed_capacity` trên từng IP link. `installed = count(LP) * lightpath_capacity` | Mỗi chiều kiểm tra riêng (directed) |
| **y consistency** | Kiểm tra `state.y` khớp với danh sách `lightpath_info` thật | Đảm bảo dữ liệu nhất quán |
| **Mapping/z** | LP optical path phải bắt đầu/kết thúc đúng optical node tương ứng, mọi fiber edge phải tồn tại | Vi phạm -> `mapping_violations` |
| **Spectrum** | Kiểm tra **per-slot conflict**: cùng slot trên cùng fiber edge không được dùng bởi 2 LP | Vi phạm -> `spectrum_violations` |
| **Reconfiguration (rho)** | `reconfiguration_distance = sum(|current_sig - baseline_sig|) <= rho_limit` | Tính bằng lightpath signature counter |

> [!WARNING]
> **Khác biệt lớn**: GA cho phép nghiệm infeasible tồn tại trong population (penalty-based), còn SA reject hoàn toàn nghiệm infeasible (hard constraints). Điều này ảnh hưởng đến khả năng khám phá không gian nghiệm.

---

## 4. So sánh Dữ liệu đầu vào

### 4.1. GA repo - Static/Pre-computed

```mermaid
flowchart LR
    A[Topology Definition] --> B[create_network / load_from_json]
    B --> C[NetworkData]
    C --> D[demand_paths: k-shortest IP paths]
    C --> E[ip_links: optical_paths đã tính sẵn]
    C --> F[fiber_links: spectrum_slots cố định]
```

- **Topology**: Có 3 built-in (`small`, `medium`, `large`) hoặc load từ JSON
- **Demands**: Cố định trong topology definition hoặc JSON. Volume tính bằng Gbps
- **Candidate IP links**: **Tất cả cặp node** (all-pairs mesh). Mỗi IP link chứa `optical_paths` tính sẵn bằng k-shortest paths trên optical topology
- **Demand paths**: K-shortest IP paths (k=3 default), tính sẵn bằng Yen's algorithm trên **IP full-mesh graph**
- **Tham số**: `lightpath_capacity=100 Gbps`, `max_utilization=0.5`, `transceivers_per_node=20-30`, `spectrum_slots=12`, `guardband=1`

### 4.2. SA repo - Dynamic/Random Generation

```mermaid
flowchart LR
    A[Random Seed] --> B[generate_multilayer_topology]
    B --> C[PhysicalNetwork - nx.DiGraph]
    B --> D[IP Graph - nx.DiGraph]
    B --> E[ip_to_opt_map]
    A --> F[generate_random_demands]
    F --> G[List of Demand]
```

- **Topology**: **Sinh ngẫu nhiên** từ tham số (`opt_nodes=10`, `opt_links=14`, `ip_nodes=6`, `ip_links=8`). Đảm bảo connected bằng spanning tree + random edges
- **Demands**: **Sinh ngẫu nhiên** (`num_demands`, `bw_min`, `bw_max`). Source/destination random
- **IP to Optical mapping**: IP nodes được **random sample** từ optical nodes. IP edge weight = shortest optical path length
- **Optical paths**: Tìm **động** mỗi khi cần (dùng `nx.shortest_simple_paths`)
- **Tham số**: `lightpath_capacity=80 Gbps`, `num_slots=100`, không có `max_utilization`

### 4.3. Bảng so sánh chi tiết

| Khía cạnh | GA repo | SA repo |
|---|---|---|
| **Topology source** | Hardcoded hoặc JSON file | Random generation |
| **Graph library** | Tự implement (BFS, Yen's) | NetworkX |
| **Candidate IP links** | All-pairs mesh, tính trước | IP graph topology riêng, subset of nodes |
| **Optical paths** | Pre-computed, stored in `IPLink.optical_paths` | Computed on-the-fly via `nx.shortest_simple_paths` |
| **Demand paths** | Pre-computed k-shortest (Yen's) | Computed on-the-fly: shortest, k-th shortest, hoặc random from k shortest |
| **Effective capacity** | `100 * 0.5 = 50 Gbps` per LP | `80 Gbps` per LP (no utilization factor) |
| **Spectrum model** | Aggregate check: `lp*(1+guardband) <= slots` | Per-slot tracking: first-fit allocation, conflict detection |
| **Transceiver model** | Explicit `transceivers` per node, `node_link_inc` matrix | Không có transceiver constraint rõ ràng |
| **Reconfiguration** | MBB: `peak_usage = max(old_lp, new_lp)` per link | `rho_limit`: tổng lightpath thay đổi (added + removed) so với baseline |

---

## 5. Chi tiết cách giải quyết bằng GA (ga-eon-optimization)

### 5.1. Mã hóa Chromosome (Encoding)

Chromosome gồm **2 phần**:

```
Chromosome = {
    routing_genes:   [r0, r1, ..., r_{D-1}]     // D = số demands
    lightpath_genes: [y0, y1, ..., y_{L-1}]     // L = số IP links
}
```

- `routing_genes[d]` thuộc `{0, 1, ..., k-1}`: index đường đi IP cho demand `d` trong `demand_paths[d]`
- `lightpath_genes[l]` thuộc `{0, 1, ..., N}`: số lightpath trên IP link `l`

**Ý nghĩa**: Routing genes quyết định traffic đi theo đường nào, lightpath genes quyết định capacity cấp phát cho mỗi link.

### 5.2. Luồng xử lý chính

```mermaid
flowchart TD
    A["main.py: Parse args"] --> B["network.py: create_network() / load_from_json()"]
    B --> C["NetworkData + demand_paths + ip_links"]
    C --> D["GAEngine.__init__(): Tạo Evaluator"]
    D --> E["Evaluator.__init__(): Pre-compute NumPy arrays"]
    E --> F["GAEngine._init_population(): Khởi tạo population"]
    F --> G["Generation Loop"]
    G --> H["Evaluate: evaluator.evaluate(chrom, prev)"]
    H --> I["Sort by fitness"]
    I --> J{Converged?}
    J -->|Yes| K["Return GAResult"]
    J -->|No| L["_next_generation()"]
    L --> M["Elitism + Selection + Crossover + Mutation"]
    M --> G
```

### 5.3. Pre-computation (Evaluator.__init__)

Evaluator pre-compute các mảng NumPy cho vectorized evaluation:

```python
# 1. demand_volumes: (D,) - volume mỗi demand
demand_volumes = [d.volume for d in demands]      # (D,)

# 2. node_tx_limits: (N,) - giới hạn transceiver mỗi node
node_tx_limits = [n.transceivers for n in ip_nodes] # (N,)

# 3. path_link_fwd[d,p,l]: volume demand d nếu dùng path p qua link l chiều forward
# 4. path_link_bwd[d,p,l]: tương tự cho chiều backward
path_link_fwd = np.zeros((D, K, L))  # D demands * K paths * L links
path_link_bwd = np.zeros((D, K, L))

# 5. path_hops[d,p]: số hop của path p cho demand d
path_hops = np.zeros((D, K))

# 6. node_link_inc[n,l] = 1 nếu link l nối với node n (incidence matrix)
node_link_inc = np.zeros((N, L))

# 7. link_min_spectrum[l]: min spectrum slots trên optical path của link l
link_min_spectrum = np.full(L, spectrum_slots)
```

### 5.4. Hàm Fitness (Evaluation)

Với mỗi chromosome `(routing, lp)`:

```python
# Input vectors
routing = np.array(chrom.routing_genes)  # (D,) - path index per demand
lp = np.array(chrom.lightpath_genes)     # (L,) - lightpath count per link

# 1. Tính tải trên mỗi link (vectorized fancy indexing)
fwd_loads = sum(path_link_fwd[d, routing[d], :] for all d)  # (L,)
bwd_loads = sum(path_link_bwd[d, routing[d], :] for all d)  # (L,)
max_loads = max(fwd_loads, bwd_loads)                         # (L,)

# 2. Capacity check
capacities = lp * eff_capacity                    # (L,)
deficits = max(0, max_loads - capacities)          # (L,)
p_cap = sum(deficits^1.5)

# 3. Transceiver check (matrix-vector multiply)
usage = node_link_inc @ lp                         # (N,)
overflows = max(0, usage - node_tx_limits)         # (N,)
p_tx = sum(overflows^1.5)

# 4. Spectrum check
slots_needed = lp * (1 + guardband)                # (L,)
spec_failures = count(active & (slots_needed > link_min_spectrum))
p_spec = spec_failures * 10

# 5. MBB check (nếu có prev chromosome)
peak_per_link = max(prev_lp, lp)                   # (L,)
peak_usage = node_link_inc @ peak_per_link         # (N,)
mbb_overflows = max(0, peak_usage - node_tx_limits)# (N,)
p_mbb = sum(mbb_overflows^1.5)

# 6. Latency
latency = sum(demand_volumes * path_hops[d, routing[d]])

# 7. Total fitness
fitness = alpha * sum(lp) + beta * latency
        + w_tx * p_tx + w_cap * p_cap
        + w_spec * p_spec + w_mbb * p_mbb
```

### 5.5. Khởi tạo Population

**Mode bình thuong** (không có previous solution):
1. Random `routing_genes`: mỗi demand chọn ngẫu nhiên path index trong `{0..k-1}`
2. Tính `lightpath_genes` bằng **generous allocation**:
   - Tính `needed[l] = ceil(max_load[l] / eff_cap)` cho mỗi link
   - Sắp xếp link theo `needed` giảm dần
   - Cấp phát greedy: `genes[l] = min(needed[l], avail[from], avail[to])`
   - Mỗi LP cấp giảm transceiver available ở 2 đầu

**Mode MBB** (có `prev_chromosome`):
1. 1 copy exact của previous solution
2. 30% population: **near-previous** - thay đổi 1-2 routing genes, lightpath genes cap tại `prev + 1`
3. Phần còn lại: random routing + **FMLC** (inflate từ zero với shuffled order)

### 5.6. Toán tử GA

#### Selection: Tournament (size=3)
```python
picks = random.sample(scored, 3)
winner = min(picks, key=fitness)
```

#### Crossover: Hybrid
- **Lightpath genes**: **Uniform crossover** - mỗi gene chọn ngẫu nhiên từ parent 1 hoặc 2
- **Routing genes**: **Two-point crossover** - chọn 2 điểm cắt, swap segment giữa

```python
# Uniform on lightpaths
lp1[i] = p1.lp[i] if random() < 0.5 else p2.lp[i]

# Two-point on routing  
a, b = sorted(random.sample(range(D), 2))
for i in range(a, b+1):
    r1[i], r2[i] = p2.routing[i], p1.routing[i]
```

#### Mutation: Context-aware (3 chiến lược)

```mermaid
flowchart TD
    A["Evaluate chromosome"] --> B{Feasible?}
    B -->|No: MBB violations| C["fix_mbb: Giảm LP ở node có peak overflow cao nhất"]
    B -->|No: TX violations| D["fix_tx: Giảm LP ở node có TX overflow cao nhất"]
    B -->|No: Cap violations| E["fix_cap: Thêm LP ở link có capacity deficit lớn nhất"]
    B -->|Yes| F{Roll random}
    F -->|50%| G["remove_lp: Giảm LP ở link có spare capacity lớn nhất"]
    F -->|30%| H["add_lp: Thêm LP ở link ngẫu nhiên (nếu còn TX)"]
    F -->|20%| I["reroute: Đổi routing gene cho 1 demand random"]
```

**Chi tiết từng operator**:

- **fix_mbb**: Tìm node có MBB overflow lớn nhất -> giảm LP ở link nào tăng nhiều nhất so với prev
- **fix_tx**: Tìm node overflow TX lớn nhất -> giảm LP ở link có LP nhiều nhất tại node đó
- **fix_cap**: Tìm link deficit lớn nhất -> thêm LP nhưng respect TX limit
- **remove_lp**: Ưu tiên link có spare capacity (sorted by spare or MBB impact) -> giảm 1 LP
- **add_lp**: Random link -> thêm 1 LP nếu cả 2 đầu node còn TX budget. MBB-aware: check peak usage
- **reroute**: Random demand -> đổi path -> recompute FMLC, take max of old and new LP

### 5.7. Generation Cycle

```python
for gen in range(max_generations):
    # 1. Evaluate all
    scored = [(chrom, evaluate(chrom, prev)) for chrom in population]
    scored.sort(by=fitness)
    
    # 2. Track best
    if scored[0].fitness < best_fitness:
        best = copy(scored[0])
    
    # 3. Check convergence (no improvement for 30 gens)
    if gen - last_improvement >= convergence_window:
        break
    
    # 4. Build next generation
    next_pop = []
    # Elitism: top 10%
    next_pop.extend(scored[:elite_n])
    
    # Fill rest with offspring
    while len(next_pop) < pop_size:
        p1, p2 = tournament_select(scored), tournament_select(scored)
        if random() < crossover_rate:     # 0.8
            c1, c2 = crossover(p1, p2)
        else:
            c1, c2 = copy(p1), copy(p2)
        if random() < mutation_rate:      # 0.3
            c1 = mutate(c1)
        if random() < mutation_rate:
            c2 = mutate(c2)
        next_pop.extend([c1, c2])
    
    population = next_pop
```

### 5.8. Temporal Optimization (Multi-timestep)

Tối ưu qua nhiều timestep (Eq. 9a-9c):

```mermaid
flowchart LR
    T1["T=1: GA run (no prev)"] --> T2["T=2: GA run (prev = best_T1)"]
    T2 --> T3["T=3: GA run (prev = best_T2)"]
    T3 --> R["Combined fitness + reconfig penalties"]
```

1. **9a**: `combined_fitness = sum(fitness_t)` - tối thiểu tổng fitness
2. **9b**: `reconfig_count = count(LP changed between timesteps)` - đếm reconfiguration
3. **9c**: `reconfig_count <= rho * |E_IP|` - giới hạn reconfiguration (hard hoặc soft)

Mỗi timestep:
- Demand volume biến đổi ±variation (default 30%) so với base
- GA chạy với `prev_chromosome = best solution từ timestep trước`
- MBB-aware initialization: 30% population seeded từ previous solution

### 5.9. Hiệu suất tính toán

GA sử dụng **NumPy vectorization** cho performance:
- Pre-compute `path_link_fwd`, `path_link_bwd` matrices: (D, K, L)
- `node_link_inc` matrix: (N, L) - tính transceiver usage bằng matrix-vector multiply
- Fancy indexing: `path_link_fwd[d_idx, routing]` cho tải trên mỗi link
- Claimed ~80x speedup so với pure Python

---

## 6. Tổng hợp các khác biệt chính

| Dimension | GA repo | SA repo |
|---|---|---|
| **Metaheuristic** | Genetic Algorithm (population-based) | Simulated Annealing (single-solution) |
| **Encoding** | Vector genes: `[routing_genes, lightpath_genes]` | State object: `x, y, z, s, lightpath_info` |
| **Constraints** | Penalty-based (soft) - infeasible solutions survive with high fitness | Hard constraints - infeasible neighbors rejected |
| **Spectrum** | Aggregate: `total_slots_needed <= available` | Granular: per-slot first-fit, conflict detection |
| **Transceiver** | Explicit constraint + penalty | Không có transceiver constraint |
| **Lightpath model** | Count-only: `lp[link] = number` | Object-level: `Lightpath(id, ip_link, opt_path, slot, slots)` |
| **Optical routing** | Pre-computed, stored in data structure | On-the-fly via `nx.shortest_simple_paths()` |
| **MBB** | `peak_usage = max(old, new)` per link, penalty-based | Make-before-break protocol: add new LP -> verify -> remove old LP |
| **Reconfiguration** | Per-link LP change count, limit = `rho * |E_IP|` | Lightpath signature counter: added + removed vs baseline, `rho_limit` tuyệt đối |
| **Input data** | JSON file hoặc hardcoded topology | Random generation từ tham số |
| **Performance** | NumPy vectorized, ~0.2-0.5s per generation | Pure Python + NetworkX, slower per iteration |
| **Multi-timestep** | Built-in temporal optimization | Chỉ single timestep |

---

## 7. Sơ đồ luồng dữ liệu tổng thể của GA

```mermaid
flowchart TD
    subgraph Input
        JSON["JSON file / Topology def"]
        JSON --> Loader["json_loader / network.py"]
        Loader --> NetData["NetworkData"]
        NetData --> IPNodes["ip_nodes: List[IPNode]"]
        NetData --> FLinks["fiber_links: List[FiberLink]"]
        NetData --> IPLinks["ip_links: List[IPLink] + optical_paths"]
        NetData --> Demands["demands: List[Demand]"]
        NetData --> DPaths["demand_paths: List[List[List[int]]]"]
        NetData --> Params["GAParams"]
    end

    subgraph Preprocessing
        IPNodes & FLinks & IPLinks & DPaths --> EvalInit["Evaluator.__init__()"]
        EvalInit --> PLF["path_link_fwd: (D,K,L)"]
        EvalInit --> PLB["path_link_bwd: (D,K,L)"]
        EvalInit --> NLI["node_link_inc: (N,L)"]
        EvalInit --> LMS["link_min_spectrum: (L,)"]
    end

    subgraph GA_Loop["GA Loop"]
        Init["_init_population()"] --> Pop["Population: List[Chromosome]"]
        Pop --> Eval["evaluate(chrom, prev)"]
        PLF & PLB & NLI & LMS --> Eval
        Eval --> Scored["Scored population"]
        Scored --> Best["Track best"]
        Scored --> NextGen["_next_generation()"]
        NextGen --> Select["Tournament selection"]
        NextGen --> Cross["Crossover: uniform LP + 2-point routing"]
        NextGen --> Mutate["Mutation: fix/remove/add/reroute"]
        Select & Cross & Mutate --> Pop
    end

    subgraph Output
        Best --> Result["GAResult"]
        Result --> Fitness["best_fitness"]
        Result --> Chrom["best_chromosome"]
        Result --> EvalR["EvaluationResult"]
        Result --> History["history: List[GenerationRecord]"]
    end
```

