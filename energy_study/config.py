"""Fixed protocol constants for the Study 12 exploratory pilot."""

from __future__ import annotations

import math

HOURS_PER_YEAR = 8760
YEARS = 4
DEVELOPMENT_YEAR = 0
EVAL_YEARS = (1, 2, 3)
POLICIES = ("local", "rule", "mpc")

# Fixed time-of-use tariff, EUR/kWh: off-peak nights, shoulder day, evening peak.
PRICE_SCHEDULE = tuple(
    0.10 if hour < 7 or hour >= 22 else (0.30 if 17 <= hour <= 21 else 0.18)
    for hour in range(24)
)

# Community feeder stress level and controller/penalty parameters.
FEEDER_LIMIT_KW = 120.0
PEAK_PENALTY_EUR_PER_KW_HOUR = 6.0
COMFORT_WEIGHT_EUR_PER_KWH_THERMAL = 1.5
MAX_COOLING_CURTAIL = 0.05
CURTAIL_LEVELS = (0.0, 0.025, 0.05)
HORIZON_HOURS = 24
BATTERY_LEVELS = 5
ROUND_TRIP_EFFICIENCY = 0.9
ETA = math.sqrt(ROUND_TRIP_EFFICIENCY)
TERMINAL_VALUE_EUR_PER_KWH = 0.0

ERROR_SCALES = (0.0, 1.0, 2.0)
DELAY_HOURS = (0, 6, 12)
PRIMARY_ERROR_SCALE = 1.0
PRIMARY_DELAY_HOURS = 0


def scenario_label(error_scale: float, delay_hours: int) -> str:
    return f"error{error_scale:.1f}-delay{delay_hours:02d}"


PRIMARY_SCENARIO = scenario_label(PRIMARY_ERROR_SCALE, PRIMARY_DELAY_HOURS)


def all_scenarios() -> list[tuple[float, int, str, str]]:
    rows = []
    for error_scale in ERROR_SCALES:
        for delay in DELAY_HOURS:
            label = scenario_label(error_scale, delay)
            role = "primary" if (error_scale, delay) == (PRIMARY_ERROR_SCALE, PRIMARY_DELAY_HOURS) else "stress"
            rows.append((error_scale, delay, label, role))
    return rows
