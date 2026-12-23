# Reproducibility

## Environment and commands

Use Python 3.14 or 3.15 from the repository root and run the checks under both interpreters:

```sh
PYTHON=python3.15 sh run.sh check
PYTHON=python3.14 sh run.sh check
PYTHON=python3.15 sh run.sh verify
PYTHON=python3.15 sh run.sh evidence
```

`sh run.sh check` runs the 28 pilot unit tests and the publication metadata checks.
`sh run.sh verify` verifies the evidence manifest and deterministically replays all six evidence
files in a temporary directory, requiring byte-for-byte equality. `sh run.sh evidence` performs
fast committed-evidence and data-source digest verification without rewriting evidence. The
manuscript build is invoked as `sh run.sh paper` with `TEMPLATE_ROOT` pointing at the pinned
Template checkout whose Git tree is `30248e8722ff73227b3c090829a57e913ef517f6`; the wrapper checks
the renderer tree, verifies evidence, regenerates `data/measurements.json` and figures, runs the
Template render and validation stages, and writes the offline edition and receipt.

## Evidence file map

| File | Role | Scope |
|---|---|---|
| `data/source.json` | CityLearn source manifest with URLs, tag, commit and raw file SHA-256 digests | Pinned CityLearn `v3.8.4` challenge-2021 files |
| `evidence/protocol.json` | Data, tariff, model, forecast, policy and gate definitions | Fixed study protocol |
| `evidence/energy-balance-checks.json` | Per-run balance residuals, comfort and clipping checks | 108 deterministic runs |
| `evidence/world-results.json` | Full policy-year outcomes | 108 deterministic runs |
| `evidence/analysis.json` | Primary and stress summaries, pairwise contrasts, gate checks | All reported results |
| `evidence/sample-traces.json` | 24-hour documentation traces for three policies | One primary day in one held-out year |
| `evidence/report.md` | Human-readable generated tables and interpretation boundary | Supporting summary |
| `evidence/manifest.json` | SHA-256 digests of evidence and study code files | Committed evidence identity |

: Evidence map from reported claims to local records and scope. {#tbl:evidence-map}

The local pilot receipt is `verification.json` (schema `gnn-research-study-verification/v1`), with
its original test log, study log, replay log and test index under `verification/`. The paper
receipt is `paper/receipt.json`; it records page count, figure count, offline HTML digest, PDF
digest, source revision, release status and evidence manifest digest. The tracked manuscript
artifacts are `paper/gnn-domain-community-energy.pdf` and `.html`.

## Claims, data attribution and boundaries

The raw CityLearn files are preserved byte-for-byte under `data/citylearn_v3.8.4_challenge_2021/`
with the MIT license and source digests. Every numerical statement in the manuscript traces to
`data/measurements.json`, which is generated deterministically by `scripts/register.py` from the
committed evidence files; the Template evidence registry validates strict numeric claims and
figure references against these records. `docs/claims.md` summarizes the claim-to-evidence map.
Software and data provenance follow citation and FAIR-data practice [@smith2016software;
@wilkinson2016fair].

This is a public research preprint: the version DOI is
[10.5281/zenodo.25580517](https://doi.org/10.5281/zenodo.25580517), the concept DOI is
[10.5281/zenodo.25579646](https://doi.org/10.5281/zenodo.25579646), the source release is
[v2026.12.23.2](https://github.com/ActiveInferenceInstitute/gnn-domain-community-energy/releases/tag/v2026.12.23.2),
and no peer review is implied. The historical local pilot receipt in `verification.json` records the
pilot state before publication preparation; the current repository receipt is regenerated from
the same committed evidence and code during the manuscript build. All findings remain bounded by
the synthetic two-building scenario, fixed tariff, discrete battery model, cooling-service
comfort definition and deterministic held-out weather blocks described in
the review and promotion-gate disposition in `docs/review.md`.
