# Results

## Gate verification

All 108 runs (nine forecast/delay scenarios, four weather-year blocks and three policies) close
the hourly energy balance. The maximum balance residual is `2.84e-14`; comfort-bound violations
and clipped battery actions are both 0. The four chronological year blocks have distinct
normalized hashes, and Years 1, 2 and 3 are the held-out evaluation years [@fig:checks].

## Primary held-out comparison

In the primary scenario (raw forecast error, zero delay), the central MPC lowers mean annual peak
demand to `180.9 kW`, compared with `193.6 kW` for local control and `227.4 kW` for the threshold
rule [@fig:results]. The paired mean difference for MPC minus local is `-12.72 kW` across the
three held-out years, and MPC peak is lower than local in every held-out year. MPC also reduces
mean annual energy cost to `76878.4 EUR` from `79116 EUR` for local control, a paired difference
of `-2237.6 EUR`, while rule-based control slightly raises mean cost.

MPC achieves this reduction with small cooling-service curtailment: mean annual discomfort
fraction is `0.0032` (about `0.32%` of baseline cooling thermal demand), and the mean number of
hours above the 120 kW feeder level falls from `985` under local control to `553.3` under MPC.
Rule-based control raises both mean peak and hours above the feeder limit relative to local
control in this configuration.

| Metric (primary scenario) | Local | Rule | MPC | MPC minus local |
|---|---:|---:|---:|---:|
| Mean annual peak (kW) | 193.6 | 227.4 | 180.9 | -12.72 |
| Mean annual energy cost (EUR) | 79116 | 79171.4 | 76878.4 | -2237.6 |
| Mean discomfort fraction | 0.0 | 0.0 | 0.0032 | 0.0032 |
| Mean hours above 120 kW | 985 | 1237.3 | 553.3 | -431.7 |

: Primary held-out comparison across three weather years. {#tbl:primary}

## Stress forecast and delay grid

The ranking is not robust to shared-signal degradation. Across the nine scenarios, MPC peak is
higher than local peak in all three held-out years in four settings: perfect forecast with 6 h
delay (`+6.37 kW`), raw error with 6 h delay (`+14.0 kW`), amplified error with zero delay
(`+16.61 kW`), and amplified error with 6 h delay (`+3.12 kW`). In the amplified-error, 12 h
delay setting MPC exceeds local in one held-out year.

| Scenario | Error scale | Delay (h) | MPC minus local peak (kW) | Years MPC peak higher |
|---|---:|---:|---:|---|
| `error0.0-delay06` | 0.0 | 6 | 6.37 | 1, 2, 3 |
| `error1.0-delay06` | 1.0 | 6 | 14.0 | 1, 2, 3 |
| `error2.0-delay00` | 2.0 | 0 | 16.61 | 1, 2, 3 |
| `error2.0-delay06` | 2.0 | 6 | 3.12 | 1, 2, 3 |
| `error2.0-delay12` | 2.0 | 12 | 2.96 | 3 |

: Stress settings where coordinated MPC exceeds local peak in at least one held-out year. {#tbl:stress}

[@fig:stress] displays the full grid. The result directly answers the motivating release-boundary
question: coordination under a shared forecast can create a new peak relative to local control,
even though the same controller lowers the peak under the primary scenario. Perfect forecast with
no delay produces the largest MPC peak reduction (`-19.28 kW`), showing that forecast quality
matters independently of the controller formulation.

## Evidence boundary

These results describe a deterministic two-building model with a fixed tariff, discrete battery
levels and a cooling-service comfort bound. The held-out years are deterministic weather blocks,
not independent population samples, and the forecast-error and persistence-delay operators are
stress mechanics rather than empirical forecast distributions. The evidence supports the internal
claim that shared-signal quality can reverse the peak ranking in this model; it does not establish
district-scale performance, deployment benefit or physical indoor-temperature comfort.
