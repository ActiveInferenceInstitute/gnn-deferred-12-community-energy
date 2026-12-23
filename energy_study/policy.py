"""Local, rule-based and finite-horizon coordinated energy policies."""

from __future__ import annotations

from dataclasses import dataclass

from .config import (
    COMFORT_WEIGHT_EUR_PER_KWH_THERMAL,
    CURTAIL_LEVELS,
    FEEDER_LIMIT_KW,
    PEAK_PENALTY_EUR_PER_KW_HOUR,
    TERMINAL_VALUE_EUR_PER_KWH,
)
from .data import BuildingSpec
from .model import Forecast, battery_transitions, energy_account


@dataclass(frozen=True)
class CurrentState:
    base_e: float
    cool_e: float
    cool_th: float
    pv_e: float
    soc_kwh: float


def local_action(spec: BuildingSpec, current: CurrentState, price: float) -> float:
    """Each building acts on its own current state and price only."""
    net = current.base_e + current.cool_e - current.pv_e
    soc = current.soc_kwh
    if current.pv_e > 0.0 and net < 0.0 and soc < spec.battery_capacity_kwh - 1e-9:
        return min(-net, spec.battery_power_kw, (spec.battery_capacity_kwh - soc) / spec.eta)
    if price >= 0.28 and soc > 1e-9 and net > 0.0:
        return -min(spec.battery_power_kw, soc * spec.eta, net)
    if price <= 0.10 and soc < 0.5 * spec.battery_capacity_kwh:
        return min(spec.battery_power_kw, (0.5 * spec.battery_capacity_kwh - soc) / spec.eta)
    return 0.0


def rule_action(
    spec: BuildingSpec,
    current: CurrentState,
    forecast: Forecast,
    price: float,
) -> float:
    """Threshold demand response driven by the common (possibly delayed) forecast."""
    names = tuple(sorted(forecast.base_e))
    community = [
        sum(
            forecast.base_e[name][k]
            + forecast.cool_e[name][k]
            - forecast.pv_e[name][k]
            for name in names
        )
        for k in range(forecast.horizon)
    ]
    forecast_peak = max(community)
    forecast_now = community[0]
    own_net = current.base_e + current.cool_e - current.pv_e
    soc = current.soc_kwh
    if (price >= 0.28 or forecast_peak > FEEDER_LIMIT_KW) and soc > 0.0 and own_net > 0.0:
        return -min(spec.battery_power_kw, soc * spec.eta, own_net)
    if (price <= 0.10 or forecast_now < 0.0) and soc < spec.battery_capacity_kwh - 1e-9:
        return min(spec.battery_power_kw, (spec.battery_capacity_kwh - soc) / spec.eta)
    return 0.0


def mpc_plan(
    specs: dict[str, BuildingSpec],
    socs: dict[str, float],
    forecast: Forecast,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Finite-horizon battery DP plus bounded cooling-service curtailment.

    The DP optimizes the two grid-aligned batteries on the common forecast.
    After the battery plan is fixed, a second per-hour stage enumerates legal
    cooling-service curtailment fractions (never above the 5% hard bound) using
    the declared comfort weight. This is a deterministic controller, not a
    global solution over continuous battery power.
    """
    names = tuple(sorted(specs))
    if len(names) != 2:
        raise ValueError("Pilot expects two buildings")
    first, second = names
    horizon = forecast.horizon
    if horizon < 1:
        raise ValueError("Empty forecast horizon")
    levels = specs[first].levels
    if specs[second].levels != levels:
        raise ValueError("Different battery grids")
    step = {name: specs[name].step_kwh for name in names}
    transitions = {
        name: battery_transitions(
            specs[name].battery_capacity_kwh,
            specs[name].battery_power_kw,
            specs[name].eta,
            specs[name].levels,
        )
        for name in names
    }
    grid_lookup: dict[str, list[list[list[tuple[int, float, float]]]]] = {}
    for name in names:
        base = forecast.base_e[name]
        cool = forecast.cool_e[name]
        pv = forecast.pv_e[name]
        hours_lookup = []
        for k in range(horizon):
            by_level = []
            for i in range(levels):
                opts = []
                for j, bus in transitions[name][i]:
                    grid, _sp, _du, _ds, _cb = energy_account(base[k], cool[k], pv[k], bus)
                    opts.append((j, bus, grid))
                by_level.append(opts)
            hours_lookup.append(by_level)
        grid_lookup[name] = hours_lookup

    # terminal value only if configured; default is zero.
    v_next = [
        -TERMINAL_VALUE_EUR_PER_KWH * (i1 * step[first] + i2 * step[second])
        for i1 in range(levels)
        for i2 in range(levels)
    ]
    policies: list[list[tuple[int, int, float, float] | None]] = [None] * horizon  # type: ignore[list-item]
    for k in range(horizon - 1, -1, -1):
        price = forecast.prices[k]
        g1tab = grid_lookup[first][k]
        g2tab = grid_lookup[second][k]
        v_cur = [0.0] * (levels * levels)
        policy = [None] * (levels * levels)
        for i1 in range(levels):
            for i2 in range(levels):
                best_cost = float("inf")
                best_option = None
                for j1, u1, g1 in g1tab[i1]:
                    for j2, u2, g2 in g2tab[i2]:
                        community = g1 + g2
                        cost = (
                            price * community
                            + PEAK_PENALTY_EUR_PER_KW_HOUR * max(0.0, community - FEEDER_LIMIT_KW)
                            + v_next[j1 * levels + j2]
                        )
                        if cost < best_cost - 1e-12:
                            best_cost = cost
                            best_option = (j1, j2, u1, u2)
                if best_option is None:
                    raise AssertionError("No joint battery action")
                v_cur[i1 * levels + i2] = best_cost
                policy[i1 * levels + i2] = best_option
        v_next = v_cur
        policies[k] = policy

    index = {}
    for name in names:
        level = int(round(socs[name] / step[name]))
        if level < 0 or level >= levels:
            raise ValueError("Starting SoC outside battery range")
        index[name] = level
    i1 = index[first]
    i2 = index[second]
    plan_bus: list[tuple[float, float]] = []
    for k in range(horizon):
        option = policies[k][i1 * levels + i2]
        assert option is not None
        j1, j2, u1, u2 = option
        plan_bus.append((u1, u2))
        i1, i2 = j1, j2

    # Second stage: bounded cooling-service curtailment on forecast stage cost.
    plan_curtail: list[tuple[float, float]] = []
    for k in range(horizon):
        price = forecast.prices[k]
        u1, u2 = plan_bus[k]
        best = None
        for c1 in CURTAIL_LEVELS:
            g1, *_ = energy_account(
                forecast.base_e[first][k],
                forecast.cool_e[first][k] * (1.0 - c1),
                forecast.pv_e[first][k],
                u1,
            )
            for c2 in CURTAIL_LEVELS:
                g2, *_ = energy_account(
                    forecast.base_e[second][k],
                    forecast.cool_e[second][k] * (1.0 - c2),
                    forecast.pv_e[second][k],
                    u2,
                )
                community = g1 + g2
                unserved_thermal = (
                    c1 * forecast.cool_th[first][k] + c2 * forecast.cool_th[second][k]
                )
                stage = (
                    price * community
                    + PEAK_PENALTY_EUR_PER_KW_HOUR * max(0.0, community - FEEDER_LIMIT_KW)
                    + COMFORT_WEIGHT_EUR_PER_KWH_THERMAL * unserved_thermal
                )
                if best is None or stage < best[0] - 1e-12:
                    best = (stage, (c1, c2))
        assert best is not None
        plan_curtail.append(best[1])
    return plan_bus, plan_curtail
