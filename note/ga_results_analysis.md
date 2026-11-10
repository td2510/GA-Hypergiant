# Phân tích kết quả GA và so sánh dữ liệu đầu vào GA vs SA

## 1. Kết quả chạy hiện tại của GA repo

Kết quả từ file `network_heavy_50d.json` (8 IP nodes, 50 demands, lightpath capacity = 400 Gbps):

### 1.1. GA Convergence

![GA Convergence](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/figures/ga_convergence.png)

**Nhận xét:**
- **Fitness**: Hội tụ rất nhanh (~generation 15), best fitness ≈ 729.32 (rất nhỏ so với avg ban đầu ~70,000)
- **Feasibility**: Bắt đầu ~25%, nhanh chóng lên ~100% sau gen 20, dao động 85-100% sau gen 60
- **Total Lightpaths**: Giảm từ ~52 xuống **38 LPs** (stable từ gen 60)
- **Constraint Violations**: TX Overflow = 0, MBB Violations = 0 suốt quá trình -> **không có temporal/MBB test**
- **Wall time**: 4.9s -> rất nhanh

### 1.2. Network Topology

![Network Topology](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/figures/network_topology.png)

**Nhận xét:**
- 8 nodes (N0-N7), **full-mesh IP links** (C(8,2) = 28 candidate links)
- Nhiều link có lightpath (line width lớn), đặc biệt quanh N1, N4, N5
- Label: "8 nodes, 50 demands" -> IP graph rất dense

### 1.3. Transceiver Usage

![Transceiver Usage](file:///d:/workspace/Hypergiant-isp/ga-eon-optimization/figures/transceivers.png)

**Nhận xét:**
- TX limit = 20 mỗi node, sử dụng cao nhất là N5 (13/20 = 65%)
- Không có overflow -> ràng buộc TX thỏa mãn tốt
- TX utilization trung bình ~50% -> còn dư nhiều TX budget

---

## 2. Điểm cần cải thiện của GA

### 2.1. Fitness function khác biệt mục tiêu

> [!WARNING]
> GA **không thuần minimize số lightpath** mà dùng fitness phức tạp:
> `fitness = alpha * totalLPs + beta * latency + penalties`
> Trong khi SA **chỉ minimize số lightpath** (objective = count(lightpaths), infeasible -> cost = inf)

| GA | SA |
|---|---|
| `fitness = 1.0 * 38 + 0.1 * latency + penalties = 729.32` | `objective = 186 lightpaths` (100 demands case) |
| Latency và penalties chiếm phần lớn fitness | Objective là pure count |

-> GA cần điều chỉnh weights hoặc objective nếu muốn so sánh trực tiếp.

### 2.2. IP links dùng full-mesh (ALL pairs)

```
GA: Candidate IP links = C(N,2) = C(8,2) = 28 links
SA: IP links = 8 links (specific topology, sparse)
```

GA cho phép demand routing trên bất kỳ cặp node nào (full-mesh), trong khi SA chỉ cho phép routing trên các IP link đã có trong topology. Điều này khiến GA giải quyết bài toán **dễ hơn** vì không gian routing rộng hơn -> ít cần nhiều lightpath.

### 2.3. Spectrum check quá đơn giản

GA chỉ kiểm tra aggregate: `lp * (1 + guardband) <= link_min_spectrum`
- Không track từng slot spectrum
- Không kiểm tra conflict giữa các lightpath trên cùng fiber
- Không có `num_slots` concept tường minh (dùng `spectrum_slots = 12` default)

SA kiểm tra per-slot first-fit allocation, đây mới là constraint thực tế.

### 2.4. Thiếu capacity check theo chiều directed

GA tính `max_load = max(fwd_load, bwd_load)` trên **undirected** link.
SA check capacity theo **directed** IP link (u,v) và (v,u) riêng biệt.

### 2.5. Hội tụ sớm, chưa explore đủ

- Hội tụ tại gen ~60/200, feasibility rate dao động (giảm về 85% sau gen 60) -> có thể GA đang bị stuck
- Mutation rate 0.3 có thể quá thấp khi population đã converge

---

## 3. So sánh dữ liệu đầu vào

### 3.1. KHÁC BIỆT - Hai repo KHÔNG dùng cùng bộ data

| Khía cạnh | GA (network_heavy_50d) | SA (default.yaml) |
|---|---|---|
| **Nguồn data** | File JSON static | Random generation từ config |
| **Optical nodes** | 10 | 10 |
| **Optical links** | 26 | 14 |
| **IP nodes** | 8 | 6 |
| **IP links** | 28 (full mesh) | 8 (sparse graph) |
| **Demands** | 50 (fixed in JSON) | 110 (random generated) |
| **Demand volume** | 51.7 - 249.9 Gbps | 20 - 100 Gbps |
| **LP capacity** | 400 * 0.5 = **200 Gbps** effective | **80 Gbps** (no utilization factor) |
| **Spectrum** | `spectrum_slots=12`, `guardband=1` (aggregate) | `num_slots=70`, per-slot tracking |
| **Transceiver** | 20/node (explicit constraint) | Không có constraint |
| **IP-to-Opt mapping** | Fixed in JSON (nhiều IP -> cùng 1 Opt) | Random sample |
| **Reconfiguration** | MBB: `peak = max(old, new)` | `rho_limit = 35` lightpath changes |

> [!IMPORTANT]
> **Kết luận: Hai repo hiện tại KHÔNG dùng cùng bộ dữ liệu đầu vào.** Chúng khác nhau ở hầu hết mọi khía cạnh: topology, demands, capacity, constraints, spectrum model.

### 3.2. Chi tiết từng khác biệt

#### a) Topology Source
- **GA**: Load từ JSON file có sẵn (static). Topology cố định, reproducible.
- **SA**: Sinh **ngẫu nhiên** từ tham số config. Cùng seed -> cùng topology, nhưng topology không được lưu dưới dạng file.

#### b) IP Links
- **GA**: `candidateIpLinks` trong JSON = **all-pairs mesh** (mọi cặp IP node). VD: 8 nodes -> 28 links
- **SA**: `ip_links = 8` trong config -> topology IP cụ thể, **sparse graph**. IP link chỉ tồn tại nếu được sinh bởi `generate_ip_topology()`.

#### c) Lightpath Capacity
- **GA**: `lightpathCapacityGbps = 400, maxUtilization = 0.5` -> effective = **200 Gbps/LP**
- **SA**: `lightpath_capacity = 80` -> effective = **80 Gbps/LP**

Khác biệt ~2.5x capacity per LP!

#### d) Demands
- **GA**: Fixed trong JSON, volume 51.7-249.9 Gbps
- **SA**: Sinh ngẫu nhiên, bandwidth 20-100 Gbps

#### e) Spectrum
- **GA**: `spectrum_slots=12` (default), kiểm tra aggregate
- **SA**: `num_slots=70-100`, track per-slot, first-fit allocation

---

## 4. Cách làm cho GA dùng cùng bộ data như SA

### Hướng đề xuất: Viết script converter SA -> GA JSON

Cách khả thi nhất: **sinh topology bằng SA code, rồi export ra JSON format mà GA đọc được**.

```mermaid
flowchart LR
    A["SA: generate_multilayer_topology()"] --> B["PhysicalNetwork + IP Graph + ip_to_opt_map"]
    A2["SA: generate_random_demands()"] --> C["List[Demand]"]
    B & C --> D["Converter Script"]
    D --> E["GA-compatible JSON file"]
    E --> F["GA: load_from_json()"]
```

#### Những gì converter cần làm:

1. **Optical nodes** -> `opticalNodes` array
2. **Optical graph edges** -> `opticalLinks` array (với `wavelengthCapacity`, `lengthKm`)
3. **IP nodes** -> `ipNodes` array (cần thêm `transceivers` field nếu GA cần)
4. **IP graph edges** -> `candidateIpLinks` (KHÔNG phải all-pairs, mà chỉ edges có trong IP graph)
5. **IP-to-optical mapping** -> `opticalNodeId` per IP node
6. **Optical paths** per IP link -> `opticalPaths` (tính bằng k-shortest paths trên optical graph)
7. **Demands** -> `demands` array

#### Các tham số cần thống nhất:

| Tham số | Cần thống nhất thành |
|---|---|
| `lightpathCapacity` | Dùng cùng giá trị (VD: 80 Gbps) |
| `maxUtilization` | SA không có -> GA set = 1.0 (hoặc SA thêm) |
| `num_slots` / `spectrum_slots` | Dùng cùng giá trị |
| `transceivers` | SA cần thêm transceiver constraint, hoặc GA bỏ nó |
| `k_paths` | Dùng cùng giá trị (VD: 3) |
| `guardband` | Dùng cùng giá trị |

#### Ví dụ code converter (pseudo):

```python
def sa_to_ga_json(opt_nodes, opt_links, ip_nodes, ip_links,
                  ip_to_opt_map, demands, config):
    """Convert SA-generated data to GA JSON format."""
    return {
        "parameters": {
            "lightpathCapacityGbps": config["lightpath_capacity"],
            "maxUtilization": 1.0,  # SA has no utilization factor
            "kPaths": 3,
            "spectrumSlots": config["num_slots"],
            "guardband": 0,
        },
        "opticalNodes": [
            {"id": i, "name": f"Opt_{i}"}
            for i in range(opt_nodes)
        ],
        "ipNodes": [
            {"id": i, "name": f"IP_{i}",
             "transceivers": 999,  # SA has no TX limit
             "opticalNodeId": ip_to_opt_map[i]}
            for i in range(ip_nodes)
        ],
        "opticalLinks": [
            {"src": u, "dst": v,
             "wavelengthCapacity": 999,
             "spectrumSlots": config["num_slots"],
             "lengthKm": opt_graph[u][v]["weight"]}
            for u, v in opt_graph.edges()
            if u < v  # undirected
        ],
        "candidateIpLinks": [
            {"src": u, "dst": v,
             "opticalPaths": compute_optical_paths(u, v, opt_graph, ip_to_opt_map)}
            for u, v in ip_graph.edges()
            if u < v  # undirected, NOT all-pairs
        ],
        "demands": [
            {"source": d.s, "destination": d.t, "volume": d.bandwidth}
            for d in demands
        ],
    }
```

> [!IMPORTANT]
> **Quyết định quan trọng**: IP links trong GA JSON nên là **chỉ các edges có trong IP graph của SA** (sparse, ~8 links), KHÔNG phải all-pairs mesh (28 links). Nếu GA dùng all-pairs, bài toán sẽ dễ hơn nhiều vì demand có thể routing trực tiếp qua 1 hop.

### Những thay đổi cần thiết ở GA code:

Ngoài converter, GA code cũng cần sửa 1 số chỗ:

1. **json_loader.py**: Hỗ trợ đọc `spectrumSlots` per-link (đã có, nhưng cần kiểm tra)
2. **evaluator.py**: Nếu muốn kiểm tra spectrum per-slot thay vì aggregate, cần viết lại spectrum check
3. **GAParams**: Set `max_utilization = 1.0` để match SA (hoặc tham số hóa từ JSON)
4. **Demand paths**: Kiểm tra k-shortest paths chạy trên **IP sparse graph** thay vì full-mesh

Bạn muốn tôi triển khai converter script này không?
