from unittest import TestCase

from django.core.management.base import CommandError

from ccAPPSdb.execute.management.commands.import_standard_dataset import (
    close_unfinished_coproducts,
)


class CoproductImportTest(TestCase):
    def setUp(self):
        self.driver = dict(name="FC_UNIN_A", item="A", location="plant",
                           operation="mold", status="open")
        self.follower = dict(name="FC_UNIN_B", item="B", location="plant",
                             coproduct_driver_item="A", quantity=5, status="open")
        self.alarm = dict(name="FC_ALARM_B", item="B", location="plant",
                          quantity=8, status="open")
        self.data = {"demands": [self.driver, self.follower, self.alarm]}

    def test_only_linked_unfinished_demand_is_closed(self):
        expected = [self.driver.copy(), dict(self.follower, status="closed"), self.alarm.copy()]
        for _ in range(2):
            close_unfinished_coproducts(self.data)
            self.assertEqual(self.data["demands"], expected)

    def test_do_not_hide_demand_if_driver_is_missing(self):
        self.driver["location"] = "other"
        with self.assertRaises(CommandError):
            close_unfinished_coproducts(self.data)
        self.assertEqual(self.follower["status"], "open")

    def test_unmarked_order_is_preserved(self):
        self.follower.pop("coproduct_driver_item")
        close_unfinished_coproducts(self.data)
        self.assertEqual(self.follower["status"], "open")
