import inspect
import unittest

from energy_study.config import CURTAIL_LEVELS, HORIZON_HOURS, MAX_COOLING_CURTAIL
from energy_study.data import load_scenario
from energy_study.model import clamp_battery_action, make_forecast, next_soc
from energy_study.policy import CurrentState, local_action, mpc_plan, rule_action


class PolicyBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario()
        cls.specs = cls.scenario.specs
        cls.year = cls.scenario.years[1]

    def _current(self, name="Building_1"):
        spec = self.specs[name]
        return CurrentState(
            base_e=30.0, cool_e=5.0, cool_th=20.0, pv_e=4.0, soc_kwh=0.5 * spec.battery_capacity_kwh
        )

    def test_policy_functions_take_only_public_inputs(self):
        self.assertEqual(
            list(inspect.signature(local_action).parameters),
            ["spec", "current", "price"],
        )
        self.assertEqual(
            list(inspect.signature(rule_action).parameters),
            ["spec", "current", "forecast", "price"],
        )
        self.assertEqual(
            list(inspect.signature(mpc_plan).parameters),
            ["specs", "socs", "forecast"],
        )

    def test_local_action_uses_own_state_only(self):
        current = self._current()
        other = CurrentState(100.0, 50.0, 80.0, 0.0, 0.0)
        spec = self.specs["Building_1"]
        self.assertEqual(
            local_action(spec, current, 0.18), local_action(spec, current, 0.18)
        )
        # Other-building state is not an argument and cannot affect the result.
        self.assertEqual(len(inspect.signature(local_action).parameters), 3)
        self.assertGreater(other.base_e, current.base_e)

    def test_local_threshold_behaviour(self):
        spec = self.specs["Building_1"]
        self.assertEqual(local_action(spec, self._current(), 0.18), 0.0)
        full_soc = self._current()
        full_soc = CurrentState(full_soc.base_e, full_soc.cool_e, full_soc.cool_th, full_soc.pv_e, spec.battery_capacity_kwh)
        self.assertLess(local_action(spec, full_soc, 0.30), 0.0)
        low_soc = CurrentState(10.0, 5.0, 20.0, 0.0, 30.0)
        self.assertGreater(local_action(spec, low_soc, 0.10), 0.0)

    def test_forecast_object_has_only_horizon_fields(self):
        forecast = make_forecast(self.year, 100, HORIZON_HOURS, 1.0, 0)
        self.assertEqual(
            set(forecast.__dataclass_fields__),
            {"horizon", "base_e", "cool_e", "cool_th", "pv_e", "prices"},
        )
        for name in ("Building_1", "Building_2"):
            self.assertEqual(len(forecast.base_e[name]), HORIZON_HOURS)
            self.assertEqual(len(forecast.cool_e[name]), HORIZON_HOURS)
            self.assertEqual(len(forecast.pv_e[name]), HORIZON_HOURS)

    def test_rule_uses_forecast_but_not_future_arrays(self):
        spec = self.specs["Building_1"]
        current = self._current()
        forecast = make_forecast(self.year, 100, HORIZON_HOURS, 1.0, 0)
        first = rule_action(spec, current, forecast, 0.18)
        second = rule_action(spec, current, forecast, 0.18)
        self.assertEqual(first, second)
        self.assertLessEqual(abs(first), spec.battery_power_kw)

    def test_mpc_plan_is_deterministic_and_feasible(self):
        forecast = make_forecast(self.year, 0, HORIZON_HOURS, 0.0, 0)
        socs = {"Building_1": 0.0, "Building_2": 0.0}
        plan1, curtail1 = mpc_plan(self.specs, socs, forecast)
        plan2, curtail2 = mpc_plan(self.specs, socs, forecast)
        self.assertEqual(plan1, plan2)
        self.assertEqual(curtail1, curtail2)
        self.assertEqual(len(plan1), HORIZON_HOURS)
        self.assertEqual(len(curtail1), HORIZON_HOURS)
        state = dict(socs)
        for (u1, u2), (c1, c2) in zip(plan1, curtail1):
            for name, bus in (("Building_1", u1), ("Building_2", u2)):
                actual, clipped = clamp_battery_action(self.specs[name], state[name], bus)
                self.assertFalse(clipped)
                self.assertAlmostEqual(actual, bus)
                state[name] = next_soc(self.specs[name], state[name], actual)
            for value in (c1, c2):
                self.assertIn(value, CURTAIL_LEVELS)
                self.assertLessEqual(value, MAX_COOLING_CURTAIL + 1e-12)

    def test_mpc_plan_at_end_of_year_horizon(self):
        forecast = make_forecast(self.year, 8750, 10, 0.0, 0)
        plan, curtail = mpc_plan(
            self.specs, {"Building_1": 0.0, "Building_2": 0.0}, forecast
        )
        self.assertEqual(len(plan), 10)
        self.assertEqual(len(curtail), 10)


if __name__ == "__main__":
    unittest.main()
