import unittest
from datetime import date, timedelta

from ccAPPSdb.safetystock.balance import build_balance, cover_days, plan_horizon_days


class BalanceTests(unittest.TestCase):
    def test_daily_horizon_presets_and_default(self):
        self.assertEqual(plan_horizon_days(None),30)
        self.assertEqual(plan_horizon_days('default'),30)
        for days in (7,15,30,60,90):
            with self.subTest(days=days):
                result=build_balance(20,5,[],[],[],date(2026,11,23),days=days)
                self.assertEqual(result['granularity'],'day')
                self.assertEqual(len(result['periods']),days)
                self.assertEqual(result['days'],result['periods'])
                self.assertEqual(result['window_end'],str(date(2026,11,23)+timedelta(days=days)))

    def test_daily_balance_preserves_shortage_before_late_receipt(self):
        flows=[{'date':'2026-11-24T10:00:00','quantity':-25,'type':'DO','status':'confirmed'},
               {'date':'2026-11-25T08:00:00','quantity':30,'type':'PO','status':'proposed'},
               {'date':'2026-11-26T00:00:00','quantity':999,'type':'PO','status':'confirmed'}]
        result=build_balance(20,10,flows,[],[],date(2026,11,23),days=3)
        self.assertEqual([d['ending'] for d in result['periods']],[20,-5,25])
        self.assertTrue(result['periods'][1]['short'])
        self.assertEqual(result['pipeline']['po_confirmed'],0)
        self.assertEqual(result['pipeline']['po_proposed'],30)
        for period in result['periods']:
            self.assertEqual(period['ending'],period['opening']+period['produced_confirmed']+period['produced_proposed']-period['consumed_confirmed']-period['consumed_proposed'])

    def test_invalid_daily_horizon_is_rejected(self):
        for value in ('0','-1','7.5','366','nan',True):
            with self.subTest(value=value),self.assertRaises(ValueError):
                plan_horizon_days(value)

    def test_orders_and_forecasts_do_not_repeat_material_consumption(self):
        buckets = [{"start": "2021-02-01", "end": "2021-03-01", "forecasttotal": 28}]
        result = build_balance(
            10,
            4,
            [
                {
                    "date": "2021-02-02",
                    "quantity": -6,
                    "type": "DLVR",
                    "status": "proposed",
                }
            ],
            buckets,
            [{"date": "2021-02-02", "quantity": 6}],
            date(2021, 2, 1),
            weeks=2,
        )
        self.assertEqual(result["basis"], "plan_transactions")
        self.assertEqual([w["ending"] for w in result["weeks"]], [4, 4])
        self.assertEqual(result["weeks"][0]["consumed_proposed"], 6)
        self.assertEqual(result["weeks"][0]["forecast"], 0)
        self.assertEqual(result["weeks"][0]["order_backlog"], 0)

    def test_stock_movements_share_the_window_and_exclude_closed_and_opening(self):
        flows = [
            {"date": "2021-02-01", "quantity": 10, "type": "PO", "status": "confirmed"},
            {"date": "2021-02-03", "quantity": 5, "type": "PO", "status": "proposed"},
            {"date": "2021-02-04", "quantity": -8, "type": "MO", "status": "approved"},
            {"date": "2021-02-01", "quantity": 100, "type": "STCK", "status": "closed"},
            {"date": "2021-02-05", "quantity": 100, "type": "PO", "status": "closed"},
            {"date": "2021-02-08", "quantity": 999, "type": "PO", "status": "proposed"},
        ]
        result = build_balance(20, 5, flows, [], [], date(2021, 2, 1), weeks=1)
        week = result["weeks"][0]
        self.assertEqual(week["ending"], 27)
        self.assertEqual(week["transaction_count"], 3)
        self.assertEqual(result["pipeline"]["po_confirmed"], 10)
        self.assertEqual(result["pipeline"]["po_proposed"], 5)
        self.assertEqual(result["window_end"], "2021-02-08")

    def test_proposed_receipt_is_not_counted_as_confirmed(self):
        balance = build_balance(
            25,
            90,
            [
                {
                    "date": "2021-02-08",
                    "quantity": 100,
                    "type": "PO",
                    "status": "proposed",
                }
            ],
            [],
            [],
            date(2021, 2, 1),
            weeks=2,
            use_forecast=False,
        )
        self.assertEqual(balance["pipeline"]["po_proposed"], 100)
        self.assertEqual(balance["pipeline"]["po_confirmed"], 0)
        self.assertEqual(balance["weeks"][0]["ending"], 25)
        self.assertEqual(balance["weeks"][1]["produced_proposed"], 100)
        self.assertEqual(balance["weeks"][1]["ending"], 125)

    def test_distribution_outflow_is_not_also_charged_as_forecast(self):
        buckets = [{"start": "2021-02-01", "end": "2021-03-01", "forecasttotal": 116}]
        balance = build_balance(
            25,
            98,
            [
                {
                    "date": "2021-02-03",
                    "quantity": -40,
                    "type": "DO",
                    "status": "proposed",
                }
            ],
            buckets,
            [],
            date(2021, 2, 1),
            weeks=1,
            use_forecast=False,
        )
        week = balance["weeks"][0]
        self.assertEqual(week["forecast"], 0)
        self.assertEqual(week["consumed_proposed"], 40)
        self.assertEqual(week["ending"], -15)
        self.assertEqual(balance["pipeline"]["do_proposed"], 0)
        self.assertTrue(week["short"])

    def test_cover_uses_forecast_then_falls_back_to_the_mean(self):
        buckets = [{"start": "2021-02-01", "end": "2021-02-11", "forecasttotal": 20}]
        self.assertAlmostEqual(cover_days(5, buckets, 3, date(2021, 2, 1)), 2.5)
        self.assertAlmostEqual(cover_days(25, buckets, 3, date(2021, 2, 1)), 10 + 5 / 3)
        self.assertAlmostEqual(cover_days(25, [], 3, date(2021, 2, 1)), 25 / 3)
        self.assertEqual(cover_days(0, buckets, 3, date(2021, 2, 1)), 0)
        self.assertIsNone(cover_days(25, [], 0, date(2021, 2, 1)))
        shipped = cover_days(
            25,
            [],
            3,
            date(2021, 2, 1),
            flows=[{"date": "2021-02-04", "quantity": -25}],
        )
        self.assertAlmostEqual(shipped, 4)

    def test_cover_retains_first_bucket_precedence(self):
        buckets=[{'start':'2026-11-23','end':'2026-12-03','forecasttotal':10},
                 {'start':'2026-11-23','end':'2026-12-03','forecasttotal':1000}]
        self.assertEqual(cover_days(5,buckets,1,'2026-11-23'),5)
        buckets[0]['forecasttotal']=0
        self.assertEqual(cover_days(5,buckets,2,'2026-11-23'),2.5)

    def test_cover_combines_forecast_orders_and_outgoing_shipments(self):
        buckets=[{'start':'2026-11-23','end':'2026-12-03','forecasttotal':10}]
        sales=[{'date':'2026-11-24','quantity':3}]
        flows=[{'date':'2026-11-23','quantity':500},{'date':'2026-11-24','quantity':-2}]
        self.assertEqual(cover_days(8,buckets,1,'2026-11-23',sales,flows),3)

    def test_cover_accepts_date_objects_and_ignores_time_of_day(self):
        from datetime import datetime
        buckets=[{'start':date(2026,11,23),'end':datetime(2026,11,24,18),'forecasttotal':2}]
        self.assertEqual(cover_days(1,buckets,0,datetime(2026,11,23,12)),.5)

    def test_cover_keeps_mean_fallback_after_sparse_demand(self):
        sales=[{'date':'2026-12-03','quantity':1}]
        self.assertEqual(cover_days(2,[],1,'2026-11-23',sales,horizon=30),12)
        self.assertEqual(cover_days(2,[],1,'2026-11-23',sales,horizon=0),2)

    def test_cover_excludes_forecast_outside_window(self):
        buckets=[{'start':'2026-11-22','end':'2026-11-23','forecasttotal':100},
                 {'start':'2026-11-30','end':'2026-12-01','forecasttotal':100}]
        self.assertIsNone(cover_days(2,buckets,0,'2026-11-23',horizon=7))
