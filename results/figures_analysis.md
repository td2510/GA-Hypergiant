# Detailed analysis of GA and SA figures

## Experimental context

All comparisons use the same directed topology, demand set, initial state `z0`,
strict decoder, and Make-Before-Break validator for each paired run. Each point
is one deterministic seed. GA uses 2,000 generations (40,001 fitness requests
and 30,830-33,012 full evaluations); SA uses 430-433 full evaluations. Runtime
and convergence plots therefore describe these configured runs and are not an
equal-budget speed comparison.

| Demands | z0 LP | GA LP | SA LP | GA advantage | GA advantage vs SA | GA runtime (s) | SA runtime (s) | GA slower by |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 63 | 30 | 58 | 28 LP | 48.28% | 45.499 | 1.741 | 26.13x |
| 40 | 96 | 61 | 91 | 30 LP | 32.97% | 41.665 | 2.915 | 14.29x |
| 60 | 137 | 102 | 132 | 30 LP | 22.73% | 49.345 | 4.953 | 9.96x |
| 80 | 177 | 142 | 166 | 24 LP | 14.46% | 57.863 | 6.482 | 8.93x |
| 100 | 213 | 178 | 208 | 30 LP | 14.42% | 76.846 | 9.532 | 8.06x |
| 120 | 246 | 211 | 243 | 32 LP | 13.17% | 85.533 | 11.411 | 7.50x |

## `comparison_lightpaths.png`

Lower is better. GA is better at all six demand levels, saving 24-32
lightpaths relative to SA. The absolute advantage remains stable, but the
relative advantage narrows from 48.28% at 20 demands to 13.17% at 120 demands
because the total network load grows. Relative to `z0`, GA removes
52.38/36.46/25.55/19.77/16.43/14.23%, whereas SA removes only
7.94/5.21/3.65/6.21/2.35/1.22%. For the primary lightpath/energy objective,
GA wins clearly under the configured budgets.

## `comparison_runtime.png`

Lower is better. SA is faster at every demand level. GA takes 7.50x-26.13x
longer, although this ratio decreases as demand grows because SA's per-move
cost rises more steeply. This does not establish that the SA implementation is
intrinsically faster at equal search effort: GA performs roughly 72-77 times
as many full evaluations. The plot shows a quality-time trade-off: SA returns
quickly but retains 24-32 more lightpaths; GA spends much more search effort to
obtain the lower objective.

## `comparison_reconfiguration.png`

Lower means fewer changes from `z0`, while every value must remain at most
`rho=35`. SA is slightly better at 20 and 40 demands (33 versus GA's 35); the
algorithms tie at 35 for 60-120 demands. GA consistently uses the full change
budget to remove more lightpaths. SA's lower value at the two smallest cases is
not evidence of a better lightpath solution; it reflects a more conservative
move away from `z0`.

## `comparison_feasibility.png`

The algorithms tie: every one of the 12 solutions is feasible. All directed
capacity, final spectrum, transient MBB spectrum, mapping, flow, and
reconfiguration constraints have zero violations. This plot confirms that the
lightpath advantage of GA is not obtained by accepting infeasible solutions.

## `comparison_convergence_by_evaluations.png`

This plot focuses on the largest 120-demand case and uses a logarithmic
evaluation axis. GA reaches its final 211 lightpaths at generation 23 and 363
full evaluations. SA reaches its final 243 lightpaths at generation 76 and 229
evaluations. Thus SA stabilizes with fewer evaluations, but at a solution 32
lightpaths (13.17%) worse. GA continues to 33,012 full evaluations without
improving beyond 211; the remaining effort demonstrates sustained exploration,
not additional objective gain. The algorithms should be rerun at an equal
full-evaluation budget before making a formal convergence-efficiency claim.

## `ga_convergence.png`

The six GA curves fall rapidly, then flatten. Generation-0 to final changes are
59→30, 89→61, 133→102, 173→142, 209→178, and 236→211. The final values are
first found at generations 91, 141, 42, 38, 44, and 23 respectively. Therefore
2,000 generations are useful as a stress test of exploration, but most objective
progress occurs in the first 150 generations for these seeds. A practical
runtime-oriented stopping rule could require both long objective stagnation and
healthy diversity, while retaining 2,000 generations for research experiments.

## `ga_diversity.png`

The combined genotype/routing diversity remains high. Across the six cases its
minimum is 0.652-0.660, overall mean is 0.667-0.727, and final-100-generation
mean is 0.668-0.734. Diversity falls slightly as demand count grows, which is
expected because a fixed population of 20 samples a much larger chromosome
space. It never approaches collapse, so the long flat portions in the
convergence plot are objective stagnation under continued exploration rather
than duplicate-population under-exploration.

## `ga_adaptive_mutation.png`

The upper panel shows mutation probability escalating from 0.25 through the
adaptive tiers to 0.45, 0.70, and 0.90 as stagnation persists. The lower panel
shows immigrants increasing in parallel; periodic restarts replace up to 10
members, half of the population. Depending on the case, 15-19 half-population
restart generations occur. Temporary drops indicate that an improvement resets
the stagnation counter. The mechanism is active and prevents population
collapse, although it does not improve the incumbent after the early plateau.

## `ga_cache_effect.png`

Solid lines are fitness requests and all end at 40,001. Dashed lines are real
decoder/validator executions and end at 30,830/31,704/32,564/32,395/32,881/
33,012. Cache-hit rates are 22.93/20.74/18.59/19.01/17.80/17.47%. The gap is
moderate and generally shrinks for larger demand sets, indicating that their
larger search spaces yield more unique chromosomes. Cache hits are accounted
for separately and no longer masquerade as full evaluations.

## `transceivers.png`

The model uses two transponders per lightpath, so this plot is exactly the
lightpath result scaled by two. GA requires 60/122/204/284/356/422
transponders, versus SA's 116/182/264/332/416/486. GA saves
56/60/60/48/60/64 transponders. The percentage advantage is identical to the
lightpath plot; this is an equipment/energy interpretation, not independent
evidence.

## `network_topology.png`

This is not an algorithm comparison. It shows the shared two-layer network
used by all six demand sets: an optical layer with 10 nodes and 14 undirected
fiber links, and an IP layer with 6 nodes and 8 undirected links. Each IP-node
label includes its optical-node mapping. Only traffic demands change between
the six instances; the topology and mapping remain fixed.

## Overall conclusion

- **Solution quality:** GA wins at every tested demand level, using 13.17%-48.28%
  fewer lightpaths than SA under the configured budgets.
- **Runtime:** SA wins decisively, returning in 1.74-11.41 seconds versus
  41.66-85.53 seconds for GA.
- **Feasibility:** tie; all solutions satisfy strict MBB constraints.
- **Reconfiguration distance:** SA is lower by two changes at 20/40 demands;
  the algorithms tie at the limit for 60-120 demands.
- **Scientific limitation:** these are single-seed, unequal-budget comparisons.
  Multiple seeds and matched full-evaluation budgets are required for
  publication-grade claims about algorithm superiority.
