"""Scenario 7 prior reservations and unfinished task coverage."""

from unittest import TestCase
from unittest.mock import patch
import build_scenario7_unin as builder
from datetime import datetime


class CoverageTests(TestCase):
    def demand(self, kind, org, qty, due):
        return dict(
            item="a",
            location="factory",
            name=f"FC_{kind}_{org}_a_{qty}",
            status="open",
            quantity=qty,
            due=due,
            priority=20,
        )

    def test_task_keeps_earliest_promise_and_org(self):
        task = self.demand("UNIN", "X", 16, "2027-05-01")
        early = self.demand("ALARM", "X", 10, "2026-10-17")
        later = self.demand("ALARM", "X", 8, "2026-10-18")
        other = self.demand("ALARM", "Y", 7, "2026-10-16")
        builder.net_alarm_demands_against_unfinished([later, task, early, other], {"a"})
        self.assertEqual(
            (task["quantity"], task["priority"], task["due"]), (16, 10, "2026-10-17")
        )
        self.assertEqual([d["quantity"] for d in (early, later, other)], [0, 2, 7])
        self.assertEqual(task["description"].count("承接"), 2)

    def test_no_double_release(self):
        task = self.demand("UNIN", "X", 6, "2026-10-16")
        debt = self.demand("DEBT", "X", 10, "2026-10-19")
        builder.net_alarm_demands_against_unfinished([task, debt], set())
        self.assertEqual(
            (task["due"], task["quantity"], debt["quantity"]), ("2026-10-16", 6, 4)
        )

    def test_exceptions_are_not_instant_supply(self):
        files = {
            "库存.xlsx": [[k, "X", 1, 0, 4] for k in "abcde"],
            "报警表.xlsx": [["a", "X", "2026/10/16", 2]],
            "物料.xlsx": [
                [k, "X", k, "", "产品外购" if k == "b" else "自制"] for k in "abcde"
            ],
        }
        data = {
            "operationResources": [
                dict(operation="FC_OP_" + k, quantity=1) for k in "abcd"
            ],
            "operations": [
                dict(name="FC_OP_" + k, duration_per=0 if k == "c" else 20)
                for k in "abcde"
            ],
            "operationMaterials": [
                dict(operation="FC_OP_" + k, item=k, quantity=1) for k in "abcde"
            ],
            "demands": [],
        }
        with patch.object(builder, "worksheet_rows", side_effect=files.get):
            rows = builder.opening_shortages(data, datetime(2026, 10, 19, 8))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [(d["item"], d["quantity"]) for d in data["demands"]], [("d", 3)]
        )

    def test_advance_only_linked_historical_release(self):
        start = datetime(2026, 10, 16, 8)
        later = "2026-10-18T12:00:00"
        gate = "CAL_UNIN_RELEASE_R00001"
        data = {
            "demands": [
                dict(
                    name="FC_UNIN_X_a_1",
                    status="open",
                    operation="parent",
                    description="承接FC_ALARM_X_a_1 10件",
                ),
                dict(
                    name="FC_UNIN_X_b_2",
                    status="open",
                    operation="ordinary",
                    description="承接FC_DEBT_X_b 10件",
                ),
            ],
            "operations": [
                dict(name="parent", available=gate, effective_start=later),
                dict(
                    name="child", owner="parent", available=gate, effective_start=later
                ),
                dict(
                    name="ordinary",
                    available="CAL_UNIN_RELEASE_R00002",
                    effective_start=later,
                ),
                dict(
                    name="real_gate",
                    owner="parent",
                    available="machine",
                    effective_start=later,
                ),
            ],
            "calendarBuckets": [
                dict(
                    calendar=gate,
                    priority=1,
                    startdate="2026-10-19",
                    starttime="08:00:00",
                    endtime="20:00:00",
                ),
                dict(calendar="machine", priority=1, startdate="2026-10-19"),
            ],
        }
        self.assertEqual(builder.advance_linked_tasks(data, start), {gate})
        self.assertEqual(
            [o["effective_start"] for o in data["operations"]],
            [start.isoformat(), start.isoformat(), later, later],
        )
        shift, machine = data["calendarBuckets"]
        self.assertEqual(
            (shift["startdate"], shift["starttime"], shift["endtime"]),
            ("2026-10-16", "08:00:00", "20:00:00"),
        )
        self.assertEqual(machine["startdate"], "2026-10-19")
