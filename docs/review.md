# Protocol, review and promotion-gate disposition

## Question and first slice

“When do cooperating buildings create a new peak?” This pilot clears the
local promotion gate for Study 12 so Study 30 (“The city as coupled
infrastructure”) is no longer blocked by an absent community-energy component:
energy balance closes, a comfort bound is enforced, and year-disjoint weather
blocks replay under a shared forecast boundary.

## Fixed choices

- **Data:** CityLearn `v3.8.4` (commit
  `46af9a2979ce4b5216cd19f71d290eb07456c6ef`), `citylearn_challenge_2021`
  `weather.csv`, `Building_1.csv`, `Building_2.csv`, `schema.json`, `LICENSE`.
  Four chronological 8,760-hour year blocks; Year 0 development only, Years
  1–3 held out. Raw-file digests and normalized year-block hashes are pinned.
- **Electric model:** CityLearn Carnot heat-pump COP and PV per-kW formula;
  non-shiftable + DHW + heating electric base; schema batteries 140 kWh/75 kW
  and 80 kWh/40 kW with round-trip 0.9 (one-way factor sqrt(0.9)); five
  grid-aligned battery levels per building.
- **Tariff:** fixed 24-hour schedule: 0.10 EUR/kWh hours 0–6 and 22–23;
  0.18 hours 7–16; 0.30 hours 17–21.
- **Feeder stress:** 120 kW; peak penalty 6 EUR/kW-hour in the controller
  objective; comfort weight 1.5 EUR/kWh thermal; max 5% hourly cooling
  curtailment with levels 0 / 2.5% / 5%; 24-hour horizon, zero terminal value.
- **Forecast error / delay:** shared feed derived from CityLearn raw
  temperature-prediction error (clipped relative error × scale 0/1/2). Delay
  0 uses the target-hour forecast; delay 6/12 holds the anchor hour value
  (persistence) across the horizon. Nine scenarios × four years × three
  policies = 108 runs.
- **Comfort constraint:** at least 95% of baseline cooling thermal demand must
  be served every hour; annual discomfort fraction is unserved cooling thermal
  divided by baseline cooling thermal demand. This is a service constraint, not
  an indoor-temperature comfort model.
- **Unit and inference:** weather-year block is the independent unit; the
  three held-out years are deterministic and small (n=3), so results are
  descriptive, not a population estimate.

## Findings

1. **Primary scenario (error 1.0, delay 0):** local mean peak 193.6 kW, cost
   79,116 EUR; rule 227.4 kW, 79,171 EUR; MPC 180.9 kW, 76,878 EUR. MPC lowers
   peak in all three held-out years (Y1 −10.7, Y2 −15.0, Y3 −12.5 kW) and lowers
   cost (−2,390 / −1,970 / −2,352 EUR) while curtailment remains 0.23% / 0.66%
   / 0.07% of annual cooling thermal demand. Rule-based demand response
   increases peak relative to local in this design.
2. **Energy/comfort gate:** all 108 runs close energy balance with maximum
   residual 2.84e-14, zero comfort-bound violations and zero clipped actions.
3. **Reverse peak ranking under stress:** with error 1.0 and delay 6 h, MPC
   peak is 207.6 vs local 193.6 kW (+14.0 mean; higher in all three held-out
   years). With error scale 2 and delay 0, MPC is 210.2 vs 193.6 (+16.6). With
   perfect forecast but delay 6 h, MPC is 200.0 vs 193.6 (+6.4). Thus better
   local information or coordination does not guarantee lower coincident peak;
   stale shared signals can raise it, matching the release-boundary target.
4. **Discharge spill:** MPC reports about 7.5–8.0 MWh/year battery discharge
   spill from discrete-level/curtailment mismatch; it can only raise cost, not
   reduce it, and is reported separately rather than hidden. It is a modeling
   inefficiency of the pilot controller, not a balance violation.

## Promotion gate disposition

**Locally satisfied:** energy balance, comfort constraint, year-disjoint
splits and equal forecast inputs for coordinating controllers replay under
tests and deterministic evidence replay. All controllers have identical
battery and cooling-service feasible bounds; local action is independent of
shared forecast by design.

**Remains out of scope:** district-scale claims, independent physical building
validation, real smart-meter/weather datasets, realistic indoor thermal
dynamics, other tariffs/battery models, and Study 30 coupled replay. Study 30
still requires its own co-simulation gate; this pilot only supplies a local
Study 12 component candidate.

## Limitations

- One CityLearn 2021 two-building scenario and three held-out deterministic
  weather years; no population inference.
- Cooling comfort is a service-delivery bound, not indoor temperature.
- Fixed synthetic tariff, discrete battery levels and controller parameters
  are exploratory choices, not fitted from empirical cost data.
- Forecast delay is a persistence proxy for message staleness, not a network
  protocol simulation.
- No remote, public, merged or archival action; `outputs/Program/Research.json`
  and all earlier receipts are unchanged.
