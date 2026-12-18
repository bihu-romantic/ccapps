from datetime import date, timedelta
from unittest import TestCase

from ccAPPSdb.safetystock.balance import build_balance
from ccAPPSdb.safetystock.distribution_demand import (
    AUTO,
    FORECAST,
    HISTORY,
    ORDERS,
    daily_plan,
    resolve_mode,
)
from ccAPPSdb.safetystock.policy import validate_parameters


class DistributionDemandTests(TestCase):
    start = date(2026, 11, 23)
    tomorrow = start + timedelta(days=1)

    def test_zero_and_missing_forecast_are_distinct(self):
        result = daily_plan(self.start, 2, AUTO, 5, {}, {self.start})
        self.assertEqual(result["history"], {str(self.tomorrow): 5})
        self.assertFalse(daily_plan(self.start, 2, AUTO, 5, {}, True)["history"])

    def test_orders_consume_history_per_day(self):
        orders = {self.start: 2, self.tomorrow: 7}
        for mode in (HISTORY, AUTO):
            plan = daily_plan(self.start, 2, mode, 5, orders, set())
            self.assertEqual(plan["history"], {str(self.start): 3})

    def test_explicit_modes(self):
        for mode in (FORECAST, ORDERS):
            self.assertFalse(daily_plan(self.start, 2, mode, 5, {}, set())["history"])
        plan = daily_plan(self.start, 1, HISTORY, 5, {}, True)
        self.assertEqual(plan["history"], {str(self.start): 5})
        self.assertFalse(plan["use_forecast"])
        self.assertTrue(daily_plan(self.start, 1, FORECAST, 5, {}, set())["warning"])

    def test_order_driven_and_upstream(self):
        self.assertFalse(daily_plan(self.start, 1, AUTO, 5, {}, set(), True)["history"])
        hub = daily_plan(self.start, 1, AUTO, 0, {}, set(), upstream=True)
        self.assertFalse(hub["history"])
        self.assertFalse(hub["warning"])
        self.assertTrue(daily_plan(self.start, 1, AUTO, 0, {}, set())["warning"])

    def test_manual_overrides_legacy_and_validation(self):
        self.assertEqual(
            resolve_mode({"distribution_source": HISTORY}, None, ORDERS), HISTORY
        )
        self.assertEqual(resolve_mode({}, {"use_forecast": False}, 1), ORDERS)
        self.assertEqual(resolve_mode({}, None, FORECAST), FORECAST)
        for value in (-1, 1.5, 4):
            with self.assertRaises(ValueError):
                validate_parameters({"distribution_source": value})

    def test_history_is_projected_only(self):
        result = build_balance(
            20,
            5,
            [],
            [],
            [],
            self.start,
            days=1,
            requirements=[{"date": str(self.start) + "T00:00:00", "quantity": 3, "type": "history"}],
        )
        day = result["periods"][0]
        self.assertEqual(
            (day["history"], day["ending"], day["ledger_ending"]), (3, 17, 20)
        )
