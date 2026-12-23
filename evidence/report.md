# Community energy and flexible demand pilot

Local exploratory stress test for GNN Research Study 12 using pinned CityLearn 2021 weather/load/PV/battery data.
No remote write or public release occurred.

Data: `citylearn_challenge_2021` tag `v3.8.4` at commit `46af9a2979ce4b5216cd19f71d290eb07456c6ef`; two buildings, four 8,760-hour chronological weather-year blocks (Year 0 development; Years 1, 2, 3 held out).

## Gate checks

- Runs checked: **108** (9 error/delay scenarios x 4 years x 3 policies).
- All energy balances close: **True**; maximum residual **2.842e-14**.
- Comfort-bound violations: **0**; clipped actions: **0**.
- Held-out evaluation years: **[1, 2, 3]**; distinct year blocks: **True**.

## Primary scenario (error scale 1.0, delay 0 hours)

| Policy | Peak kW (mean) | Peak by held-out year | Cost EUR (mean) | Cost by year | Discomfort fraction (mean) | Hours > 120 kW (mean) |
|---|---:|---|---:|---|---:|---:|
| local | 193.61 | Y1: 189.1, Y2: 209.4, Y3: 182.3 | 79116.0 | 78368, 84037, 74943 | 0.000000 | 985.0 |
| rule | 227.37 | Y1: 228.1, Y2: 233.6, Y3: 220.4 | 79171.4 | 78310, 84919, 74284 | 0.000000 | 1237.3 |
| mpc | 180.88 | Y1: 178.4, Y2: 194.4, Y3: 169.9 | 76878.4 | 75978, 82067, 72590 | 0.003201 | 553.3 |

### Paired differences on held-out years (left minus right)

| Pair | Metric | Mean difference | Year 1 | Year 2 | Year 3 |
|---|---|---:|---:|---:|---:|
| mpc_minus_local | peak_kw | -12.722214 | -10.719491 | -14.979407 | -12.467744 |
| mpc_minus_local | energy_cost_eur | -2237.569946 | -2390.279269 | -1970.254807 | -2352.175763 |
| mpc_minus_local | discomfort_fraction | +0.003201 | +0.002317 | +0.006563 | +0.000723 |
| rule_minus_local | peak_kw | +33.765219 | +38.974870 | +24.214291 | +38.106495 |
| rule_minus_local | energy_cost_eur | +55.398487 | -57.590659 | +882.038016 | -658.251895 |
| rule_minus_local | discomfort_fraction | +0.000000 | +0.000000 | +0.000000 | +0.000000 |
| mpc_minus_rule | peak_kw | -46.487433 | -49.694362 | -39.193698 | -50.574239 |
| mpc_minus_rule | energy_cost_eur | -2292.968433 | -2332.688609 | -2852.292822 | -1693.923867 |
| mpc_minus_rule | discomfort_fraction | +0.003201 | +0.002317 | +0.006563 | +0.000723 |

## Forecast-error and message-delay stress matrix

| Scenario | Role | MPC peak | Local peak | MPC-Local peak | MPC cost | Local cost | MPC discomfort | Years MPC peak > local |
|---|---|---:|---:|---:|---:|---:|---:|---|
| error0.0-delay00 | stress | 174.3 | 193.6 | -19.3 | 76542 | 79116 | 0.005100 | none |
| error0.0-delay06 | stress | 200.0 | 193.6 | +6.4 | 79738 | 79116 | 0.003840 | [1, 2, 3] |
| error0.0-delay12 | stress | 188.8 | 193.6 | -4.8 | 82160 | 79116 | 0.017586 | none |
| error1.0-delay00 | primary | 180.9 | 193.6 | -12.7 | 76878 | 79116 | 0.003201 | none |
| error1.0-delay06 | stress | 207.6 | 193.6 | +14.0 | 78425 | 79116 | 0.000018 | [1, 2, 3] |
| error1.0-delay12 | stress | 188.8 | 193.6 | -4.8 | 81729 | 79116 | 0.011927 | none |
| error2.0-delay00 | stress | 210.2 | 193.6 | +16.6 | 77526 | 79116 | 0.003501 | [1, 2, 3] |
| error2.0-delay06 | stress | 196.7 | 193.6 | +3.1 | 77954 | 79116 | 0.000010 | [1, 2, 3] |
| error2.0-delay12 | stress | 196.6 | 193.6 | +3.0 | 81193 | 79116 | 0.006425 | [3] |

## Interpretation boundary

Cooling comfort here means serving at least 95% of baseline cooling thermal demand each hour; it is not a physical
indoor-temperature simulation. The forecast error uses the pinned CityLearn raw temperature-prediction field;
message delay holds a stale anchor-hour forecast (persistence). The three held-out years are deterministic weather
blocks, not independent population samples. Findings are exploratory and make no district or deployment claim.
