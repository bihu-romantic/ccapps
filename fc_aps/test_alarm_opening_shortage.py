"""Scenario 7 carries reserved stock deficits into the first alarm once."""
import unittest
from unittest.mock import patch
import convert_fc_aps as converter


class OpeningShortageTest(unittest.TestCase):
    def test_date_order_and_organization(self):
        original = converter.rows
        code = "01.04.00166B"

        def rows(name):
            if name == "库存.xlsx":
                return [(code, "QYJG", 1, 3, 11), (code, "QY", 6, 2, 3)]
            if name == "报警表.xlsx":
                return [(code, "QYJG", "2026/10/17", 10),
                        (code, "QYJG", "2026/10/16", 12),
                        (code, "QY", "2026/10/16", 9)]
            return original(name)

        with patch.object(converter, "rows", rows):
            for cover, expected in [(True, 19), (False, 12)]:
                data = converter.build(include_alarm_demands=True,
                                       cover_opening_shortages=cover)["data"]
                actual = {d["name"][-5:]: d["quantity"] for d in data["demands"]
                          if d["category"] == "预警"}
                self.assertEqual(actual, {"00002":10, "00003":expected, "00004":4})


if __name__ == "__main__":
    unittest.main()
