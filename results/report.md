# GA and SA experiment results

| Demands | GA lightpaths | SA lightpaths | GA runtime (s) | SA runtime (s) | GA full evaluations | SA full evaluations |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | 30 | 58 | 45.498522 | 1.741403 | 30830 | 430 |
| 40 | 61 | 91 | 41.664832 | 2.914691 | 31704 | 430 |
| 60 | 102 | 132 | 49.344973 | 4.952907 | 32564 | 433 |
| 80 | 142 | 166 | 57.862808 | 6.482039 | 32395 | 430 |
| 100 | 178 | 208 | 76.846337 | 9.531948 | 32881 | 433 |
| 120 | 211 | 243 | 85.533187 | 11.410960 | 33012 | 433 |

All reported solutions passed the common strict validator.

Runtime and convergence are descriptive only: GA uses 2,000 generations while SA uses 430-433 full evaluations. This is not an equal-budget comparison.
