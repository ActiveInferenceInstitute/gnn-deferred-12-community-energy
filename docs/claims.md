# Evidence and claim provenance

| Claim | Source or executable measurement | Scope |
|---|---|---|
| Primary scenario: MPC reduces mean peak and energy cost versus local over three held-out weather years. | `evidence/analysis.json` (`settings["error1.0-delay00"]`, `policies`, `pairwise`); tests in `tests/test_study.py`. | Deterministic paired simulation on pinned CityLearn two-building data; descriptive over three held-out years. |
| All 108 runs close energy balance with zero comfort violations and zero clipped actions. | `evidence/energy-balance-checks.json`, `evidence/analysis.json` (`gate_checks`), `tests/test_accounting.py`. | Local synthetic energy accounting and cooling-service bound; not a physical indoor-temperature model. |
| Stress forecast error and delay can reverse the peak ranking so coordinated MPC exceeds local peak. | `evidence/analysis.json` (`settings`, `mpc_peak_higher_than_local_years`), `evidence/report.md`, `tests/test_study.py`. | Synthetic forecast-error and persistence-delay mechanics; not empirical forecasts. |
| Year-disjoint weather blocks and four distinct normalized year hashes support held-out evaluation. | `evidence/protocol.json`, `data/source.json`, `tests/test_data.py`. | Pinned CityLearn 2021 challenge files, Years 1-3 held out; no population inference. |

All headline estimates retain the scenario, units, denominator, held-out years and policy definitions
in the manuscript. No claim of district-scale, deployment or real building validation is made.
