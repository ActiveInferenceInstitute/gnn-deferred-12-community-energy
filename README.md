# Deferred Study 12 · Community energy and flexible demand pilot

Local exploratory stress test for **Deferred Study 12** in
`outputs/Program/Deferred.json`. No remote write, publication, merge or
archival deposit occurred.

## What was built

- **Pinned public data:** CityLearn `v3.8.4`
  (`46af9a2979ce4b5216cd19f71d290eb07456c6ef`) `citylearn_challenge_2021`
  `weather.csv`, `Building_1.csv`, `Building_2.csv`, `schema.json` and MIT
  `LICENSE`, byte-preserved under `data/` with URLs and SHA-256 in
  `data/source.json`. The files contain **four chronological 8,760-hour year
  blocks**; Year 0 is development and Years 1–3 are held out.
- **Energy model:** CityLearn Carnot heat-pump COP, non-shiftable + DHW +
  heating base load, PV per-kW profile × 120 kW for Building 1 (Building 2 has
  no PV), and the schema's battery capacities/powers/efficiencies (140 kWh /
  75 kW and 80 kWh / 40 kW; round-trip efficiency 0.9). Hourly grid imports,
  PV spill, battery spill and charging/discharging energy are tracked exactly.
- **Comfort constraint:** at least **95% of baseline cooling thermal demand
  served in every hour** (max 5% curtailment per building-hour). This is a
  cooling-service constraint, not an indoor-temperature simulation.
- **Controllers:** `local` (own current state/tariff only), `rule` (per-building
  threshold response to current tariff and common 24-hour forecast/feeder-limit
  signal), and `mpc` (central 24-hour joint battery dynamic program on the
  common forecast, then hourly bounded cooling-service curtailment enumeration).
- **Forecast/delay stress grid:** shared forecast error from CityLearn's raw
  temperature prediction (`T_pred1 - T_true`) scaled by 0 / 1 / 2, crossed with
  message delay 0 / 6 / 12 hours (stale anchor persistence). All coordinating
  controllers receive the same forecast object. Nine scenarios × four years ×
  three policies = **108 runs**.
- **Sealed boundary:** policy functions receive only current local state or the
  common horizon forecast plus battery specs. Full loads and evaluator accounting
  stay in the runner; tests check policy inputs, forecast fields, determinism,
  hard curtailment bound, battery feasibility and energy-balance closure.

## Gate result

- **Energy balance:** all 108 runs close; maximum residual **2.842e-14**.
- **Comfort bound:** **0** violations.
- **Action feasibility:** **0** clipped actions; battery transitions stay in
  bounds.
- **Year-disjoint split:** four distinct year-block hashes; held-out evaluation
  Years 1, 2, 3 replay deterministically.
- **Local synthetic gate satisfied.** Wider empirical/district claims remain
  deferred.

## Findings (three held-out deterministic weather years, descriptive)

Primary scenario: forecast error scale 1.0, delay 0 hours; means across Years
1–3.

| Policy | Peak kW | Energy cost EUR | Discomfort fraction | Hours > 120 kW |
|---|---:|---:|---:|---:|
| local | 193.61 | 79,116 | 0.000000 | 985 |
| rule | 227.37 | 79,171 | 0.000000 | 1,237 |
| mpc | **180.88** | **76,878** | 0.003201 | 553 |

MPC lowers peak in all three held-out years by 10.7 / 15.0 / 12.5 kW and cost
by about 2,390 / 1,970 / 2,352 EUR, with 0.23% / 0.66% / 0.07% annual cooling
service curtailment. Rule-based demand response raises peak vs local in this
configuration.

**Stress reversal:** several forecast-error / delay scenarios make coordinated
MPC raise peak relative to local across all three held-out years:

- error 1.0, delay 6 h: MPC peak 207.6 vs local 193.6 kW (+14.0)
- error 2.0, delay 0 h: 210.2 vs 193.6 kW (+16.6)
- error 0.0, delay 6 h: 200.0 vs 193.6 kW (+6.4)

This directly exercises the Deferred release boundary: coordination with stale
or badly wrong shared forecasts can create a new peak relative to local
control. Full tables are in `evidence/report.md` and `evidence/analysis.json`.

## Reproduce and verify

Python 3.13, standard library only, from this directory:

```sh
PYTHON=python3.13 sh run.sh check    # 28 tests, ~28 s
PYTHON=python3.13 sh run.sh study    # writes evidence/, ~27 s
PYTHON=python3.13 sh run.sh verify   # checks manifest and replays all 6 evidence files, ~29 s
```

Recorded with Python 3.13.18. Evidence manifest SHA-256:
`41b1a8a34efe304de7264ed583ac59d123c462efbe6c55ddb2d859a7e16cc3e9`.
`verify` replayed all six evidence files byte-for-byte.

Standard local receipt: [verification.json](verification.json)
(`gnn-deferred-study-verification/v1`), test inventory/logs under
[verification/](verification), package checksums in
[SHA256SUMS](SHA256SUMS), builder in `tools/make_receipt.py`.

## Files

- `data/source.json`, `data/citylearn_v3.8.4_challenge_2021/` — pinned raw scenario files and license.
- `energy_study/` — loader, forecast/accounting model, controllers and study runner.
- `tests/` — 28 tests including energy balance, policy boundary, year split and determinism.
- `evidence/protocol.json` — data/tariff/constants/year-split/policy definitions.
- `evidence/energy-balance-checks.json` — per-run balance, comfort and clipping checks.
- `evidence/world-results.json` — all 108 policy-year results.
- `evidence/analysis.json`, `evidence/report.md` — summaries and stress tables.
- `evidence/sample-traces.json` — 24-hour full-truth documentation traces for all three policies on one primary day.
- `evidence/manifest.json` — hashes of data source, code and evidence files.
- `verification.json`, `verification/`, `SHA256SUMS`, `tools/make_receipt.py` — receipt, logs, test index, checksums and builder.
- `docs/review.md` — protocol, limitations and promotion-gate disposition.

## Interpretation boundary

One CityLearn 2021 two-building scenario (fixed tariff, synthetic curtailment
comfort, discrete battery grid, three deterministic held-out weather blocks);
no district or deployment claim. The forecast error and delay are explicit
stress mechanics, not empirical forecasts. CityLearn raw files are MIT-licensed
and attributed in `data/source.json`.
