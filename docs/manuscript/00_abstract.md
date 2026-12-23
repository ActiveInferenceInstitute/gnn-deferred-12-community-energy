# Abstract

**Context.** Rooftop solar, batteries and flexible cooling loads make buildings individually
responsive, yet a shared feeder couples their decisions. When buildings coordinate through a
common forecast, they may lower a coincident peak or, if the shared signal is stale or wrong,
amplify it. Distinguishing these cases matters for whether coordination deserves trust under
real communication limits.

**Approach.** We build a deterministic paired stress test on two buildings from the pinned
CityLearn `v3.8.4` `citylearn_challenge_2021` scenario, split into four chronological 8,760-hour
weather-year blocks with Year 0 for development and Years 1-3 held out. A local controller, a
threshold rule and a central model-predictive controller (MPC) receive identical battery,
cooling-service and feeder bounds. Coordinating controllers share a 24-hour forecast perturbed by
scaled raw CityLearn temperature-prediction error and by message delay that holds a stale
anchor-hour forecast. Nine scenarios crossed with four years and three policies yield 108 runs.

**Findings.** In the primary setting (raw error, no delay), MPC lowers mean annual peak demand to
`180.9 kW` from `193.6 kW` for local control and `227.4 kW` for the rule, and lowers mean energy
cost to `76,878 EUR` from `79,116 EUR`, while curtailing `0.32%` of annual cooling thermal demand
on average. The ranking reverses under stress: with error scale `1.0` and `6 h` delay, MPC peak is
`+14.0 kW` above local in all three held-out years; with error scale `2.0` and zero delay it is
`+16.6 kW` above local. All 108 runs satisfy hourly energy balance (maximum residual `2.84e-14`),
with zero comfort-bound violations and zero clipped actions.

**Scope.** This is one two-building CityLearn scenario with a fixed synthetic tariff, discrete
battery levels and a cooling-service bound (at least 95% of baseline hourly cooling thermal demand
served), not an indoor-temperature model. The three held-out years are deterministic weather
blocks, not a population sample. Forecast error and delay are explicit stress mechanics, not
empirical forecast performance. No district, deployment or real smart-meter claim is made.

**Outlook.** The result motivates forecast-reliability and staleness gates for coordinated demand
response, paired field tests with independently metered feeders, and multi-building extensions that
separate shared-signal error from physical coupling.

**Keywords:** community energy; demand response; battery storage; model predictive control;
forecast error; paired simulation; reproducibility
