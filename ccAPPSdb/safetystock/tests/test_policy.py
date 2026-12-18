import math
import unittest
from datetime import date, timedelta
from ccAPPSdb.safetystock.policy import (
    calculate,
    compile_segment,
    demand_stats,
    matches,
    validate_parameters,
)


class PolicyMathTests(unittest.TestCase):
    def test_short_history_is_not_padded_to_the_window(self):
        end = date(2021, 2, 1)
        window_start = end - timedelta(days=365)
        first = date(2021, 1, 22)
        mean, deviation, days = demand_stats(
            {first: 100, date(2021, 1, 27): 50}, first, window_start, end
        )
        self.assertEqual(days, 10)
        self.assertAlmostEqual(mean, 15)
        full_mean, _, full_days = demand_stats(
            {window_start: 10}, date(2018, 1, 1), window_start, end
        )
        self.assertEqual(full_days, 365)
        self.assertAlmostEqual(full_mean, 10 / 365)
        self.assertEqual(demand_stats({}, None, window_start, end), (0.0, 0.0, 0))
        one_day = date(2021, 1, 31)
        mean, deviation, days = demand_stats({one_day: 8}, one_day, window_start, end)
        self.assertEqual((days, deviation), (1, 0.0))
        self.assertAlmostEqual(mean, 8)

    def test_eoq_and_uncertainty(self):
        result = calculate(
            12000 / 365, 3, 5, 50, {"fixed_order_cost": 100, "holding_cost": 0.2}
        )
        self.assertAlmostEqual(result["roq"], math.sqrt(240000), places=5)
        self.assertAlmostEqual(result["ss"], 1.64485362695 * 3 * math.sqrt(5), places=5)

    def test_review_interval_lengthens_the_protection_period(self):
        base = calculate(10, 4, 7, 20, {})
        weekly = calculate(10, 4, 7, 20, {}, review_days=7)
        self.assertEqual(weekly["review_days"], 7)
        self.assertAlmostEqual(weekly["ss"], base["ss"] * math.sqrt(2), places=5)
        self.assertAlmostEqual(weekly["little_s"], weekly["ss"], places=5)
        self.assertAlmostEqual(
            weekly["big_s"], weekly["little_s"] + weekly["roq"], places=5
        )
        self.assertAlmostEqual(weekly["roq"], base["roq"], places=5)

    def test_supply_variation(self):
        baseline = calculate(10, 3, 5, 50, {})
        variable = calculate(10, 3, 5, 50, {"leadtime_deviation": 2})
        self.assertGreater(variable["ss"], baseline["ss"])

    def test_mrp_protects_review_interval_without_repeating_mean_demand(self):
        for gap in (0, 1, 3, 4, 7):
            with self.subTest(gap=gap):
                params = {"replenishment_mode": 1, "leadtime_deviation": 2}
                result = calculate(10, 4, 7, 20, params, review_days=gap)
                expected = 1.64485362695 * math.sqrt((7 + gap) * 4**2 + 10**2 * 2**2)
                self.assertAlmostEqual(result["ss"], expected, places=5)
                self.assertEqual(result["little_s"], result["ss"])
                self.assertAlmostEqual(result["big_s"], expected + result["roq"], places=5)
                params["replenishment_mode"] = 2
                self.assertEqual(
                    result["ss"], calculate(10, 4, 7, 20, params, review_days=gap)["ss"]
                )

    def test_published_bound_rules_and_maximum_wins(self):
        result = calculate(
            10,
            0,
            5,
            50,
            {"ss_min_qty": 100, "ss_min_poc": 2, "ss_max_qty": 5, "ss_max_poc": 1},
        )
        self.assertEqual(result["ss"], 10)

    def test_zero_is_an_explicit_upper_bound(self):
        self.assertEqual(calculate(10, 3, 5, 50, {"ss_max_qty": 0})["ss"], 0)

    def test_do_not_stock(self):
        result = calculate(10, 3, 5, 50, {"do_not_stock": 1})
        self.assertEqual((result["ss"], result["roq"]), (0, 1))

    def test_zero_cost_has_explanation(self):
        result = calculate(10, 3, 5, 0, {"roq_min_qty": 20})
        self.assertEqual(result["roq"], 20)
        self.assertTrue(result["warnings"])

    def test_native_constraint_errors_are_page_validation_errors(self):
        for params, message in (
            ({"ss_min_qty": 10, "storage_capacity": 1}, "容量"),
            ({"roq_max_qty": 5, "order_minimum": 10}, "批量"),
            ({"roq_min_qty": 10, "storage_capacity": 5}, "容量"),
        ):
            with (
                self.subTest(params=params),
                self.assertRaisesRegex(ValueError, message),
            ):
                calculate(10, 0, 5, 10, params)

    def test_invalid_configuration(self):
        for config in (
            {"service_level": 100},
            {"roq_min_qty": -1},
            {"holding_cost": float("nan")},
            {"unknown": 2},
        ):
            with self.assertRaises(ValueError):
                validate_parameters(config)

    def test_segment_cost_and_location(self):
        predicate = compile_segment("item.cost <= 20 AND location.name = 'Paris'")
        self.assertTrue(matches(predicate, {"item.cost": 15, "location.name": "Paris"}))
        self.assertFalse(
            matches(predicate, {"item.cost": 30, "location.name": "Paris"})
        )
        self.assertFalse(
            matches(predicate, {"item.cost": None, "location.name": "Paris"})
        )

    def test_like(self):
        self.assertTrue(
            matches(
                compile_segment("location.name like '%shop%'"),
                {"location.name": "Tennis shop Paris"},
            )
        )

    def test_no_sql_execution(self):
        for query in (
            "1=1",
            "item.cost=2; drop table item",
            "item.cost=2 OR 1=1",
            "item.password='x'",
            "item.cost=2 AND ",
        ):
            with self.assertRaises(ValueError):
                compile_segment(query)


if __name__ == "__main__":
    unittest.main()
