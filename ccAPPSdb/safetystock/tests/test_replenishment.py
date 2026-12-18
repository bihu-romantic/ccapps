import unittest

from datetime import date

from ccAPPSdb.safetystock.replenishment import (
    normalize_weekdays,
    review_gaps,
    review_interval_on,
    solver_buffer_name,
    weekday_text,
    attach_calendar,
)


class ReplenishmentCalendarTests(unittest.TestCase):
    def test_review_binding_preserves_work_calendar_and_visits_alternates(self):
        from types import SimpleNamespace

        original = object()
        purchase = type("operation_itemsupplier", (), {})()
        purchase.available = original
        transfer = type("operation_itemdistribution", (), {})()
        transfer.available = original
        manufacturing = type("operation_fixed_time", (), {})()
        alternate = type("operation_alternate", (), {})()
        alternate.suboperations = [SimpleNamespace(operation=op) for op in
                                   (purchase, transfer, manufacturing)]
        attach_calendar(alternate, object(), ["monday", "thursday"])
        for op in (purchase, transfer):
            self.assertIs(op.available, original)
            self.assertEqual(op.inventory_review_weekdays, 2 | 16)
        self.assertFalse(hasattr(manufacturing, "inventory_review_weekdays"))

    def test_weekdays_keep_calendar_order_and_reject_empty(self):
        self.assertEqual(
            normalize_weekdays(["friday", "monday", "friday"]),
            ["monday", "friday"],
        )
        self.assertEqual(weekday_text(["monday", "friday"]), "周一、周五")
        with self.assertRaises(ValueError):
            normalize_weekdays([])
        with self.assertRaises(ValueError):
            normalize_weekdays(["holiday"])

    def test_review_interval_follows_the_calendar_segment(self):
        self.assertEqual(review_gaps([]), [1, 1, 1, 1, 1, 1, 1])
        self.assertEqual(review_gaps(["monday"]), [7])
        self.assertEqual(review_interval_on(["monday"], date(2021, 2, 3)), 7)
        weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday"]
        self.assertEqual(review_gaps(weekdays), [1, 1, 1, 1, 3])
        self.assertEqual(review_interval_on(weekdays, date(2021, 2, 1)), 1)
        self.assertEqual(review_interval_on(weekdays, date(2021, 2, 5)), 3)
        self.assertEqual(review_interval_on(weekdays, date(2021, 2, 7)), 3)
        self.assertEqual(review_gaps(["monday", "thursday"]), [3, 4])
        self.assertEqual(review_interval_on(["monday", "thursday"], date(2021, 2, 1)), 3)
        self.assertEqual(review_interval_on(["monday", "thursday"], date(2021, 2, 4)), 4)
        self.assertEqual(
            review_gaps(
                [
                    "monday",
                    "tuesday",
                    "wednesday",
                    "thursday",
                    "friday",
                    "saturday",
                    "sunday",
                ]
            ),
            [1, 1, 1, 1, 1, 1, 1],
        )

    def test_solver_buffer_name_matches_the_loader(self):
        self.assertEqual(
            solver_buffer_name("球", "成品仓", "", "make to stock"),
            "球 @ 成品仓",
        )
        self.assertEqual(
            solver_buffer_name("球", "成品仓", "B1", "make to order"),
            "球 @ B1 @ 成品仓",
        )
        self.assertEqual(
            solver_buffer_name("球", "成品仓", "B1", "make to stock"),
            "球 @ 成品仓",
        )
