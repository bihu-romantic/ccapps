import unittest
from datetime import date

from ccAPPSdb.safetystock.forecastplan import project_series, rollup_plans


class ForecastPlanTests(unittest.TestCase):
    def test_flat_history_uses_single_exponential(self):
        monthly = {date(2020, month, 1): 10 for month in range(1, 13)}
        monthly[date(2021, 1, 1)] = 10
        buckets, meta = project_series(monthly, date(2021, 2, 1), horizon=3, history_months=36)
        future = [bucket for bucket in buckets if bucket["start"] >= "2021-02-01"]
        self.assertEqual(meta["calculated_method"], "single exponential")
        self.assertEqual(len(future), 3)
        self.assertAlmostEqual(future[0]["forecasttotal"], 10, places=4)
        self.assertIsNone(future[0]["orderstotal"])

    def test_seasonal_peak_repeats_next_year(self):
        monthly = {}
        for year in (2018, 2019, 2020):
            for month in range(1, 13):
                monthly[date(year, month, 1)] = 40 if month == 6 else 5
        buckets, meta = project_series(monthly, date(2021, 2, 1))
        june = next(bucket for bucket in buckets if bucket["start"] == "2021-06-01")
        self.assertEqual(meta["calculated_method"], "seasonal")
        self.assertEqual(june["forecastbaseline"], 40)
        self.assertEqual(june["forecasttotal"], 40)

    def test_downstream_plans_roll_up_to_an_empty_origin(self):
        def bucket(total):
            return {
                "start": "2021-02-01",
                "end": "2021-03-01",
                "orderstotal": None,
                "ordersopen": None,
                "ordersadjustment": None,
                "forecastbaseline": total,
                "forecastoverride": None,
                "forecasttotal": total,
                "forecastnet": total,
            }

        series = {
            ("球", "Brussels"): {"forecast_plan": [bucket(40)], "forecasts": []},
            ("球", "Paris"): {"forecast_plan": [bucket(30)], "forecasts": []},
        }
        rolled = rollup_plans(
            series, lambda key: ("球", "RDC") if key[1] != "RDC" else None
        )
        self.assertEqual(rolled[("球", "Brussels")]["forecast_plan"][0]["forecasttotal"], 40)
        self.assertEqual(rolled[("球", "RDC")]["forecast_plan"][0]["forecasttotal"], 70)
        self.assertEqual(rolled[("球", "RDC")]["forecasts"][0]["calculated_method"], "aggregate")


if __name__ == "__main__":
    unittest.main()
