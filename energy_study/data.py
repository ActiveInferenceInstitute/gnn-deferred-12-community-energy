"""Strict loader for the pinned CityLearn 2021 two-building scenario."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import BATTERY_LEVELS, ETA, HOURS_PER_YEAR, ROUND_TRIP_EFFICIENCY, YEARS

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "citylearn_v3.8.4_challenge_2021"
MANIFEST_PATH = ROOT / "data" / "source.json"
BUILDING_NAMES = ("Building_1", "Building_2")
ROWS = HOURS_PER_YEAR * YEARS


@dataclass(frozen=True)
class BuildingSpec:
    name: str
    battery_capacity_kwh: float
    battery_power_kw: float
    round_trip_efficiency: float
    eta: float
    pv_nominal_kw: float
    cooling_efficiency: float
    cooling_target_c: float
    heating_efficiency: float
    heating_target_c: float
    dhw_efficiency: float
    step_kwh: float
    levels: int = BATTERY_LEVELS


@dataclass(frozen=True)
class YearData:
    index: int
    hours: tuple[int, ...]
    outdoor_temperature: tuple[float, ...]
    relative_forecast_error: tuple[float, ...]
    base_e: dict[str, tuple[float, ...]]
    cool_e: dict[str, tuple[float, ...]]
    cool_th: dict[str, tuple[float, ...]]
    pv_e: dict[str, tuple[float, ...]]


@dataclass(frozen=True)
class ScenarioData:
    tag: str
    commit: str
    specs: dict[str, BuildingSpec]
    years: tuple[YearData, ...]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_file_manifest(directory: Path, files: Iterable[dict]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for row in files:
        path = directory / row["file"]
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or indirect raw file: {row['file']}")
        actual = sha256_file(path)
        if actual != row["sha256"]:
            raise ValueError(f"Raw file digest changed: {row['file']}")
        if path.stat().st_size != row["bytes"]:
            raise ValueError(f"Raw file size changed: {row['file']}")
        hashes[row["file"]] = actual
    return hashes


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError(f"Missing header: {path.name}")
        rows = list(reader)
    if len(rows) != ROWS:
        raise ValueError(f"{path.name} has {len(rows)} rows; expected {ROWS}")
    for row in rows:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Malformed row in {path.name}")
    return rows


def cop(outdoor_temperature: float, heating: bool, efficiency: float, target: float) -> float:
    """CityLearn Carnot heat-pump COP, capped in [0, 20] as in energy_model.py."""
    denominator = (target - outdoor_temperature) if heating else (outdoor_temperature - target)
    if denominator == 0.0:
        return 20.0
    value = efficiency * (target + 273.15) / denominator
    return 20.0 if value < 0.0 or value > 20.0 else value


def load_scenario(directory: Path = DATA_DIR, manifest_path: Path = MANIFEST_PATH) -> ScenarioData:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify_file_manifest(directory, manifest["files"])
    schema = json.loads((directory / "schema.json").read_text(encoding="utf-8"))
    if schema.get("seconds_per_time_step") != 3600.0:
        raise ValueError("Expected hourly CityLearn timestep")
    if schema.get("simulation_end_time_step") != ROWS - 1:
        raise ValueError("Unexpected CityLearn simulation length")
    weather = _rows(directory / "weather.csv")
    buildings = {name: _rows(directory / f"{name}.csv") for name in BUILDING_NAMES}
    hours_all = [int(row["hour"]) - 1 for row in buildings["Building_1"]]
    if any(hour < 0 or hour > 23 for hour in hours_all):
        raise ValueError("Invalid hour in Building_1")
    for name in BUILDING_NAMES:
        if [int(row["hour"]) - 1 for row in buildings[name]] != hours_all:
            raise ValueError(f"{name} hour index differs from Building_1")
    for year in range(YEARS):
        block = hours_all[year * HOURS_PER_YEAR:(year + 1) * HOURS_PER_YEAR]
        if block != list(range(24)) * (HOURS_PER_YEAR // 24):
            raise ValueError(f"Year block {year} does not start at midnight")
        if int(buildings["Building_1"][year * HOURS_PER_YEAR]["month"]) != 1 or int(
            buildings["Building_1"][(year + 1) * HOURS_PER_YEAR - 1]["month"]
        ) != 12:
            raise ValueError(f"Year block {year} month boundaries differ")

    specs: dict[str, BuildingSpec] = {}
    flat: dict[str, dict[str, list[float]]] = {}
    for name in BUILDING_NAMES:
        config = schema["buildings"][name]
        cooling = config["cooling_device"]["attributes"]
        heating = config.get("heating_device", {}).get("attributes") or {}
        dhw = config["dhw_device"]["attributes"]
        battery = config["electrical_storage"]["attributes"]
        pv = config.get("pv", {}).get("attributes") or {}
        capacity = float(battery["capacity"])
        specs[name] = BuildingSpec(
            name=name,
            battery_capacity_kwh=capacity,
            battery_power_kw=float(battery["nominal_power"]),
            round_trip_efficiency=float(battery["efficiency"]),
            eta=ETA,
            pv_nominal_kw=float(pv.get("nominal_power", 0.0)),
            cooling_efficiency=float(cooling["efficiency"]),
            cooling_target_c=float(cooling["target_cooling_temperature"]),
            heating_efficiency=float(heating.get("efficiency", 0.2)),
            heating_target_c=float(heating.get("target_heating_temperature", 45.0)),
            dhw_efficiency=float(dhw["efficiency"]),
            step_kwh=capacity / (BATTERY_LEVELS - 1),
        )
        if abs(specs[name].round_trip_efficiency - ROUND_TRIP_EFFICIENCY) > 1e-12:
            raise ValueError("Unexpected battery efficiency")
        base: list[float] = []
        cool: list[float] = []
        cool_th: list[float] = []
        pv_e: list[float] = []
        for index, row in enumerate(buildings[name]):
            outdoor = float(weather[index]["outdoor_dry_bulb_temperature"])
            cooling_demand = float(row["cooling_demand"])
            heating_demand = float(row["heating_demand"])
            dhw_demand = float(row["dhw_demand"])
            non_shift = float(row["non_shiftable_load"])
            if min(cooling_demand, heating_demand, dhw_demand, non_shift) < 0:
                raise ValueError("Negative CityLearn load")
            cool_cop = cop(outdoor, False, specs[name].cooling_efficiency, specs[name].cooling_target_c)
            heat_cop = cop(outdoor, True, specs[name].heating_efficiency, specs[name].heating_target_c)
            base_e = non_shift + dhw_demand / specs[name].dhw_efficiency + (heating_demand / heat_cop if heating_demand else 0.0)
            cool_elec = cooling_demand / cool_cop if cooling_demand else 0.0
            pv_out = specs[name].pv_nominal_kw * float(row["solar_generation"]) / 1000.0 if specs[name].pv_nominal_kw else 0.0
            if min(base_e, cool_elec, pv_out) < 0 or not all(math.isfinite(v) for v in (base_e, cool_elec, pv_out)):
                raise ValueError("Invalid derived load")
            base.append(base_e)
            cool.append(cool_elec)
            cool_th.append(cooling_demand)
            pv_e.append(pv_out)
        flat[name] = {"base": base, "cool": cool, "cool_th": cool_th, "pv": pv_e}

    outdoor = [float(row["outdoor_dry_bulb_temperature"]) for row in weather]
    rel = [
        max(-0.5, min(0.5, (float(row["outdoor_dry_bulb_temperature_predicted_1"]) - outdoor[i]) / 10.0))
        for i, row in enumerate(weather)
    ]
    years: list[YearData] = []
    for year in range(YEARS):
        start = year * HOURS_PER_YEAR
        end = start + HOURS_PER_YEAR
        years.append(
            YearData(
                index=year,
                hours=tuple(hours_all[start:end]),
                outdoor_temperature=tuple(outdoor[start:end]),
                relative_forecast_error=tuple(rel[start:end]),
                base_e={name: tuple(flat[name]["base"][start:end]) for name in BUILDING_NAMES},
                cool_e={name: tuple(flat[name]["cool"][start:end]) for name in BUILDING_NAMES},
                cool_th={name: tuple(flat[name]["cool_th"][start:end]) for name in BUILDING_NAMES},
                pv_e={name: tuple(flat[name]["pv"][start:end]) for name in BUILDING_NAMES},
            )
        )
    return ScenarioData(tag=manifest["tag"], commit=manifest["commit"], specs=specs, years=tuple(years))


def raw_manifest_receipt(directory: Path = DATA_DIR, manifest_path: Path = MANIFEST_PATH) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    hashes = verify_file_manifest(directory, manifest["files"])
    return {
        "manifest": str(manifest_path.relative_to(ROOT)),
        "manifest_sha256": sha256_file(manifest_path),
        "repository": manifest["repository"],
        "tag": manifest["tag"],
        "commit": manifest["commit"],
        "dataset": manifest["dataset"],
        "files": hashes,
    }
