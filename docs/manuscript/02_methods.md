# Methods

## Data and year-disjoint split

The study pins five raw files from CityLearn `v3.8.4` (`46af9a2979ce4b5216cd19f71d290eb07456c6ef`)
`citylearn_challenge_2021`: `weather.csv`, `Building_1.csv`, `Building_2.csv`, `schema.json` and
the MIT `LICENSE`. Files and SHA-256 digests are recorded in `data/source.json`. The weather
records contain four chronological 8,760-hour year blocks with distinct normalized hashes; Year 0
is used only for development and Years 1-3 are held out for all reported results.

## Energy model and feasibility gates

For each building and hour, non-shiftable load, domestic hot-water electric load and heating
electric load form the base electric demand. Cooling electric demand uses CityLearn's Carnot
cooling coefficient of performance derived from outdoor and target temperatures. Photovoltaic
output follows the per-kW solar profile scaled by 120 kW for Building 1; Building 2 has no PV.
Batteries use five grid-aligned charge levels per building with capacities 140 kWh (75 kW) and
80 kWh (40 kW) and a round-trip efficiency of 0.9. A central battery bus action is clamped to
feasible transitions; every grid import, PV spill, battery spill and charge/discharge term is
tracked by an independent energy-accounting function.

In symbols, at each building-hour the evaluator requires

$$E^{\text{base}} + E^{\text{cool}} + u_{\text{charge}} + E^{\text{spill}} = E^{\text{grid}} + E^{\text{PV}} + u_{\text{discharge}},$$

with lossy one-way efficiency $\eta = \sqrt{0.9}$. Cooling service must meet at least 95% of
baseline cooling thermal demand in each hour (curtailment at most 5%); discomfort is the annual
unserved thermal fraction. A clipped battery action is a gate failure rather than a silent
correction.

## Forecast-error and delay stress mechanics

The shared forecast is derived from CityLearn's raw one-step temperature-prediction field relative
to true outdoor temperature, clipped to a bounded range and scaled by 0 for a perfect forecast,
1 for the raw error or 2 for an amplified error. Delay 0 uses the target-hour forecast; delays of
6 or 12 hours hold an anchor-hour value from the past across the whole horizon. All coordinating
controllers receive the same forecast object for a given scenario and time.

## Controllers and paired comparison

The three controllers share the same feasible battery and cooling-service bounds:

- **Local**: each building uses only its own current net load, PV, state of charge and current
  tariff.
- **Rule**: each building applies a threshold battery response to the current tariff and the
  common horizon forecast, including the 120 kW feeder-limit signal.
- **MPC**: a central 24-hour joint battery dynamic program on the common forecast, followed by
  hourly bounded cooling-service curtailment enumeration.

The scenario grid crosses error scales 0, 1, 2 with delays 0, 6, 12 hours (nine scenarios), four
years and three policies for 108 deterministic runs. The primary scenario is raw error with zero
delay. Outcomes are annual peak grid import, energy cost under the fixed 24-hour tariff,
discomfort fraction and hours above the 120 kW feeder stress level.

## Reproduction and validation pipeline

Evidence generation is deterministic and uses only the Python standard library. The committed
protocol, energy-balance checks, world results, analysis, report and trace files are verified
byte-for-byte by `sh run.sh verify`. The manuscript is built through a pinned Template rendering
checkout: `sh run.sh paper` verifies committed evidence, rebuilds the registered figures and data
summary, renders PDF and self-contained HTML, runs the Template validation checks and emits a
portable offline HTML edition with a page/figure/digest receipt.
