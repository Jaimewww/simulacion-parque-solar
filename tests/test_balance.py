"""Check the battery balance against Tables III–V of the reference report."""

import json
import unittest
from pathlib import Path

from solar_sim.balance import (
    balance_day,
    balance_trajectory,
    calculate_cost,
    has_outage,
    sum_unserved_energy,
)

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "balance_cases.json").read_text(encoding="utf-8")
)
PARAMETERS = FIXTURE["parameters"]
TOLERANCE = FIXTURE["absolute_test_tolerance"]
WITH_STORAGE = FIXTURE["cases"]["five_days_with_storage"]
WITHOUT_STORAGE = FIXTURE["cases"]["five_days_without_storage"]
DETERMINISTIC = FIXTURE["cases"]["three_days_deterministic"]


class BalanceTests(unittest.TestCase):
    def trajectory(self, case):
        return balance_trajectory(
            case["generation_kwh"],
            case["demand_kwh"],
            capacity_kwh=case["capacity_kwh"],
            initial_charge_kwh=case["initial_charge_kwh"],
            charge_efficiency=PARAMETERS["charge_efficiency"],
            discharge_efficiency=PARAMETERS["discharge_efficiency"],
            outage_tolerance_kwh=TOLERANCE,
            investment_usd_per_kwh=PARAMETERS["investment_usd_per_kwh"],
            penalty_usd_per_kwh=PARAMETERS["penalty_usd_per_kwh"],
        )

    def assert_close(self, observed, expected):
        self.assertAlmostEqual(observed, expected, delta=TOLERANCE)

    def assert_daily_values(self, case, field):
        days = self.trajectory(case).days
        for day, expected in zip(days, case["expected"][field], strict=True):
            self.assert_close(getattr(day, field), expected)

    def assert_table_iii_day(self, i):
        case = WITH_STORAGE
        expected = case["expected"]
        prior = case["initial_charge_kwh"] if i == 0 else expected["end_charge_kwh"][i - 1]
        day = balance_day(
            case["generation_kwh"][i],
            case["demand_kwh"][i],
            prior,
            capacity_kwh=case["capacity_kwh"],
            charge_efficiency=PARAMETERS["charge_efficiency"],
            discharge_efficiency=PARAMETERS["discharge_efficiency"],
        )
        for field, values in expected.items():
            if isinstance(values, list):
                self.assert_close(getattr(day, field), values[i])
        self.assertEqual(day, self.trajectory(case).days[i])

    def assert_cost(self, cost, expected):
        for field in ("investment_usd", "penalty_usd", "total_cost_usd"):
            self.assert_close(getattr(cost, field), expected[field])

    def test_tc01_charge(self):
        self.assert_table_iii_day(0)

    def test_tc02_saturate(self):
        self.assert_table_iii_day(1)

    def test_tc03_discharge(self):
        self.assert_table_iii_day(2)

    def test_tc04_deplete(self):
        self.assert_table_iii_day(3)

    def test_tc05_equilibrium(self):
        self.assert_table_iii_day(4)

    def test_tc06_unserved_energy_and_outage(self):
        result = self.trajectory(WITH_STORAGE)
        expected = WITH_STORAGE["expected"]
        daily_ens = [day.unserved_kwh for day in result.days]
        self.assert_close(result.total_unserved_kwh, expected["total_unserved_kwh"])
        self.assert_close(sum_unserved_energy(daily_ens), expected["total_unserved_kwh"])
        self.assertIs(result.outage, expected["outage"])
        self.assertIs(has_outage(daily_ens, tolerance_kwh=TOLERANCE), expected["outage"])

    def test_tc07_no_storage_daily_unserved_energy(self):
        self.assert_daily_values(WITHOUT_STORAGE, "unserved_kwh")

    def test_tc08_no_storage_total_unserved_energy(self):
        self.assert_close(
            self.trajectory(WITHOUT_STORAGE).total_unserved_kwh,
            WITHOUT_STORAGE["expected"]["total_unserved_kwh"],
        )

    def test_tc09_no_storage_charge(self):
        self.assert_daily_values(WITHOUT_STORAGE, "end_charge_kwh")

    def test_tc10_no_storage_cost_and_outage(self):
        result = self.trajectory(WITHOUT_STORAGE)
        self.assert_cost(result.cost, WITHOUT_STORAGE["expected"])
        self.assertIs(result.outage, WITHOUT_STORAGE["expected"]["outage"])

    def test_tc11_storage_cost_and_outage(self):
        result = self.trajectory(WITH_STORAGE)
        expected = WITH_STORAGE["expected"]
        self.assert_cost(result.cost, expected)
        self.assert_cost(
            calculate_cost(
                WITH_STORAGE["capacity_kwh"],
                expected["total_unserved_kwh"],
                investment_usd_per_kwh=PARAMETERS["investment_usd_per_kwh"],
                penalty_usd_per_kwh=PARAMETERS["penalty_usd_per_kwh"],
            ),
            expected,
        )
        self.assert_close(result.total_unserved_kwh, expected["total_unserved_kwh"])
        self.assertIs(result.outage, expected["outage"])

    def test_tc12_deterministic_daily_values(self):
        for field in ("battery_delivered_kwh", "end_charge_kwh", "unserved_kwh"):
            with self.subTest(field=field):
                self.assert_daily_values(DETERMINISTIC, field)

    def test_tc13_deterministic_analytical_total(self):
        case = DETERMINISTIC
        analytical = max(
            sum(d - g for g, d in zip(case["generation_kwh"], case["demand_kwh"], strict=True))
            - PARAMETERS["discharge_efficiency"] * case["initial_charge_kwh"],
            0.0,
        )
        self.assert_close(analytical, case["expected"]["total_unserved_kwh"])
        self.assert_close(self.trajectory(case).total_unserved_kwh, analytical)

    def test_physical_invariants(self):
        boundary_case = {
            "generation_kwh": [0.0, 0.3, 0.0, 0.0],
            "demand_kwh": [0.0, 0.0, 0.1, 0.1],
            "capacity_kwh": 0.1,
            "initial_charge_kwh": 0.0,
        }
        for case in (WITH_STORAGE, WITHOUT_STORAGE, DETERMINISTIC, boundary_case):
            previous = case["initial_charge_kwh"]
            k = case["capacity_kwh"]
            for day in self.trajectory(case).days:
                eta_c = PARAMETERS["charge_efficiency"]
                eta_d = PARAMETERS["discharge_efficiency"]
                self.assertLessEqual(0, day.end_charge_kwh)
                self.assertLessEqual(day.end_charge_kwh, k)
                self.assertGreaterEqual(day.unserved_kwh, 0)
                self.assertEqual(day.surplus_kwh * day.deficit_kwh, 0)
                self.assert_close(
                    day.charge_added_kwh, min(eta_c * day.surplus_kwh, k - previous),
                )
                self.assert_close(
                    day.battery_delivered_kwh, min(day.deficit_kwh, eta_d * previous),
                )
                self.assert_close(
                    day.end_charge_kwh,
                    previous + day.charge_added_kwh - day.battery_delivered_kwh / eta_d,
                )
                self.assert_close(day.unserved_kwh, day.deficit_kwh - day.battery_delivered_kwh)
                if k == 0:
                    self.assertEqual(day.unserved_kwh, day.deficit_kwh)
                previous = day.end_charge_kwh

    def test_outage_requires_a_single_day_above_the_tolerance(self):
        self.assertFalse(has_outage([TOLERANCE, TOLERANCE], tolerance_kwh=TOLERANCE))
        self.assertTrue(has_outage([0.0, 2 * TOLERANCE], tolerance_kwh=TOLERANCE))

    def test_mismatched_trajectories_are_not_silently_truncated(self):
        case = {**WITH_STORAGE, "demand_kwh": WITH_STORAGE["demand_kwh"][:-1]}
        with self.assertRaises(ValueError):
            self.trajectory(case)

    def test_initial_charge_must_fit_in_the_battery(self):
        case = {**WITHOUT_STORAGE, "initial_charge_kwh": WITH_STORAGE["initial_charge_kwh"]}
        with self.assertRaisesRegex(ValueError, "initial_charge_kwh"):
            self.trajectory(case)
