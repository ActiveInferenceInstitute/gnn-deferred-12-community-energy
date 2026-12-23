"""Reproducible exploratory pilot for Study 12 (community energy).

Run from the study directory:
    PYTHONPATH=. python3.13 -m energy_study.study run --out evidence
    PYTHONPATH=. python3.13 -m energy_study.study verify
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

from .config import (
    COMFORT_WEIGHT_EUR_PER_KWH_THERMAL,
    CURTAIL_LEVELS,
    DELAY_HOURS,
    DEVELOPMENT_YEAR,
    ERROR_SCALES,
    EVAL_YEARS,
    FEEDER_LIMIT_KW,
    HORIZON_HOURS,
    MAX_COOLING_CURTAIL,
    PEAK_PENALTY_EUR_PER_KW_HOUR,
    POLICIES,
    PRIMARY_DELAY_HOURS,
    PRIMARY_ERROR_SCALE,
    PRIMARY_SCENARIO,
    PRICE_SCHEDULE,
    TERMINAL_VALUE_EUR_PER_KWH,
    YEARS,
    all_scenarios,
)
from .data import (
    DATA_DIR,
    MANIFEST_PATH,
    ROOT,
    BuildingSpec,
    ScenarioData,
    YearData,
    load_scenario,
    raw_manifest_receipt,
    sha256_file,
)
from .model import (
    Forecast,
    battery_transitions,
    clamp_battery_action,
    energy_account,
    energy_balance_residual,
    make_forecast,
    next_soc,
)
from .policy import CurrentState, local_action, mpc_plan, rule_action

EVIDENCE_DIR = ROOT / "evidence"

ANNUAL_METRICS = (
    "peak_kw",
    "energy_cost_eur",
    "discomfort_fraction",
    "hours_above_feeder_limit",
    "peak_exceedance_kw",
    "grid_import_kwh",
    "pv_spilled_kwh",
    "discharge_spilled_kwh",
    "battery_throughput_kwh",
    "cooling_curtailed_thermal_kwh",
    "total_cooling_thermal_kwh",
    "max_balance_error",
    "clipped_actions",
)


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(value))


def validate_curtailment(value: float) -> float:
    if not (0.0 <= value <= MAX_COOLING_CURTAIL + 1e-9):
        raise ValueError(f"Cooling comfort bound violated: {value}")
    return value


def simulate_year(
    scenario: ScenarioData,
    year_index: int,
    policy: str,
    error_scale: float,
    delay_hours: int,
    trace_day: int | None = None,
) -> dict[str, Any]:
    """Run one 8,760-hour year with full accounting and policy boundary."""
    if policy not in POLICIES:
        raise ValueError(f"Unknown policy {policy}")
    year_state: YearData = scenario.years[year_index]
    specs = scenario.specs
    names = tuple(sorted(specs))
    if len(names) != 2:
        raise ValueError("Pilot expects two buildings")
    first, second = names
    soc = {name: 0.0 for name in names}
    plan_bus: list[tuple[float, float]] | None = None
    plan_curtail: list[tuple[float, float]] | None = None

    peak = 0.0
    peak_hour = 0
    cost = 0.0
    grid_total = 0.0
    pv_spilled = 0.0
    discharge_spilled = 0.0
    battery_throughput = 0.0
    unserved_thermal = 0.0
    total_cooling_thermal = 0.0
    max_balance_error = 0.0
    clipped_actions = 0
    hours_above = 0
    comfort_violations = 0
    trace: list[dict[str, Any]] = []

    for t in range(len(year_state.hours)):
        price = PRICE_SCHEDULE[year_state.hours[t]]
        current = {
            name: CurrentState(
                base_e=year_state.base_e[name][t],
                cool_e=year_state.cool_e[name][t],
                cool_th=year_state.cool_th[name][t],
                pv_e=year_state.pv_e[name][t],
                soc_kwh=soc[name],
            )
            for name in names
        }
        if policy == "local":
            requested = {
                name: local_action(specs[name], current[name], price) for name in names
            }
            curtails = {name: 0.0 for name in names}
        elif policy == "rule":
            horizon = min(HORIZON_HOURS, len(year_state.hours) - t)
            forecast = make_forecast(year_state, t, horizon, error_scale, delay_hours)
            requested = {
                name: rule_action(specs[name], current[name], forecast, price)
                for name in names
            }
            curtails = {name: 0.0 for name in names}
        else:
            if t % HORIZON_HOURS == 0:
                horizon = min(HORIZON_HOURS, len(year_state.hours) - t)
                forecast = make_forecast(year_state, t, horizon, error_scale, delay_hours)
                plan_bus, plan_curtail = mpc_plan(specs, soc, forecast)
            if plan_bus is None or plan_curtail is None:
                raise AssertionError("MPC plan missing")
            k = t % HORIZON_HOURS
            requested = {first: plan_bus[k][0], second: plan_bus[k][1]}
            curtails = {first: plan_curtail[k][0], second: plan_curtail[k][1]}

        grids: list[float] = []
        trace_buildings: dict[str, dict[str, Any]] = {}
        for name in names:
            curtail_value = curtails[name]
            try:
                validate_curtailment(curtail_value)
            except ValueError:
                comfort_violations += 1
                raise
            actual_u, clipped = clamp_battery_action(
                specs[name], soc[name], requested[name]
            )
            clipped_actions += int(clipped)
            base = current[name].base_e
            cool_served_e = current[name].cool_e * (1.0 - curtail_value)
            cool_th_served = current[name].cool_th * (1.0 - curtail_value)
            unserved = current[name].cool_th * curtail_value
            grid, pv_used, discharge_used, spill_dis, charge_bus = energy_account(
                base, cool_served_e, current[name].pv_e, actual_u
            )
            residual = energy_balance_residual(
                base,
                cool_served_e,
                current[name].pv_e,
                actual_u,
                grid,
                pv_used,
                discharge_used,
            )
            if not math.isfinite(residual) or residual > 1e-7:
                raise AssertionError(f"Energy balance failed: {residual}")
            max_balance_error = max(max_balance_error, residual)
            old_soc = soc[name]
            soc[name] = next_soc(specs[name], old_soc, actual_u)
            grids.append(grid)
            pv_spilled += current[name].pv_e - pv_used
            discharge_spilled += spill_dis
            battery_throughput += abs(actual_u)
            unserved_thermal += unserved
            total_cooling_thermal += current[name].cool_th
            cost += price * grid
            grid_total += grid
            if trace_day is not None and trace_day * 24 <= t < (trace_day + 1) * 24:
                trace_buildings[name] = {
                    "base_e_kwh": round(base, 6),
                    "cool_e_baseline_kwh": round(current[name].cool_e, 6),
                    "cool_e_served_kwh": round(cool_served_e, 6),
                    "cool_th_baseline_kwh": round(current[name].cool_th, 6),
                    "cool_th_served_kwh": round(cool_th_served, 6),
                    "pv_e_kwh": round(current[name].pv_e, 6),
                    "curtail_fraction": curtail_value,
                    "requested_bus_kwh": round(requested[name], 6),
                    "battery_bus_kwh": round(actual_u, 6),
                    "charge_bus_kwh": round(charge_bus, 6),
                    "grid_import_kwh": round(grid, 6),
                    "pv_used_kwh": round(pv_used, 6),
                    "pv_spilled_kwh": round(current[name].pv_e - pv_used, 6),
                    "discharge_used_kwh": round(discharge_used, 6),
                    "discharge_spilled_kwh": round(spill_dis, 6),
                    "balance_residual": residual,
                    "soc_start_kwh": round(old_soc, 6),
                    "soc_end_kwh": round(soc[name], 6),
                }
        community = grids[0] + grids[1]
        if community > peak:
            peak = community
            peak_hour = t
        if community > FEEDER_LIMIT_KW:
            hours_above += 1
        if trace_day is not None and trace_day * 24 <= t < (trace_day + 1) * 24:
            trace.append(
                {
                    "hour_index": t,
                    "hour_of_day": year_state.hours[t],
                    "price_eur_per_kwh": price,
                    "community_grid_import_kwh": round(community, 6),
                    "feeder_limit_kw": FEEDER_LIMIT_KW,
                    "buildings": trace_buildings,
                }
            )

    result = {
        "peak_kw": peak,
        "energy_cost_eur": cost,
        "discomfort_fraction": unserved_thermal / total_cooling_thermal,
        "hours_above_feeder_limit": hours_above,
        "peak_exceedance_kw": max(0.0, peak - FEEDER_LIMIT_KW),
        "grid_import_kwh": grid_total,
        "pv_spilled_kwh": pv_spilled,
        "discharge_spilled_kwh": discharge_spilled,
        "battery_throughput_kwh": battery_throughput,
        "cooling_curtailed_thermal_kwh": unserved_thermal,
        "total_cooling_thermal_kwh": total_cooling_thermal,
        "max_balance_error": max_balance_error,
        "clipped_actions": clipped_actions,
        "comfort_violations": comfort_violations,
        "energy_balance_ok": max_balance_error < 1e-8,
        "final_soc_kwh": {name: soc[name] for name in names},
        "peak_hour_index": peak_hour,
    }
    if trace_day is not None:
        result["trace"] = trace
    return result


def year_block_hash(year: YearData) -> str:
    payload = {
        "index": year.index,
        "hours": list(year.hours),
        "outdoor_temperature": list(year.outdoor_temperature),
        "relative_forecast_error": list(year.relative_forecast_error),
        "base_e": {k: list(v) for k, v in year.base_e.items()},
        "cool_e": {k: list(v) for k, v in year.cool_e.items()},
        "cool_th": {k: list(v) for k, v in year.cool_th.items()},
        "pv_e": {k: list(v) for k, v in year.pv_e.items()},
    }
    return hashlib.sha256(json_bytes(payload)).hexdigest()


def collect_protocol(scenario: ScenarioData) -> dict[str, Any]:
    raw = raw_manifest_receipt()
    block_hashes = [year_block_hash(year) for year in scenario.years]
    if len(set(block_hashes)) != YEARS:
        raise ValueError("Weather year blocks are not distinct")
    specs = {
        name: {
            "battery_capacity_kwh": spec.battery_capacity_kwh,
            "battery_power_kw": spec.battery_power_kw,
            "round_trip_efficiency": spec.round_trip_efficiency,
            "eta_one_way": spec.eta,
            "battery_levels": spec.levels,
            "battery_step_kwh": spec.step_kwh,
            "pv_nominal_kw": spec.pv_nominal_kw,
            "cooling_efficiency": spec.cooling_efficiency,
            "cooling_target_c": spec.cooling_target_c,
            "heating_efficiency": spec.heating_efficiency,
            "heating_target_c": spec.heating_target_c,
            "dhw_efficiency": spec.dhw_efficiency,
        }
        for name, spec in sorted(scenario.specs.items())
    }
    return {
        "schema": "community-energy-pilot-protocol/v1",
        "study": "GNN Research Study 12: Community energy and flexible demand",
        "date": "2026-12-22",
        "release_boundary": "Local exploratory stress test only. No remote writes, publication, merge or deposit. Synthetic missingness not claimed as empirical district result.",
        "data": {
            **raw,
            "year_blocks": [
                {
                    "year_index": index,
                    "development": index == DEVELOPMENT_YEAR,
                    "held_out": index in EVAL_YEARS,
                    "hours": len(scenario.years[index].hours),
                    "sha256_normalized_year_block": block_hashes[index],
                }
                for index in range(YEARS)
            ],
        },
        "units": {
            "time": "one hour per step (kWh = average kW over one hour)",
            "energy": "kWh",
            "power": "kW",
            "money": "EUR",
            "thermal": "kWh thermal",
        },
        "tariff_schedule_eur_per_kwh": list(PRICE_SCHEDULE),
        "controller_constants": {
            "feeder_limit_kw": FEEDER_LIMIT_KW,
            "peak_penalty_eur_per_kw_hour": PEAK_PENALTY_EUR_PER_KW_HOUR,
            "comfort_weight_eur_per_kwh_thermal": COMFORT_WEIGHT_EUR_PER_KWH_THERMAL,
            "max_cooling_curtail_per_hour": MAX_COOLING_CURTAIL,
            "curtail_levels": list(CURTAIL_LEVELS),
            "horizon_hours": HORIZON_HOURS,
            "terminal_value_eur_per_kwh": TERMINAL_VALUE_EUR_PER_KWH,
        },
        "year_split": {
            "development_years": [DEVELOPMENT_YEAR],
            "held_out_evaluation_years": list(EVAL_YEARS),
            "note": "Distinct chronological 8,760-hour blocks from the pinned CityLearn challenge_2021 files; Year 0 is development, Years 1-3 are held out.",
        },
        "scenarios": [
            {
                "error_scale": error,
                "delay_hours": delay,
                "label": label,
                "role": role,
                "primary": label == PRIMARY_SCENARIO,
            }
            for error, delay, label, role in all_scenarios()
        ],
        "policies": {
            "local": "each building uses own current net load/PV/SoC and current tariff only",
            "rule": "per-building threshold battery response to current tariff and common horizon forecast (feeder-limit peak signal)",
            "mpc": "central 24-hour joint battery dynamic program on common forecast, followed by hourly bounded cooling-service curtailment enumeration",
        },
        "forecast_model": {
            "source": "CityLearn outdoor_dry_bulb_temperature_predicted_1 minus outdoor_dry_bulb_temperature",
            "relative_error": "clip((temp_pred_1 - temp_true)/10, -0.5, 0.5)",
            "error_scale": "0 = perfect forecast; 1 = raw CityLearn prediction error; 2 = amplified",
            "delay": "delay 0 uses target-hour forecast; delay d>0 holds a stale anchor value from t-d (persistence) across the horizon",
            "shared": "all coordinating controllers receive the same forecast object for the same scenario/time",
        },
        "energy_model": {
            "base_electric": "non_shiftable_load + dhw_demand/dhw_efficiency + heating_demand/heating_COP",
            "cooling_electric": "cooling_demand / CityLearn Carnot cooling COP (efficiency*(target+273.15)/(outdoor-target), capped [0,20])",
            "pv": "nominal_power * solar_generation_W_per_kW / 1000",
            "battery": "grid-aligned five levels per building; charge bus -> stored * eta; discharge stored / eta -> bus; eta=sqrt(0.9)",
            "cooling_comfort": "at least 95% of baseline cooling thermal demand served in every hour; discomfort_fraction is annual unserved thermal share",
            "evaluator": "runner/evaluator alone reads full demand and weather; policies receive only current local state / common forecast",
        },
        "limitations": [
            "One CityLearn 2021 two-building scenario; district generalization untested.",
            "Cooling-service comfort replaces indoor thermal temperature dynamics; not a physical temperature claim.",
            "Battery discrete grid and fixed tariff are pilot modeling choices.",
            "No learned policy training; three held-out years are deterministic weather blocks, not population samples.",
        ],
    }


def run_experiment(scenario: ScenarioData) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    for error_scale, delay_hours, label, role in all_scenarios():
        for year_index in range(YEARS):
            split = "development" if year_index == DEVELOPMENT_YEAR else "held_out"
            for policy in POLICIES:
                result = simulate_year(scenario, year_index, policy, error_scale, delay_hours)
                row = {
                    "scenario": label,
                    "role": role,
                    "error_scale": error_scale,
                    "delay_hours": delay_hours,
                    "year_index": year_index,
                    "split": split,
                    "policy": policy,
                }
                for metric in ANNUAL_METRICS:
                    row[metric] = result[metric]
                row["peak_hour_index"] = result["peak_hour_index"]
                row["final_soc_kwh"] = result["final_soc_kwh"]
                rows.append(row)
                checks.append(
                    {
                        "scenario": label,
                        "year_index": year_index,
                        "split": split,
                        "policy": policy,
                        "energy_balance_ok": result["energy_balance_ok"],
                        "max_balance_error": result["max_balance_error"],
                        "comfort_violations": result["comfort_violations"],
                        "clipped_actions": result["clipped_actions"],
                        "final_soc_kwh": result["final_soc_kwh"],
                    }
                )
    return rows, checks


def round_metric(value: float | int | None, digits: int = 9) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    return round(float(value), digits)


def summarize(rows: list[dict[str, Any]], checks: list[dict[str, Any]]) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    metric_names = (
        "peak_kw",
        "energy_cost_eur",
        "discomfort_fraction",
        "hours_above_feeder_limit",
        "peak_exceedance_kw",
        "grid_import_kwh",
        "pv_spilled_kwh",
        "discharge_spilled_kwh",
        "battery_throughput_kwh",
    )
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_scenario[row["scenario"]].append(row)
    scenarios = {(s["label"], s["role"], s["error_scale"], s["delay_hours"]) for s in collect_scenarios()}
    for label, role, error_scale, delay_hours in sorted(scenarios, key=lambda x: (x[2], x[3])):
        data = by_scenario[label]
        per_policy: dict[str, Any] = {}
        per_year_metrics: dict[str, dict[str, dict[int, dict[str, Any]]]] = {}
        for policy in POLICIES:
            policy_rows = [row for row in data if row["policy"] == policy]
            heldout = [row for row in policy_rows if row["split"] == "held_out"]
            if sorted(row["year_index"] for row in heldout) != list(EVAL_YEARS):
                raise AssertionError(f"Missing held-out years for {label}/{policy}")
            means = {metric: round_metric(sum(row[metric] for row in heldout) / len(heldout)) for metric in metric_names}
            by_year = {
                year: {metric: round_metric(next(row for row in policy_rows if row["year_index"] == year)[metric]) for metric in metric_names}
                for year in EVAL_YEARS
            }
            per_policy[policy] = {"mean": means, "by_year": by_year}
            per_year_metrics[policy] = by_year
        pairs: dict[str, Any] = {}
        for left, right in (("mpc", "local"), ("rule", "local"), ("mpc", "rule")):
            pair_metrics = {}
            for metric in metric_names:
                year_diffs = {
                    year: round_metric(
                        per_year_metrics[left][year][metric] - per_year_metrics[right][year][metric]
                    )
                    for year in EVAL_YEARS
                }
                diff_mean = round_metric(
                    per_policy[left]["mean"][metric] - per_policy[right]["mean"][metric]
                )
                pair_metrics[metric] = {
                    "mean_difference_left_minus_right": diff_mean,
                    "by_year": year_diffs,
                    "years_left_higher": [year for year in EVAL_YEARS if year_diffs[year] > 1e-9],
                    "years_left_lower": [year for year in EVAL_YEARS if year_diffs[year] < -1e-9],
                }
            pairs[f"{left}_minus_{right}"] = pair_metrics
        mpc_peak_years = pairs["mpc_minus_local"]["peak_kw"]["years_left_higher"]
        mpc_cost_years = pairs["mpc_minus_local"]["energy_cost_eur"]["years_left_higher"]
        settings[label] = {
            "role": role,
            "error_scale": error_scale,
            "delay_hours": delay_hours,
            "policies": per_policy,
            "pairwise": pairs,
            "mpc_peak_higher_than_local_years": mpc_peak_years,
            "mpc_cost_higher_than_local_years": mpc_cost_years,
            "mpc_peak_lower_than_local_years": pairs["mpc_minus_local"]["peak_kw"]["years_left_lower"],
            "mpc_cost_lower_than_local_years": pairs["mpc_minus_local"]["energy_cost_eur"]["years_left_lower"],
        }

    gate = {
        "held_out_years": list(EVAL_YEARS),
        "year_blocks_distinct": True,
        "all_runs_energy_balance_ok": all(item["energy_balance_ok"] for item in checks),
        "max_energy_balance_error": max(item["max_balance_error"] for item in checks),
        "comfort_constraint_violations_total": sum(item["comfort_violations"] for item in checks),
        "clipped_actions_total": sum(item["clipped_actions"] for item in checks),
        "runs_checked": len(checks),
        "pilot_gate_satisfied": (
            all(item["energy_balance_ok"] for item in checks)
            and sum(item["comfort_violations"] for item in checks) == 0
            and len(EVAL_YEARS) == 3
        ),
    }
    return {
        "schema": "community-energy-pilot-analysis/v1",
        "unit_of_analysis": "weather-year block; three held-out deterministic weather years (1-3); Year 0 development only",
        "primary_scenario": PRIMARY_SCENARIO,
        "metric_notes": {
            "peak_kw": "maximum hourly community grid import over the year",
            "energy_cost_eur": "sum of hourly tariff times community grid import",
            "discomfort_fraction": "unserved cooling thermal demand divided by baseline cooling thermal demand",
            "hours_above_feeder_limit": "hours with community grid import above the 120 kW feeder stress level",
            "peak_exceedance_kw": "peak_kw minus 120 kW if positive, else 0",
            "grid_import_kwh": "annual community grid import",
            "pv_spilled_kwh": "PV generation not used locally (curtailed)",
            "discharge_spilled_kwh": "requested battery discharge that had no residual load to serve",
            "battery_throughput_kwh": "sum of absolute hourly battery bus energy",
        },
        "gate_checks": gate,
        "settings": settings,
    }


def collect_scenarios() -> list[dict[str, Any]]:
    return [
        {"label": label, "role": role, "error_scale": error, "delay_hours": delay}
        for error, delay, label, role in all_scenarios()
    ]


def write_report(path: Path, protocol: dict[str, Any], analysis: dict[str, Any]) -> None:
    gate = analysis["gate_checks"]
    lines = [
        "# Community energy and flexible demand pilot",
        "",
        "Local exploratory stress test for GNN Research Study 12 using pinned CityLearn 2021 weather/load/PV/battery data.",
        "No remote write or public release occurred.",
        "",
        f"Data: `{protocol['data']['dataset']}` tag `{protocol['data']['tag']}` at commit `{protocol['data']['commit']}`; "
        f"two buildings, four 8,760-hour chronological weather-year blocks (Year {DEVELOPMENT_YEAR} development; "
        f"Years {', '.join(map(str, EVAL_YEARS))} held out).",
        "",
        "## Gate checks",
        "",
        f"- Runs checked: **{gate['runs_checked']}** (9 error/delay scenarios x 4 years x 3 policies).",
        f"- All energy balances close: **{gate['all_runs_energy_balance_ok']}**; maximum residual **{gate['max_energy_balance_error']:.3e}**.",
        f"- Comfort-bound violations: **{gate['comfort_constraint_violations_total']}**; clipped actions: **{gate['clipped_actions_total']}**.",
        f"- Held-out evaluation years: **{gate['held_out_years']}**; distinct year blocks: **{gate['year_blocks_distinct']}**.",
        "",
        "## Primary scenario (error scale 1.0, delay 0 hours)",
        "",
        "| Policy | Peak kW (mean) | Peak by held-out year | Cost EUR (mean) | Cost by year | Discomfort fraction (mean) | Hours > 120 kW (mean) |",
        "|---|---:|---|---:|---|---:|---:|",
    ]
    primary = analysis["settings"][PRIMARY_SCENARIO]
    for policy in POLICIES:
        record = primary["policies"][policy]
        mean = record["mean"]
        years = record["by_year"]
        lines.append(
            f"| {policy} | {mean['peak_kw']:.2f} | "
            + ", ".join(f"Y{y}: {years[y]['peak_kw']:.1f}" for y in EVAL_YEARS)
            + f" | {mean['energy_cost_eur']:.1f} | "
            + ", ".join(f"{years[y]['energy_cost_eur']:.0f}" for y in EVAL_YEARS)
            + f" | {mean['discomfort_fraction']:.6f} | {mean['hours_above_feeder_limit']:.1f} |"
        )
    lines.extend(
        [
            "",
            "### Paired differences on held-out years (left minus right)",
            "",
            "| Pair | Metric | Mean difference | Year 1 | Year 2 | Year 3 |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for pair in ("mpc_minus_local", "rule_minus_local", "mpc_minus_rule"):
        for metric in ("peak_kw", "energy_cost_eur", "discomfort_fraction"):
            row = primary["pairwise"][pair][metric]
            y = row["by_year"]
            lines.append(
                f"| {pair} | {metric} | {row['mean_difference_left_minus_right']:+.6f} | "
                + " | ".join(f"{y[year]:+.6f}" for year in EVAL_YEARS)
                + " |"
            )
    lines.extend(
        [
            "",
            "## Forecast-error and message-delay stress matrix",
            "",
            "| Scenario | Role | MPC peak | Local peak | MPC-Local peak | MPC cost | Local cost | MPC discomfort | Years MPC peak > local |",
            "|---|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for label in sorted(
        analysis["settings"],
        key=lambda key: (
            analysis["settings"][key]["error_scale"],
            analysis["settings"][key]["delay_hours"],
        ),
    ):
        setting = analysis["settings"][label]
        local = setting["policies"]["local"]["mean"]
        mpc = setting["policies"]["mpc"]["mean"]
        diff = setting["pairwise"]["mpc_minus_local"]["peak_kw"]["mean_difference_left_minus_right"]
        raised = setting["mpc_peak_higher_than_local_years"]
        lines.append(
            f"| {label} | {setting['role']} | {mpc['peak_kw']:.1f} | {local['peak_kw']:.1f} | "
            f"{diff:+.1f} | {mpc['energy_cost_eur']:.0f} | {local['energy_cost_eur']:.0f} | "
            f"{mpc['discomfort_fraction']:.6f} | {raised if raised else 'none'} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation boundary",
            "",
            "Cooling comfort here means serving at least 95% of baseline cooling thermal demand each hour; it is not a physical",
            "indoor-temperature simulation. The forecast error uses the pinned CityLearn raw temperature-prediction field;",
            "message delay holds a stale anchor-hour forecast (persistence). The three held-out years are deterministic weather",
            "blocks, not independent population samples. Findings are exploratory and make no district or deployment claim.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def sample_traces(scenario: ScenarioData) -> dict[str, Any]:
    error_scale = PRIMARY_ERROR_SCALE
    delay_hours = PRIMARY_DELAY_HOURS
    year_index = 2
    day = 217
    output: dict[str, Any] = {
        "schema": "community-energy-sample-traces/v1",
        "scenario": PRIMARY_SCENARIO,
        "year_index": year_index,
        "day_index": day,
        "note": "Full-truth hourly documentation trace for one 24-hour day; policies did not receive future truth outside their forecast.",
        "policies": {},
    }
    for policy in POLICIES:
        result = simulate_year(
            scenario, year_index, policy, error_scale, delay_hours, trace_day=day
        )
        output["policies"][policy] = {
            "metrics": {
                metric: round_metric(result[metric]) for metric in ANNUAL_METRICS
            },
            "trace": result["trace"],
        }
    return output


def generate_all(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=False)
    scenario = load_scenario()
    protocol = collect_protocol(scenario)
    rows, checks = run_experiment(scenario)
    analysis = summarize(rows, checks)
    traces = sample_traces(scenario)
    write_json(out_dir / "protocol.json", protocol)
    write_json(out_dir / "energy-balance-checks.json", checks)
    write_json(out_dir / "world-results.json", rows)
    write_json(out_dir / "analysis.json", analysis)
    write_report(out_dir / "report.md", protocol, analysis)
    write_json(out_dir / "sample-traces.json", traces)
    manifest_files = {}
    for path in sorted(out_dir.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            manifest_files[path.relative_to(out_dir).as_posix()] = {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
    code_files = {
        path.name: sha256_file(path) for path in sorted((ROOT / "energy_study").glob("*.py"))
    }
    manifest = {
        "schema": "community-energy-manifest/v1",
        "created_by": "energy_study.study",
        "data_source_manifest_sha256": sha256_file(MANIFEST_PATH),
        "evidence_files": manifest_files,
        "code_files": code_files,
    }
    write_json(out_dir / "manifest.json", manifest)


def verify_existing() -> dict[str, Any]:
    existing = EVIDENCE_DIR
    if not existing.is_dir():
        raise ValueError("Evidence directory is missing; run the study first")
    protocol = json.loads((existing / "protocol.json").read_text(encoding="utf-8"))
    if protocol["scenarios"] != collect_protocol_scenarios():
        raise ValueError("Stored scenario grid differs from current code")
    manifest = json.loads((existing / "manifest.json").read_text(encoding="utf-8"))
    for relative, expected in manifest["evidence_files"].items():
        if sha256_file(existing / relative) != expected["sha256"]:
            raise ValueError(f"Evidence file changed: {relative}")
    for name, digest in manifest["code_files"].items():
        if sha256_file(ROOT / "energy_study" / name) != digest:
            raise ValueError(f"Code file changed: {name}")
    if sha256_file(MANIFEST_PATH) != manifest["data_source_manifest_sha256"]:
        raise ValueError("Data source manifest changed")
    with tempfile.TemporaryDirectory(prefix="energy-replay-") as folder:
        replay_dir = Path(folder) / "evidence"
        generate_all(replay_dir)
        for relative in (
            "protocol.json",
            "energy-balance-checks.json",
            "world-results.json",
            "analysis.json",
            "report.md",
            "sample-traces.json",
        ):
            if (existing / relative).read_bytes() != (replay_dir / relative).read_bytes():
                raise ValueError(f"Replay mismatch: {relative}")
    return {
        "ok": True,
        "evidence_files_checked": len(manifest["evidence_files"]),
        "replayed_files": 6,
        "manifest_sha256": sha256_file(existing / "manifest.json"),
    }


def collect_protocol_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "error_scale": error,
            "delay_hours": delay,
            "label": label,
            "role": role,
            "primary": label == PRIMARY_SCENARIO,
        }
        for error, delay, label, role in all_scenarios()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="Generate evidence into a new output directory")
    run_parser.add_argument("--out", type=Path, default=EVIDENCE_DIR)
    sub.add_parser("verify", help="Verify hashes and deterministically replay all evidence")
    args = parser.parse_args()
    if args.command == "run":
        target = args.out.resolve()
        if target.exists():
            raise SystemExit(f"Refusing to overwrite existing evidence: {target}")
        generate_all(target)
        print(f"Wrote evidence to {target}")
    else:
        print(json.dumps(verify_existing(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
