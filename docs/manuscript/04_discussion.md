# Discussion

## What the evidence supports

In the primary scenario, a 24-hour joint battery schedule with bounded cooling-service curtailment
reduces mean annual peak demand and energy cost relative to local control over three held-out
weather years, while satisfying every accounting and comfort gate. The result is not a general
endorsement of coordination: the same stress grid shows that a shared forecast with 6 hours of
staleness or amplified error can make coordinated MPC raise the coincident peak above local
control in all three held-out years. Under perfect forecast and zero delay the reduction is
largest, and under amplified error with no delay the peak ranking still reverses, separating the
effects of forecast bias from communication delay.

The mechanism is visible in the controller structure. Local control reacts to its own state and
current tariff; rule-based control reacts to the forecast and feeder signal with a threshold and
raises peak in the primary configuration. MPC optimizes a joint 24-hour trajectory on the common
forecast, so a shared forecast error moves both buildings' plans in the same direction. When the
forecast is stale, the central plan can charge or discharge in anticipation of a load shape that
no longer matches the realized weather, producing simultaneous grid import. This is a coordination
failure rather than an accounting error: all energy balances close and no action is clipped.

## Relation to prior work and program context

The study sits between building-level control, which treats each building's forecast and storage
as separate, and community-level coordination, which introduces shared information and shared
feasibility limits [@citylearn; @activeinferenceenergy]. Our contribution is not a new optimizer;
it is a controlled paired comparison with explicit gates, pinned data and a stress operator that
tests both directions of the coordination claim. This follows simulation-study practice that
reports all runs, includes negative outcomes and defines the unit of analysis before estimation
[@morris2019simulation; @nosek2018preregistration]. It also complements the Active Inference
Institute's broader reproducible research program, whose notation and formal metadata bind the
study record without replacing executable verification [@gnnsoftware; @ontologyvfive;
@fepsoftware].

## Threats to validity and limitations

- **External validity.** One CityLearn 2021 two-building scenario, one fixed tariff and one
  discrete battery model cannot support district-level or deployment claims. Real feeders include
  heterogeneous buildings, network constraints, tariffs and occupant behavior.
- **Construct validity.** Cooling comfort is modeled as a hard hourly service bound (at least 95%
  of baseline cooling thermal demand) rather than indoor temperature dynamics. Discomfort is
  therefore a service shortfall, not a thermal comfort measurement.
- **Forecast and delay model.** Error scales and persistence delays are explicit stress mechanics
  derived from the raw CityLearn temperature-prediction field; they are not calibrated forecast
  distributions or network delays.
- **Statistical scope.** The three held-out years are deterministic weather blocks. Results are
  descriptive paired differences across weather years, not a population estimate with sampling
  uncertainty.
- **Controller scope.** The MPC uses a finite discrete battery representation and a 24-hour
  horizon with zero terminal value. Better continuous optimization, longer horizons or
  terminal-value assumptions could change magnitudes, though the stress reversal arises from
  shared-signal quality rather than numerical tolerance.

## Implications and next tests

For coordinated demand response, the result argues for treating forecast reliability and signal
staleness as explicit operating conditions rather than assumptions. A deployment gate should test
whether coordinated peak remains below local peak under realistic forecast error and
communication delay, and should log shared inputs so that correlated responses can be audited.

Next tests should (1) expand to a multi-building feeder with heterogeneous storage and PV; (2)
compare local, rule, MPC and active-inference controllers under equal forecast and compute
budgets; (3) calibrate forecast error on held-out real weather years; and (4) link the energy
feeder to transit depot charging and other coupled infrastructure in a shared-clock co-simulation.
The coupled-city extension is the natural next step, because the same stale-signal mechanism can
propagate between service and energy systems.

## Conclusion

A deterministic two-building stress test on pinned CityLearn data shows that joint MPC can lower
held-out annual peak demand and energy cost under a raw shared forecast, but that shared forecast
error and delay can reverse the ranking and create a new peak. The release boundary is therefore
not hypothetical: coordinated building control needs explicit forecast-quality and staleness
conditions, paired evaluation and local accounting receipts before district claims are warranted.
