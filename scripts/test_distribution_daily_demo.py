"""Regression checks for the scenario 2 weekly-to-daily fixture."""
import json
import unittest
from datetime import datetime, timedelta
from decimal import Decimal

from scripts.prepare_distribution_daily_demo import SOURCE, daily_records


class DistributionWeeksTest(unittest.TestCase):
    def test_calendar_and_totals(self):
        records = json.loads(SOURCE.read_text())
        rebuilt, totals = daily_records(records)
        self.assertEqual(records, rebuilt)
        self.assertEqual(len(totals), 3294)
        self.assertTrue(all(t["quantity"] == t["daily_sum"] for t in totals))
        sales = [r["fields"] for r in rebuilt if r["model"] == "input.demand"]
        self.assertEqual(len(sales), 23058)
        self.assertEqual(sum(Decimal(r["quantity"]) for r in sales), 13976)
        anchor = datetime(2026, 11, 23)
        self.assertEqual(
            {datetime.fromisoformat(r["due"]) for r in sales},
            {anchor - timedelta(days=i) for i in range(1, 1121)},
        )

    def test_mixed_sunday_and_monday_week_labels(self):
        rows = [{"model": "common.parameter", "pk": "currentdate",
                 "fields": {"value": "2026-11-23 00:00:00"}}]
        for label, due, quantity in [
            ("15年第08周", "2020-02-23", 12),
            ("15年第09周", "2020-03-02", 7),
        ]:
            rows.append({"model": "input.demand", "pk": label,
                         "fields": {"status": "closed", "due": due, "quantity": quantity}})
        daily, totals = daily_records(rows)
        self.assertEqual([t["daily_sum"] for t in totals], [12, 7])
        self.assertEqual(
            [datetime.fromisoformat(r["fields"]["due"]) for r in daily[1:]],
            [datetime(2026, 11, 9) + timedelta(days=i) for i in range(14)],
        )
