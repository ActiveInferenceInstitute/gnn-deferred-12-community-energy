import unittest

from energy_study.config import MAX_COOLING_CURTAIL
from energy_study.data import load_scenario
from energy_study.model import (
    battery_transitions,
    clamp_battery_action,
    energy_account,
    energy_balance_residual,
    make_forecast,
    next_soc,
)
from energy_study.study import validate_curtailment


class EnergyAccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario()
        cls.spec = cls.scenario.specs["Building_1"]

    def _check_balance(self, base, cool, pv, bus):
        grid, pv_used, du, ds, cb = energy_account(base, cool, pv, bus)
        residual = energy_balance_residual(base, cool, pv, bus, grid, pv_used, du)
        self.assertLess(residual, 1e-12)
        return grid, pv_used, du, ds, cb

    def test_idle_uses_pv_then_grid(self):
        grid, pv_used, du, ds, cb = self._check_balance(10.0, 5.0, 8.0, 0.0)
        self.assertEqual((grid, pv_used, du, ds, cb), (7.0, 8.0, 0.0, 0.0, 0.0))

    def test_charge_from_pv_surplus_then_grid(self):
        grid, pv_used, _du, _ds, cb = self._check_balance(0.0, 0.0, 10.0, 4.0)
        self.assertEqual((grid, pv_used, cb), (0.0, 4.0, 4.0))
        grid2, pv_used2, _du, _ds, cb2 = self._check_balance(5.0, 0.0, 2.0, 4.0)
        self.assertEqual((grid2, pv_used2, cb2), (7.0, 2.0, 4.0))

    def test_discharge_offsets_residual_and_can_spill(self):
        grid, pv_used, du, ds, cb = self._check_balance(10.0, 5.0, 3.0, -8.0)
        self.assertEqual((grid, pv_used, du, ds, cb), (4.0, 3.0, 8.0, 0.0, 0.0))
        grid2, pv_used2, du2, ds2, _cb = self._check_balance(5.0, 0.0, 2.0, -10.0)
        self.assertEqual((grid2, pv_used2, du2, ds2), (0.0, 2.0, 3.0, 7.0))

    def test_curtailment_reduces_served_cooling_and_keeps_balance(self):
        cool_full = 6.0
        curtail = 0.05
        cool_served = cool_full * (1 - curtail)
        grid, pv_used, _du, _ds, _cb = self._check_balance(10.0, cool_served, 2.0, 0.0)
        self.assertAlmostEqual(grid, 10.0 + cool_full * 0.95 - 2.0)
        self.assertLess(cool_served, cool_full)

    def test_curtailment_hard_bound(self):
        self.assertEqual(validate_curtailment(0.0), 0.0)
        self.assertEqual(validate_curtailment(MAX_COOLING_CURTAIL), MAX_COOLING_CURTAIL)
        with self.assertRaises(ValueError):
            validate_curtailment(-0.001)
        with self.assertRaises(ValueError):
            validate_curtailment(MAX_COOLING_CURTAIL + 0.001)

    def test_battery_clamping_and_round_trip_loss(self):
        spec = self.spec
        # At zero SoC a discharge request is clamped to no discharge.
        self.assertEqual(clamp_battery_action(spec, 0.0, -1000.0)[0], 0.0)
        self.assertTrue(clamp_battery_action(spec, 0.0, -1000.0)[1])
        # At full SoC a charge request is clamped to no charge.
        self.assertEqual(clamp_battery_action(spec, spec.battery_capacity_kwh, 1000.0)[0], 0.0)
        self.assertTrue(clamp_battery_action(spec, spec.battery_capacity_kwh, 1000.0)[1])
        u_pos, clipped_pos = clamp_battery_action(spec, 130.0, 100.0)
        self.assertAlmostEqual(u_pos, (spec.battery_capacity_kwh - 130.0) / spec.eta)
        self.assertTrue(clipped_pos)
        soc = next_soc(spec, 0.0, 40.0)
        self.assertAlmostEqual(soc, 40.0 * spec.eta)
        soc2 = next_soc(spec, soc, -20.0)
        self.assertAlmostEqual(soc2, soc - 20.0 / spec.eta)
        self.assertGreater(soc2, 0.0)
        self.assertLess(soc2, 20.0)  # lossy round trip leaves less stored energy

    def test_battery_transitions_are_feasible(self):
        for name in ("Building_1", "Building_2"):
            spec = self.scenario.specs[name]
            transitions = battery_transitions(
                spec.battery_capacity_kwh, spec.battery_power_kw, spec.eta, spec.levels
            )
            for level, options in transitions.items():
                self.assertTrue(options)
                for target, bus in options:
                    self.assertGreaterEqual(target, 0)
                    self.assertLess(target, spec.levels)
                    self.assertLessEqual(abs(bus), spec.battery_power_kw + 1e-9)
                    start_soc = level * spec.step_kwh
                    end_soc = next_soc(spec, start_soc, bus)
                    self.assertAlmostEqual(end_soc, target * spec.step_kwh, places=8)

    def test_forecast_perfect_and_error_and_delay(self):
        year = self.scenario.years[1]
        t = next(
            index
            for index in range(0, 8736)
            if year.cool_e["Building_1"][index] > 0.0
            and year.pv_e["Building_1"][index] > 0.0
            and any(abs(value) > 1e-6 for value in year.relative_forecast_error[index:index + 24])
        )
        perfect = make_forecast(year, t, 24, 0.0, 0)
        for name in ("Building_1", "Building_2"):
            self.assertEqual(perfect.cool_e[name], year.cool_e[name][t:t + 24])
            self.assertEqual(perfect.pv_e[name], year.pv_e[name][t:t + 24])
            self.assertEqual(perfect.base_e[name], year.base_e[name][t:t + 24])
        errored = make_forecast(year, t, 24, 1.0, 0)
        self.assertNotEqual(errored.cool_e["Building_1"], perfect.cool_e["Building_1"])
        delayed = make_forecast(year, t, 24, 0.0, 6)
        anchor = t - 6
        for name in ("Building_1", "Building_2"):
            self.assertEqual(delayed.cool_e[name], (year.cool_e[name][anchor],) * 24)
            self.assertEqual(delayed.pv_e[name], (year.pv_e[name][anchor],) * 24)
        self.assertEqual(len(delayed.prices), 24)
        with self.assertRaises(ValueError):
            make_forecast(year, 8750, 24, 1.0, 0)


if __name__ == "__main__":
    unittest.main()
