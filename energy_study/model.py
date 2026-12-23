"""Public forecast, battery transitions and exact energy accounting."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from .config import HOURS_PER_YEAR, PRICE_SCHEDULE
from .data import BuildingSpec, YearData


@dataclass(frozen=True)
class Forecast:
    """Only the forecast fields visible to a policy."""

    horizon: int
    base_e: dict[str, tuple[float, ...]]
    cool_e: dict[str, tuple[float, ...]]
    cool_th: dict[str, tuple[float, ...]]
    pv_e: dict[str, tuple[float, ...]]
    prices: tuple[float, ...]


def make_forecast(
    year: YearData,
    t: int,
    horizon: int,
    error_scale: float,
    delay_hours: int,
) -> Forecast:
    """Shared common forecast with weather-linked error and optional stale feed.

    At delay zero, truth * (1 + scale * clipped temperature-prediction relative
    error) is visible for the horizon. With message delay, the horizon carries
    the stale anchor-hour values instead (persistence from t - delay).
    """
    if horizon < 1 or t < 0 or t + horizon > HOURS_PER_YEAR:
        raise ValueError("Forecast window outside year")
    if error_scale < 0:
        raise ValueError("Negative forecast error scale")
    if delay_hours < 0:
        raise ValueError("Negative delay")
    names = tuple(sorted(year.base_e))
    start = t
    end = t + horizon
    if delay_hours == 0:
        indices = range(start, end)
        fac = [max(0.2, 1.0 + error_scale * year.relative_forecast_error[i]) for i in indices]
        base = {n: tuple(year.base_e[n][i] for i in indices) for n in names}
        cool_e = {
            n: tuple(year.cool_e[n][i] * fac[k] for k, i in enumerate(indices))
            for n in names
        }
        cool_th = {
            n: tuple(year.cool_th[n][i] * fac[k] for k, i in enumerate(indices))
            for n in names
        }
        pv_e = {
            n: tuple(year.pv_e[n][i] * fac[k] for k, i in enumerate(indices))
            for n in names
        }
    else:
        anchor = max(0, t - delay_hours)
        factor = max(0.2, 1.0 + error_scale * year.relative_forecast_error[anchor])
        base = {n: (year.base_e[n][anchor],) * horizon for n in names}
        cool_e = {n: (year.cool_e[n][anchor] * factor,) * horizon for n in names}
        cool_th = {n: (year.cool_th[n][anchor] * factor,) * horizon for n in names}
        pv_e = {n: (year.pv_e[n][anchor] * factor,) * horizon for n in names}
    prices = tuple(PRICE_SCHEDULE[year.hours[i]] for i in range(start, end))
    return Forecast(
        horizon=horizon,
        base_e=base,
        cool_e=cool_e,
        cool_th=cool_th,
        pv_e=pv_e,
        prices=prices,
    )


def energy_account(
    base_e: float,
    cool_e_served: float,
    pv_e: float,
    battery_bus_kwh: float,
) -> tuple[float, float, float, float, float]:
    """Return grid_import, pv_used, discharge_used, discharge_spill, charge_bus.

    Positive battery_bus_kwh draws from the local bus (charging); negative
    injects into the bus (discharging). Energy balance closes exactly:
    charge case: grid + pv_used = base + cool_served + charge_bus;
    discharge case: grid + pv_used + discharge_used = base + cool_served.
    """
    if min(base_e, cool_e_served, pv_e) < -1e-12:
        raise ValueError("Negative load or generation")
    if battery_bus_kwh >= 0.0:
        demand = base_e + cool_e_served + battery_bus_kwh
        pv_used = min(pv_e, demand)
        grid = demand - pv_used
        return max(0.0, grid), max(0.0, pv_used), 0.0, 0.0, battery_bus_kwh
    discharge_requested = -battery_bus_kwh
    pv_used = min(pv_e, base_e + cool_e_served)
    residual = max(0.0, base_e + cool_e_served - pv_used)
    discharge_used = min(discharge_requested, residual)
    return (
        max(0.0, residual - discharge_used),
        max(0.0, pv_used),
        discharge_used,
        discharge_requested - discharge_used,
        0.0,
    )


def clamp_battery_action(spec: BuildingSpec, soc_kwh: float, requested_bus_kwh: float) -> tuple[float, bool]:
    """Clamp a requested bus action to power and state-of-charge bounds."""
    u = max(-spec.battery_power_kw, min(spec.battery_power_kw, requested_bus_kwh))
    if u >= 0.0:
        feasible = (spec.battery_capacity_kwh - soc_kwh) / spec.eta
        clamped = min(u, max(0.0, feasible))
    else:
        feasible = soc_kwh * spec.eta
        clamped = -min(-u, max(0.0, feasible))
    return clamped, abs(clamped - requested_bus_kwh) > 1e-9


def next_soc(spec: BuildingSpec, soc_kwh: float, bus_kwh: float) -> float:
    """Apply one hourly bus action to battery state of charge."""
    if bus_kwh >= 0.0:
        value = soc_kwh + bus_kwh * spec.eta
    else:
        value = soc_kwh + bus_kwh / spec.eta
    if value < -1e-7 or value > spec.battery_capacity_kwh + 1e-7:
        raise ValueError("Battery state out of bounds")
    return min(spec.battery_capacity_kwh, max(0.0, value))


@lru_cache(maxsize=None)
def battery_transitions(capacity_kwh: float, power_kw: float, eta: float, levels: int) -> dict[int, tuple[tuple[int, float], ...]]:
    """Grid-aligned battery transitions: (target_level, bus_kwh)."""
    step = capacity_kwh / (levels - 1)
    transitions: dict[int, tuple[tuple[int, float], ...]] = {}
    for i in range(levels):
        options = []
        for j in range(levels):
            delta_soc = (j - i) * step
            if delta_soc >= 0.0:
                bus = delta_soc / eta
                if bus <= power_kw + 1e-9:
                    options.append((j, bus))
            else:
                bus = delta_soc * eta
                if -bus <= power_kw + 1e-9:
                    options.append((j, bus))
        if not options:
            raise ValueError("No feasible battery transition")
        transitions[i] = tuple(options)
    return transitions


def energy_balance_residual(
    base_e: float,
    cool_e_served: float,
    pv_e: float,
    bus_kwh: float,
    grid: float,
    pv_used: float,
    discharge_used: float,
) -> float:
    if bus_kwh >= 0.0:
        return abs((grid + pv_used) - (base_e + cool_e_served + bus_kwh))
    return abs((grid + pv_used + discharge_used) - (base_e + cool_e_served))
