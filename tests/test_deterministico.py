"""Issue #2 acceptance tests; all parameters are synthetic verification data."""

import itertools
import json
import math
from pathlib import Path
import random
import unittest
from unittest.mock import patch

from solar_sim import balance
import solar_sim.deterministico as deterministic


FIXTURES = Path(__file__).parent / "fixtures"
DATA = json.loads((FIXTURES / "deterministic_cases.json").read_text(encoding="utf-8"))
BALANCE_DATA = json.loads((FIXTURES / "balance_cases.json").read_text(encoding="utf-8"))
TOLERANCE = DATA["absolute_test_tolerance"]


class DeterministicTests(unittest.TestCase):
    def assert_close(self, observed, expected):
        self.assertAlmostEqual(observed, expected, delta=TOLERANCE)

    def run_trajectory(self, case=None, **overrides):
        case = DATA["deficit"] if case is None else case
        parameters = {
            **DATA["battery"],
            "horizon_days": case["horizon_days"],
            "outage_tolerance_kwh": TOLERANCE,
            **overrides,
        }
        return deterministic.deterministic_trajectory(
            case["generation_kwh"], case["demand_kwh"], **parameters,
        )

    def analytical(self, case=None, **overrides):
        case = DATA["deficit"] if case is None else case
        parameters = {
            key: DATA["battery"][key]
            for key in ("capacity_kwh", "initial_charge_fraction", "discharge_efficiency")
        }
        return deterministic.analytical_unserved_energy(
            case["generation_kwh"], case["demand_kwh"],
            horizon_days=case["horizon_days"], **{**parameters, **overrides},
        )

    def test_tc01_stationary_weights(self):
        climate = DATA["climate"]
        weights = deterministic.stationary_weights(
            climate["clear_end_probability"], climate["cloudy_end_probability"],
        )
        self.assert_close(weights[0], DATA["expected_means"]["clear_weight"])
        self.assert_close(weights[1], DATA["expected_means"]["cloudy_weight"])
        self.assert_close(sum(weights), 1)

    def test_tc02_weighted_irradiance(self):
        self.assert_close(
            deterministic.mean_irradiance(**DATA["climate"]),
            DATA["expected_means"]["irradiance"],
        )

    def test_tc03_deterministic_generation(self):
        irradiance = deterministic.mean_irradiance(**DATA["climate"])
        self.assert_close(
            deterministic.deterministic_generation(DATA["max_generation_kwh"], irradiance),
            DATA["expected_means"]["generation_kwh"],
        )

    def test_tc04_symmetric_truncated_demand(self):
        self.assert_close(
            deterministic.truncated_normal_mean(**DATA["demand"]),
            DATA["expected_means"]["demand_kwh"],
        )

    def test_tc05_table_v_daily_trajectory(self):
        result = self.run_trajectory()
        self.assertEqual(len(result.days), DATA["deficit"]["horizon_days"])
        for field in ("battery_delivered_kwh", "end_charge_kwh", "unserved_kwh"):
            for day, expected in zip(result.days, DATA["deficit"]["expected"][field], strict=True):
                self.assert_close(getattr(day, field), expected)

    def test_tc06_analytical_total(self):
        expected = DATA["deficit"]["expected"]["total_unserved_kwh"]
        self.assert_close(self.analytical(), expected)
        self.assert_close(self.run_trajectory().total_unserved_kwh, self.analytical())

    def test_tc07_equilibrium_entire_horizon(self):
        expected = DATA["equilibrium"]
        case = {
            "horizon_days": expected["horizon_days"],
            "generation_kwh": deterministic.deterministic_generation(
                DATA["max_generation_kwh"], deterministic.mean_irradiance(**DATA["climate"]),
            ),
            "demand_kwh": deterministic.truncated_normal_mean(**DATA["demand"]),
        }
        result = self.run_trajectory(case)
        self.assertEqual(len(result.days), case["horizon_days"])
        for day in result.days:
            self.assert_close(day.end_charge_kwh, expected["expected_charge_kwh"])
            self.assert_close(day.unserved_kwh, expected["expected_unserved_kwh"])
        self.assertIs(result.outage, expected["expected_outage"])
        self.assert_close(self.analytical(case), 0)

    def test_beta_means(self):
        for regime in ("clear", "cloudy"):
            self.assert_close(
                deterministic.beta_mean(DATA["climate"][f"{regime}_alpha"],
                                        DATA["climate"][f"{regime}_beta"]),
                DATA["expected_means"][f"{regime}_beta_mean"],
            )

    def test_probability_one_uses_simple_average(self):
        climate = {**DATA["climate"], "clear_end_probability": 1, "cloudy_end_probability": 1}
        self.assertEqual(deterministic.stationary_weights(1, 1), (.5, .5))
        self.assert_close(deterministic.mean_irradiance(**climate), .5)

    def test_small_probabilities_do_not_overflow_durations(self):
        self.assertEqual(deterministic.stationary_weights(1e-310, 1e-310), (.5, .5))

    def test_large_beta_shapes_do_not_overflow_the_sum(self):
        self.assert_close(deterministic.beta_mean(1e308, 1e308), .5)

    def test_asymmetric_truncation_uses_conditional_mean(self):
        case = dict(DATA["asymmetric_demand"])
        expected = case.pop("expected_mean_kwh")
        case.pop("source")
        observed = deterministic.truncated_normal_mean(**case)
        self.assert_close(observed, expected)
        self.assertGreater(observed, case["mean_kwh"])
        self.assertNotAlmostEqual(observed, (case["lower_kwh"]+case["upper_kwh"])/2)

    def test_positive_tail_avoids_cdf_cancellation(self):
        case = dict(DATA["positive_tail_demand"])
        expected = case.pop("expected_mean_kwh")
        case.pop("source")
        self.assert_close(deterministic.truncated_normal_mean(**case), expected)

    def test_large_upper_bound_approaches_mu_when_lower_tail_is_negligible(self):
        case = dict(DATA["effectively_untruncated_demand"])
        expected = case.pop("expected_mean_kwh")
        case.pop("source")
        # Absolute 1e-9 kWh: mu/sigma=10 makes lower truncation negligible.
        self.assert_close(deterministic.truncated_normal_mean(**case), expected)

    def test_lower_only_truncation_is_not_generally_mu(self):
        expected = math.sqrt(2/math.pi)
        self.assert_close(deterministic.truncated_normal_mean(0, 1, 0, math.inf), expected)

    def test_standard_normal_functions(self):
        self.assert_close(deterministic.standard_normal_pdf(0), 1/math.sqrt(2*math.pi))
        self.assertEqual(deterministic.standard_normal_cdf(0), .5)
        for z in (1., 2., 8.):
            self.assert_close(deterministic.standard_normal_cdf(z)
                              + deterministic.standard_normal_cdf(-z), 1)
            self.assertEqual(deterministic.standard_normal_pdf(z),
                             deterministic.standard_normal_pdf(-z))
        self.assertEqual(deterministic.standard_normal_cdf(-math.inf), 0)
        self.assertEqual(deterministic.standard_normal_cdf(math.inf), 1)
        self.assertEqual(deterministic.standard_normal_pdf(math.inf), 0)

    def test_constant_paths_match_analytical_energy(self):
        for k, soc, ed, generation, horizon in itertools.product(
                (0, .1, 100, 1000), (0, .5, 1), (.1, .8, 1), (0, 80, 100, 120), (1, 3, 365)):
            with self.subTest(k=k, soc=soc, ed=ed, g=generation, horizon=horizon):
                case = {"generation_kwh": generation, "demand_kwh": 100, "horizon_days": horizon}
                overrides = dict(capacity_kwh=k, initial_charge_fraction=soc, discharge_efficiency=ed)
                result = self.run_trajectory(case, **overrides)
                self.assert_close(result.total_unserved_kwh, self.analytical(case, **overrides))
                for day in result.days:
                    self.assertTrue(0 <= day.end_charge_kwh <= k)
                    self.assertGreaterEqual(day.unserved_kwh, 0)

    def test_no_storage_matches_daily_deficit(self):
        result = self.run_trajectory(capacity_kwh=0)
        for day in result.days:
            self.assertEqual(day.end_charge_kwh, 0)
            self.assertEqual(day.unserved_kwh, day.deficit_kwh)

    def test_reuses_balance_trajectory(self):
        with patch.object(balance, "balance_trajectory", wraps=balance.balance_trajectory) as shared:
            result = self.run_trajectory()
        shared.assert_called_once()
        self.assertIsInstance(result, balance.TrajectoryBalance)

    def test_preserves_issue1_balance_and_cost(self):
        for case in BALANCE_DATA["cases"].values():
            def original():
                return balance.balance_trajectory(
                    case["generation_kwh"], case["demand_kwh"],
                    capacity_kwh=case["capacity_kwh"], initial_charge_kwh=case["initial_charge_kwh"],
                    outage_tolerance_kwh=TOLERANCE, **BALANCE_DATA["parameters"],
                )
            before = original()
            self.run_trajectory()
            self.assertEqual(before, original())
            self.assert_close(before.total_unserved_kwh, case["expected"]["total_unserved_kwh"])
            for field, expected in case["expected"].items():
                if isinstance(expected, list):
                    for day, value in zip(before.days, expected, strict=True):
                        self.assert_close(getattr(day, field), value)
                elif field.endswith("usd"):
                    self.assert_close(getattr(before.cost, field), expected)

    def test_no_random_consumption_and_repeatable_initial_state(self):
        state = random.getstate()
        first = self.run_trajectory()
        deterministic.mean_irradiance(**DATA["climate"])
        deterministic.truncated_normal_mean(**DATA["demand"])
        second = self.run_trajectory()
        self.assertEqual(first, second)
        self.assertEqual(random.getstate(), state)

    def test_outage_tolerance_does_not_change_energy_or_cost(self):
        low = self.run_trajectory(outage_tolerance_kwh=0)
        high = self.run_trajectory(outage_tolerance_kwh=100)
        self.assertTrue(low.outage)
        self.assertFalse(high.outage)
        self.assertEqual(low.days, high.days)
        self.assertEqual(low.total_unserved_kwh, high.total_unserved_kwh)
        self.assertEqual(low.cost, high.cost)

    def test_invalid_probabilities(self):
        for bad in (0, -1, 1.01, math.inf, -math.inf, math.nan, True):
            for args in ((bad, .5), (.5, bad)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    deterministic.stationary_weights(*args)

    def test_invalid_beta_parameters(self):
        for bad in (0, 1, -1, math.inf, math.nan, True):
            for args in ((bad, 2), (2, bad)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    deterministic.beta_mean(*args)

    def test_cloudy_mean_must_be_lower(self):
        for alpha, beta in ((4, 2), (6, 2)):
            with self.assertRaises(ValueError):
                deterministic.mean_irradiance(**{**DATA["climate"], "cloudy_alpha": alpha,
                                                 "cloudy_beta": beta})

    def test_invalid_generation_parameters(self):
        for args in ((-1, .5), (math.inf, .5), (1, -.1), (1, 1.1), (1, math.nan), (True, .5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                deterministic.deterministic_generation(*args)
        self.assertEqual(deterministic.deterministic_generation(0, .5), 0)

    def test_invalid_normal_parameters(self):
        for key, values in {
            "mean_kwh": (math.nan, math.inf, -math.inf, True),
            "stddev_kwh": (0, -1, math.nan, math.inf),
            "lower_kwh": (-1, 120, 130, math.nan, math.inf),
            "upper_kwh": (80, 0, math.nan, -math.inf),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    deterministic.truncated_normal_mean(**{**DATA["demand"], key: value})
        for func in (deterministic.standard_normal_pdf, deterministic.standard_normal_cdf):
            with self.assertRaises(ValueError):
                func(math.nan)

    def test_underflowing_truncation_reports_numerical_limit(self):
        with self.assertRaisesRegex(ValueError, "probability|precision"):
            deterministic.truncated_normal_mean(0, 1, 50, 51)

    def test_invalid_horizon_in_both_apis(self):
        for value in (0, -1, 1.5, True, math.inf, math.nan):
            case = {**DATA["deficit"], "horizon_days": value}
            for func in (self.run_trajectory, self.analytical):
                with self.subTest(value=value, function=func.__name__), self.assertRaises(ValueError):
                    func(case)

    def test_invalid_initial_conditions_in_both_apis(self):
        for key, values in {
            "capacity_kwh": (-1, math.inf, math.nan),
            "initial_charge_fraction": (-.1, 1.1, math.inf, math.nan, True),
            "discharge_efficiency": (0, -1, 1.01, math.nan, math.inf),
        }.items():
            for value in values:
                for func in (self.run_trajectory, self.analytical):
                    with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                        func(**{key: value})

    def test_analytical_rejects_nonfinite_result(self):
        case = {"generation_kwh": 0, "demand_kwh": 1e308, "horizon_days": 7300}
        with self.assertRaises(ValueError):
            self.analytical(case)


if __name__ == "__main__":
    unittest.main()
