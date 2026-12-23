# Community energy and flexible demand: when do cooperating buildings create a new peak?

[Read the paper](paper/gnn-domain-community-energy.pdf) · [Manuscript source](docs/manuscript/) · [Reproduce the work](docs/release.md) · [Evidence](evidence/) · [Source release v2026.12.23.2](https://github.com/ActiveInferenceInstitute/gnn-domain-community-energy/tree/v2026.12.23.2)

Daniel Ari Friedman · Active Inference Institute · [daniel@activeinference.institute](mailto:daniel@activeinference.institute)

**Preprint** · [DOI 10.5281/zenodo.25580517](https://doi.org/10.5281/zenodo.25580517) · [Concept DOI 10.5281/zenodo.25579646](https://doi.org/10.5281/zenodo.25579646) · [Zenodo record 25580517](https://zenodo.org/records/25580517) · [alphaXiv AI Track discussion](https://www.alphaxiv.org/abs/2612.community-energy-flexible-demand-peaks) · [Source release v2026.12.23.2](https://github.com/ActiveInferenceInstitute/gnn-domain-community-energy/releases/tag/v2026.12.23.2) · [Offline HTML](paper/gnn-domain-community-energy.html) · [Source on main](https://github.com/ActiveInferenceInstitute/gnn-domain-community-energy/tree/main)

**Status: published research preprint; DOI [10.5281/zenodo.25580517](https://doi.org/10.5281/zenodo.25580517) · Source release [v2026.12.23.2](https://github.com/ActiveInferenceInstitute/gnn-domain-community-energy/tree/v2026.12.23.2).** This repository is a publication-ready
manuscript for GNN Research Study 12 of the Active Inference Institute GNN program. It contains the
verified local pilot code, data, evidence, tests, local receipt, a six-chapter manuscript, data-bound
figures and tracked PDF, self-contained HTML and offline receipt.

## Question

When do cooperating buildings create a new peak? Two simulated buildings on a shared `120 kW`
feeder receive a common 24-hour forecast under shared forecast error and message delay. A local
controller, threshold rule and central model-predictive controller (MPC) receive identical
feasible bounds. The primary outcome is mean annual peak demand over three held-out weather years;
cost, cooling-service discomfort and hours above the feeder limit are reported alongside.

## Findings

- Primary scenario (raw forecast error, zero delay): MPC mean peak `180.9 kW` versus `193.6 kW`
  local and `227.4 kW` rule; mean energy cost `76,878 EUR` versus `79,116 EUR` local. MPC lowers
  peak in all three held-out years with `0.32%` mean annual cooling-service curtailment.
- Stress reversal: with error scale `1.0` and `6 h` delay, MPC peak is `+14.0 kW` above local in
  all three held-out years; with error scale `2.0` and zero delay it is `+16.6 kW` above local.
- Gate: all `108` runs close energy balance (maximum residual `2.84e-14`), with `0` comfort-bound
  violations and `0` clipped actions.

## Reproduce

```sh
PYTHON=python3.15 sh run.sh check
PYTHON=python3.14 sh run.sh check
PYTHON=python3.15 sh run.sh verify
PYTHON=python3.15 sh run.sh paper   # requires TEMPLATE_ROOT pinned Template checkout
```

`sh run.sh check` runs the 28 pilot tests plus publication checks. `sh run.sh verify` replays all
six evidence files byte-for-byte. `sh run.sh evidence` verifies committed evidence and data-source
hashes without rewriting evidence. The tracked artifacts are `paper/gnn-domain-community-energy.pdf`,
`paper/gnn-domain-community-energy.html` and `paper/receipt.json`.

## Files

- `data/citylearn_v3.8.4_challenge_2021/` and `data/source.json` — pinned CityLearn inputs and digests.
- `energy_study/` — data loader, energy/forecast model, controllers and study runner.
- `evidence/` — protocol, energy-balance checks, world results, analysis, report and sample traces.
- `docs/manuscript/` — manuscript chapters, plates, bibliography, figures and build notes.
- `docs/review.md` — protocol, review and promotion-gate disposition from the pilot.
- `docs/claims.md` — claim-to-evidence register.
- `verification.json`, `verification/` — historical local pilot receipt and logs.
- `scripts/` — evidence verification, deterministic figure/manuscript registration and paper build.

## Scope and boundary

One CityLearn 2021 two-building scenario with fixed synthetic tariff, discrete battery levels and a
cooling-service comfort bound (at least 95% of baseline cooling thermal demand served hourly). The
three held-out years are deterministic weather blocks, not a population sample. Forecast error and
message delay are explicit stress mechanics, not empirical forecasts. Wider district, deployment,
physical indoor-temperature and empirical smart-meter claims remain out of scope. All data are
MIT-licensed and attributed in `data/source.json`; see `docs/review.md` for limitations.
