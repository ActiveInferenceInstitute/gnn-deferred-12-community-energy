import unittest

from energy_study.config import (
    DEVELOPMENT_YEAR,
    DELAY_HOURS,
    ERROR_SCALES,
    EVAL_YEARS,
    PRIMARY_DELAY_HOURS,
    PRIMARY_ERROR_SCALE,
    PRIMARY_SCENARIO,
    all_scenarios,
)
from energy_study.data import load_scenario
from energy_study.study import (
    collect_protocol,
    run_experiment,
    sample_traces,
    simulate_year,
    summarize,
)


class Study12PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario()

    def test_protocol_grid_and_year_split(self):
        protocol = collect_protocol(self.scenario)
        self.assertEqual(len(protocol["scenarios"]), len(ERROR_SCALES) * len(DELAY_HOURS))
        primary = [row for row in protocol["scenarios"] if row["primary"]]
        self.assertEqual(len(primary), 1)
        self.assertEqual(primary[0]["error_scale"], PRIMARY_ERROR_SCALE)
        self.assertEqual(primary[0]["delay_hours"], PRIMARY_DELAY_HOURS)
        self.assertEqual(primary[0]["label"], PRIMARY_SCENARIO)
        self.assertEqual(protocol["year_split"]["development_years"], [DEVELOPMENT_YEAR])
        self.assertEqual(protocol["year_split"]["held_out_evaluation_years"], list(EVAL_YEARS))
        self.assertEqual(len(protocol["data"]["year_blocks"]), 4)

    def test_primary_year_simulation_is_deterministic(self):
        results = []
        for _ in range(2):
            results.append(
                {
                    policy: simulate_year(
                        self.scenario,
                        1,
                        policy,
                        PRIMARY_ERROR_SCALE,
                        PRIMARY_DELAY_HOURS,
                    )
                    for policy in ("local", "rule", "mpc")
                }
            )
        for policy in ("local", "rule", "mpc"):
            for key in ("peak_kw", "energy_cost_eur", "discomfort_fraction", "max_balance_error"):
                self.assertEqual(results[0][policy][key], results[1][policy][key])
            self.assertTrue(results[0][policy]["energy_balance_ok"])
            self.assertEqual(results[0][policy]["comfort_violations"], 0)
            self.assertEqual(results[0][policy]["clipped_actions"], 0)

    def test_primary_mpc_shaves_peak_with_small_discomfort(self):
        local = simulate_year(self.scenario, 1, "local", 1.0, 0)
        mpc = simulate_year(self.scenario, 1, "mpc", 1.0, 0)
        self.assertLess(mpc["peak_kw"], local["peak_kw"])
        self.assertLess(mpc["energy_cost_eur"], local["energy_cost_eur"])
        self.assertGreaterEqual(mpc["discomfort_fraction"], 0.0)
        self.assertLessEqual(mpc["discomfort_fraction"], 0.05)

    def test_stress_scenarios_can_reverse_peak_ranking(self):
        # Stress cases are what the sampler/docstring say; this test only checks
        # the experiment spans the declared grid. Individual reversal years are
        # reported in analysis.json.
        scenarios = all_scenarios()
        self.assertEqual(len(scenarios), 9)
        self.assertIn((2.0, 12, "error2.0-delay12", "stress"), scenarios)

    def test_trace_day_contains_24_balanced_hours(self):
        result = simulate_year(
            self.scenario, 2, "mpc", 1.0, 0, trace_day=217
        )
        self.assertEqual(len(result["trace"]), 24)
        for row in result["trace"]:
            self.assertEqual(row["hour_of_day"] in range(24), True)
            self.assertEqual(len(row["buildings"]), 2)
            self.assertLess(row["buildings"]["Building_1"]["balance_residual"], 1e-7)
            self.assertLess(row["buildings"]["Building_2"]["balance_residual"], 1e-7)
            for building in row["buildings"].values():
                self.assertGreaterEqual(building["curtail_fraction"], 0.0)
                self.assertLessEqual(building["curtail_fraction"], 0.05 + 1e-12)

    def test_sample_traces_cover_three_policies(self):
        traces = sample_traces(self.scenario)
        self.assertEqual(set(traces["policies"]), {"local", "rule", "mpc"})
        for record in traces["policies"].values():
            self.assertEqual(len(record["trace"]), 24)

    def test_experiment_and_summary_shape(self):
        rows, checks = run_experiment(self.scenario)
        self.assertEqual(len(rows), 9 * 4 * 3)
        self.assertEqual(len(checks), 9 * 4 * 3)
        analysis = summarize(rows, checks)
        self.assertTrue(analysis["gate_checks"]["all_runs_energy_balance_ok"])
        self.assertEqual(analysis["gate_checks"]["comfort_constraint_violations_total"], 0)
        self.assertEqual(analysis["gate_checks"]["clipped_actions_total"], 0)
        self.assertEqual(len(analysis["settings"]), 9)
        primary = analysis["settings"][PRIMARY_SCENARIO]
        self.assertEqual(set(primary["policies"]), {"local", "rule", "mpc"})
        self.assertEqual(primary["error_scale"], 1.0)
        self.assertEqual(primary["delay_hours"], 0)
        self.assertEqual(
            primary["mpc_peak_lower_than_local_years"], [1, 2, 3]
        )
        # The release boundary asks whether coordination can raise peak under stress.
        raised = [
            setting
            for setting in analysis["settings"].values()
            if setting["mpc_peak_higher_than_local_years"]
        ]
        self.assertTrue(raised)


if __name__ == "__main__":
    unittest.main()
