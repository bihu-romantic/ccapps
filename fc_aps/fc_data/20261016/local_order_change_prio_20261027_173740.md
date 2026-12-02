# scenario9 change-priority (改单改优先级) @ 20261027_173740
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212`
- priority → 100 (qty unchanged)
- path: `cp.local_changed_demands` seed only (no insert-candidates / no local_new_demands)

## L1 (exit=0, 125.7s)
- log: `local_test_order_change_prio_L1_20261027_173740.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
- MO:
```
(none)
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=80 local_ok=False stage=solution_applied schedule_problems={'overload': 6}
EXIT:0
```

## L2 (exit=0, 5.5s)
- log: `local_test_order_change_prio_L2_20261027_173740.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
- MO:
```
(none)
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```

## L3 (exit=0, 5.7s)
- log: `local_test_order_change_prio_L3_20261027_173740.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
- MO:
```
(none)
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={'overload': 3}
EXIT:0
```
