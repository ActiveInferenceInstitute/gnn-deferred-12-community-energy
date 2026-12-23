# Introduction

Distribution feeders are sized for coincident demand, not for the average annual load of a single
building. Behind-the-meter batteries, heat pumps, electric water heating and flexible cooling can
shift individual loads, and a coordinator that observes a common forecast can schedule those
resources jointly. The same coordination introduces a new failure mode: if every building acts on
the same biased or stale forecast, their responses can synchronize and create a peak that
independent local control would not have produced.

This paper asks **when cooperating buildings create a new peak**. The question belongs to the
broader Active Inference Institute GNN program, which develops reproducible paired-world studies
and asks which local signals improve decisions under explicit information and resource bounds.
Here the domain, infrastructure, has a concrete public anchor: the CityLearn environment provides
shared building, weather, tariff and storage schemas for demand-response research [@citylearn],
and recent work formulates active inference for energy control and planning in smart buildings and
communities [@activeinferenceenergy]. The present study does not fit either system to a real
district; it uses pinned CityLearn data to construct a controlled stress test with explicit gates.

**Research questions.** (1) Under a common 24-hour forecast with raw signal error and no delay,
does a joint model-predictive controller reduce held-out annual peak demand and energy cost
relative to local and rule-based controls under identical feasible bounds? (2) Does the ranking
reverse when shared forecasts carry amplified error or stale message delay? (3) Do energy balance,
cooling-service comfort, action feasibility and year-disjoint evaluation hold at every run?

**Contributions.** First, we release a deterministic two-building energy model using pinned
CityLearn `v3.8.4` challenge files, four chronological weather-year blocks and a fixed tariff,
with every energy-balance term recorded per hour. Second, we define a paired three-controller
comparison (local, rule, MPC) in which coordinating policies receive the same forecast object and
all policies share the same discrete battery levels and curtailment bound. Third, we map a
forecast-error by message-delay grid and report a stress setting in which coordination raises the
coincident peak, directly exercising the release boundary. Fourth, we provide a reproducibility
receipt with a deterministic replay of all evidence files, unit tests for accounting and policy
isolation, and a scope boundary that keeps simulated findings separate from district claims.

## Relation to prior work

CityLearn standardizes building energy management scenarios and has become a common interface for
comparing controllers [@citylearn]. Our study uses its raw challenge-2021 weather, load, PV and
schema files as a fixed data substrate, but deliberately strips away reinforcement learning and
online training: all controllers are explicit deterministic rules or a bounded dynamic program.
The active-inference energy literature motivates reasoning about building and community control
under uncertainty [@activeinferenceenergy]; we treat forecast error and staleness as controlled
mechanical perturbations rather than inferred beliefs, which keeps the comparison auditable.

Our design follows simulation-study and preregistration practice: fixed data versions, explicit
estimands, held-out years and all run records retained [@morris2019simulation;
@nosek2018preregistration]. Data provenance and software citation are recorded through the pinned
source manifest and repository revision [@wilkinson2016fair; @smith2016software]. The study is
also registered within the program's GNN and active-inference ontology vocabulary
[@gnnsoftware; @ontologyvfive; @fepsoftware], while the scientific checks remain in executable
Python rather than the notation graph.

## Design at a glance

The study design is summarized in [@fig:design].

| Element | Choice |
|---|---|
| Data | CityLearn `v3.8.4`, `citylearn_challenge_2021`; two buildings, five pinned raw files |
| Unit of evaluation | Weather-year block; Year 0 development, Years 1-3 held out |
| Controllers | `local`, `rule`, `mpc` with identical battery and cooling-service bounds |
| Shared signal | 24-hour forecast with error scale 0 / 1 / 2 and persistence delay 0 / 6 / 12 h |
| Primary outcomes | Mean annual peak kW, energy cost EUR, discomfort fraction, hours above 120 kW |
| Gate checks | Hourly energy balance, 95% hourly cooling-service bound, zero clipped actions |

The remainder of the paper describes the data and model (Section 2), reports the primary and
stress results (Section 3), discusses validity boundaries and next tests (Section 4), and records
the reproduction protocol and claim register (Section 5).
