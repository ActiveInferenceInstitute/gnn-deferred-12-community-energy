import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from energy_study.config import EVAL_YEARS, YEARS
from energy_study.data import (
    DATA_DIR,
    MANIFEST_PATH,
    ScenarioData,
    load_scenario,
    raw_manifest_receipt,
    verify_file_manifest,
)
from energy_study.study import collect_protocol, year_block_hash


class CityLearnDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario: ScenarioData = load_scenario()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_manifest_pins_citylearn_v384_and_raw_files(self):
        receipt = raw_manifest_receipt()
        self.assertEqual(receipt["tag"], "v3.8.4")
        self.assertEqual(receipt["commit"], "46af9a2979ce4b5216cd19f71d290eb07456c6ef")
        self.assertEqual(receipt["dataset"], "citylearn_challenge_2021")
        self.assertEqual(len(receipt["files"]), 5)
        self.assertEqual(
            receipt["files"]["weather.csv"],
            "916902d635a21a40a2a252e8dcd7f4b377eb1c36fefdaaa88830f38b2d858811",
        )

    def test_four_disjoint_year_blocks(self):
        self.assertEqual(len(self.scenario.years), YEARS)
        self.assertEqual(
            [year.index for year in self.scenario.years], [0, 1, 2, 3]
        )
        for year in self.scenario.years:
            self.assertEqual(len(year.hours), 8760)
            self.assertEqual(year.hours[:3], (0, 1, 2))
            hashes = [year_block_hash(y) for y in self.scenario.years]
            self.assertEqual(len(set(hashes)), 4)
        self.assertEqual(EVAL_YEARS, (1, 2, 3))

    def test_two_building_specs_match_citylearn_schema(self):
        first = self.scenario.specs["Building_1"]
        second = self.scenario.specs["Building_2"]
        self.assertEqual(first.battery_capacity_kwh, 140.0)
        self.assertEqual(first.battery_power_kw, 75.0)
        self.assertEqual(second.battery_capacity_kwh, 80.0)
        self.assertEqual(second.battery_power_kw, 40.0)
        self.assertEqual(first.pv_nominal_kw, 120.0)
        self.assertEqual(second.pv_nominal_kw, 0.0)
        self.assertAlmostEqual(first.eta**2, 0.9)
        self.assertEqual(first.step_kwh, 35.0)
        self.assertEqual(second.step_kwh, 20.0)

    def test_derived_series_nonnegative_and_finite(self):
        year = self.scenario.years[1]
        for name in ("Building_1", "Building_2"):
            for key in ("base_e", "cool_e", "cool_th", "pv_e"):
                values = getattr(year, key)[name]
                self.assertEqual(len(values), 8760)
                self.assertTrue(all(v >= 0.0 and v == v for v in values))
        self.assertTrue(max(year.pv_e["Building_1"]) > 0.0)
        self.assertTrue(all(v == 0.0 for v in year.pv_e["Building_2"]))
        self.assertTrue(any(v != 0.0 for v in year.relative_forecast_error))

    def test_protocol_year_blocks_distinct_and_split(self):
        protocol = collect_protocol(self.scenario)
        blocks = protocol["data"]["year_blocks"]
        self.assertEqual(len({row["sha256_normalized_year_block"] for row in blocks}), 4)
        self.assertEqual(
            [row["year_index"] for row in blocks if row["held_out"]], [1, 2, 3]
        )
        self.assertEqual(
            [row["year_index"] for row in blocks if row["development"]], [0]
        )

    def test_manifest_tamper_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_bytes(b"good")
            digest = hashlib.sha256(b"good").hexdigest()
            rows = [{"file": "a.txt", "sha256": digest, "bytes": 4}]
            self.assertEqual(verify_file_manifest(root, rows), {"a.txt": digest})
            (root / "a.txt").write_bytes(b"evil")
            with self.assertRaises(ValueError):
                verify_file_manifest(root, rows)
            with self.assertRaises(ValueError):
                verify_file_manifest(root, [{"file": "missing.txt", "sha256": digest, "bytes": 4}])


if __name__ == "__main__":
    unittest.main()
