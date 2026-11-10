# GA vs SA Optimization Walkthrough

This document outlines the architectural changes made to the Genetic Algorithm (GA) implementation to accurately model the exact EON (Elastic Optical Network) constraints from the ATC 2026 paper, and presents the comparative evaluation results against the Simulated Annealing (SA) implementation.

## 1. Summary of Architectural Improvements

We successfully upgraded `ga-eon-optimization` to conform to the precise constraints of the ATC 2026 paper, fixing all previously identified discrepancies. The algorithm is now capable of a fair and rigorous comparison against SA.

### Key Enhancements:
- **Directed Graph Model (Option B)**: We modified the data structures, `converter_sa_to_ga.py`, and `json_loader.py` to preserve the directionality of both IP and fiber links. The network load is now evaluated accurately per directional edge.
- **Explicit Slot-Level Spectrum Tracking**: Replaced the simplified aggregate constraint check with an exact, per-slot spectrum conflict tracker. `LightpathAlloc` objects now keep track of the specific optical path and exact frequency slot assigned to every lightpath.
- **MBB Feasibility Constraint (Eq. 14)**: Added accurate detection for overlapping transient states (where both old and new lightpaths exist simultaneously) and implemented an **MBB Repair Heuristic** based on First-Fit to actively fix MBB violations during mutations.
- **Reconfiguration Distance Constraint (Eq. 16)**: Added tracking for $\rho$, the number of added and removed lightpaths, ensuring the distance from the initial state respects `rho_limit`.
- **Advanced GA Operators**: Implemented Multi-Zone Crossover (which treats IP routing and optical lightpaths with separate strategies), Optical First-Fit Mutations, and Adaptive Mutation Rates to combat early convergence.

## 2. Evaluation Results (GA vs. SA)

To validate the changes, we ran a demand sweep (from 5 to 100 demands) using both SA and our newly upgraded GA on identical input topologies.

### Lightpath Optimization Performance

> [!TIP]
> The upgraded Genetic Algorithm demonstrates superior optimization capabilities, especially as network congestion increases. For 100 demands, GA successfully packed the traffic into **130 lightpaths** compared to SA's **149 lightpaths**, all while strictly respecting capacity, transceiver, MBB, and per-slot spectrum constraints!

![Comparison of total lightpaths used by GA vs SA](/C:/Users/dinht/.gemini/antigravity-ide/brain/2901d84d-29e8-4dba-b70d-ef2d657ab47c/comparison_lightpaths.png)

### Numeric Breakdown
| Demands | SA Best LPs | GA Best LPs | SA Feasible? | GA Feasible? |
|---------|-------------|-------------|--------------|--------------|
| 10      | 14          | 13          | Yes          | Yes          |
| 30      | 44          | 44          | Yes          | Yes          |
| 50      | 78          | 70          | Yes          | Yes          |
| 70      | 105         | 99          | Yes          | Yes          |
| 100     | 149         | 130         | Yes          | Yes          |

*(Both algorithms successfully met all stringent ATC 2026 constraints in all tested scenarios)*

## 3. Conclusion
By upgrading the GA framework to track explicit spectrum slots, employ multi-zone crossover, and properly penalize/repair MBB overlapping transients, we have established GA as a highly effective optimizer for the Multi-Layer Reoptimization problem. The comparative study provides solid evidence that the GA implementation can successfully navigate the highly constrained space and out-perform SA in large-scale congestion scenarios.
