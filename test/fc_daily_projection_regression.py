"""Inventory report: uncovered orders, due dates and no double deduction."""
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.fc_daily_projection import raw_workshop_projection,fulfillment_events,inventory_events,project_days

START=datetime(2026,10,16,8)
class ProjectionTests(unittest.TestCase):
    def demand(self,name='order',qty=10,due=None,status='open'):
        return dict(name=name,category="预警",quantity=qty,due=due or START+timedelta(hours=4),status=status,item_id='item',location_id='factory')
    def flow(self,qty,date=None,kind='MO',demand=None):
        return dict(quantity=qty,flowdate=date or START+timedelta(hours=2),type=kind,demand_id=demand,item_id='item',location_id='factory',operationplan_id='plan')
    def run_projection(self,stock=0,flows=(),demands=()):
        return project_days(stock,inventory_events(flows,demands,START).get(('item','factory'),[]),START)
    def run_fulfillment(self,stock=0,flows=(),demands=()):
        return project_days(stock,fulfillment_events(flows,demands,START).get(('item','factory'),[]),START)
    def test_unplanned_order_still_exposes_shortage(self):
        self.assertEqual(self.run_projection(stock=4,demands=[self.demand()])[0]['closing'],-6)
    def test_delivery_does_not_double_count_demand(self):
        d=self.demand();rows=self.run_projection(flows=[self.flow(10),self.flow(-10,kind='DLVR',demand='order')],demands=[d])
        self.assertEqual(rows[0]['closing'],0);self.assertEqual(rows[0]['due_demand'],10)
    def test_late_receipt_does_not_cover_previous_day(self):
        rows=self.run_projection(flows=[self.flow(10,START+timedelta(days=1,hours=1))],demands=[self.demand()])
        self.assertEqual([x['closing'] for x in rows],[-10,0,0])
    def test_manufacturing_consumption_and_transfer_are_deducted(self):
        rows=self.run_projection(stock=20,flows=[self.flow(-3),self.flow(-2,kind='DO')],demands=[self.demand()])
        self.assertEqual(rows[0]['movement_out'],5);self.assertEqual(rows[0]['closing'],5)
    def test_closed_demand_shipment_is_not_removed(self):
        rows=self.run_projection(stock=10,flows=[self.flow(-4,kind='DLVR',demand='old')],demands=[self.demand(name='old',qty=4,status='closed')])
        self.assertEqual(rows[0]['closing'],6)
    def test_boundaries_and_simultaneous_events(self):
        rows=self.run_projection(flows=[self.flow(10,START+timedelta(days=1)),self.flow(2,START+timedelta(days=3))],demands=[self.demand(due=START+timedelta(days=1))])
        self.assertEqual([x['closing'] for x in rows],[0,0,2]);self.assertEqual(rows[1]['minimum'],0)
    def test_earlier_stock_flow_is_not_counted_twice(self):
        rows=self.run_projection(stock=5,flows=[self.flow(5,START-timedelta(days=1)),self.flow(5,kind='STCK')])
        self.assertEqual(rows[0]['closing'],5)
    def test_intraday_shortage_is_retained_for_review(self):
        rows=self.run_projection(flows=[self.flow(10,START+timedelta(hours=10))],demands=[self.demand()])
        self.assertEqual(rows[0]['closing'],0);self.assertEqual(rows[0]['minimum'],-10)
    def test_decimal_quantities_are_preserved(self):
        rows=self.run_projection(stock=Decimal('0.3'),demands=[self.demand(qty=Decimal('0.1'))])
        self.assertEqual(rows[0]['closing'],Decimal('0.2'))
    def test_fulfillment_is_stock_plus_production_minus_due(self):
        rows=self.run_fulfillment(
            stock=100,
            flows=[self.flow(40),self.flow(-15),self.flow(-8,kind='DO')],
            demands=[self.demand(qty=120)],
        )
        self.assertEqual(rows[0]['receipts'],40)
        self.assertEqual(rows[0]['movement_out'],0)
        self.assertEqual(rows[0]['due_demand'],120)
        self.assertEqual(rows[0]['closing'],20)
    def test_fulfillment_negative_means_cannot_cover_due(self):
        rows=self.run_fulfillment(stock=10,flows=[self.flow(5)],demands=[self.demand(qty=30)])
        self.assertEqual(rows[0]['closing'],-15)
    def test_due_gap_keeps_same_day_production_when_no_due(self):
        rows=self.run_fulfillment(stock=0,flows=[self.flow(864)])
        self.assertEqual(rows[0]['minimum'],0)
        self.assertEqual(rows[0]['closing'],864)
        self.assertEqual(rows[0]['due_gap'],864)
    def test_due_gap_keeps_shortage_when_due_before_production(self):
        rows=self.run_fulfillment(
            stock=0,
            flows=[self.flow(260,START+timedelta(hours=10))],
            demands=[self.demand(qty=160,due=START+timedelta(hours=1))],
        )
        self.assertEqual(rows[0]['closing'],100)
        self.assertEqual(rows[0]['due_gap'],-160)

    def test_unfinished_is_not_a_due_withdrawal(self):
        order = dict(self.demand(qty=40), category="未入库")
        rows = self.run_fulfillment(demands=[order])
        self.assertEqual(rows[0]["due_demand"], 0)
        self.assertEqual(rows[0]["due_gap"], 0)

    def test_unfinished_receipt_only_when_finished(self):
        order = dict(self.demand(qty=40, due=START-timedelta(days=1)), category="未入库")
        rows = self.run_fulfillment(flows=[self.flow(40, START+timedelta(hours=52))],
                                    demands=[order])
        self.assertEqual([r["closing"] for r in rows], [0, 0, 40])

    def test_only_net_alarm_deducted(self):
        alarm = dict(self.demand(qty=5), description="已扣除同物料未入库需求4")
        order = dict(self.demand("task", 10), category="未入库")
        rows = self.run_fulfillment(stock=8, demands=[alarm, order])
        self.assertEqual(rows[0]["due_demand"], 5)
        self.assertEqual(rows[0]["due_gap"], 3)

    def test_raw_reservation_and_alarm_are_distinct(self):
        parts, events = raw_workshop_projection(
            [("item","A",1,0,114)], [("item","A","2026/10/16",105)],
            [self.flow(-105,kind="DLVR"), self.flow(24,START+timedelta(hours=17))],
            START, "factory")
        key = ("item","factory")
        c = parts[key]
        day = project_days(c["immediate"]+c["finished"]-c["reserved"],events[key],START)[0]
        self.assertEqual((day["due_gap"],day["closing"]),(-194,-194))

    def test_raw_mo_receipt_and_consumption(self):
        _, events = raw_workshop_projection([],[],[self.flow(300),self.flow(-300),
            self.flow(300,kind="STCK")],START,"factory")
        day = project_days(0,events["item","factory"],START)[0]
        self.assertEqual((day["receipts"],day["movement_out"],day["closing"]),(300,300,0))

    def test_raw_alarm_preserves_due_before_unfinished_receipt(self):
        _, events = raw_workshop_projection([], [("item","A","2026/10/16",40)],
            [self.flow(40,START+timedelta(hours=60))],START,"factory")
        days = project_days(0,events["item","factory"],START)
        self.assertEqual([d["due_gap"] for d in days],[-40,-40,0])

    def test_raw_shift_boundary_receipt_before_next_shift_issue(self):
        cutoff = START+timedelta(days=1)
        _, events = raw_workshop_projection([],[],[self.flow(60,cutoff),
            self.flow(-60,cutoff)], START,"factory")
        days = project_days(0,events["item","factory"],START)
        self.assertEqual([d["closing"] for d in days],[60,0,0])
        self.assertEqual(days[1]["opening"],60)

    def test_ship_date_includes_exact_0800_completion(self):
        for day in range(1, 4):
            cutoff = START + timedelta(days=day)
            for seconds, gap in [(0,0),(1,-40)]:
                _, events = raw_workshop_projection([], [("item","A",f"2026/10/{15+day}",40)],
                    [self.flow(40,cutoff+timedelta(seconds=seconds)), self.flow(-3,cutoff)],START,"factory")
                values = events["item","factory"]
                self.assertEqual(values[0][0], cutoff)
                result = project_days(0,values,START)
                self.assertEqual(result[day-1]["due_gap"],gap)
                self.assertEqual(result[day-1]["closing"],gap)

if __name__=='__main__':unittest.main()
