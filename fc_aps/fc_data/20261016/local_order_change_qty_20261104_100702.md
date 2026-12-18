# scenario9 change-qty = delete+insert same order @ 20261104_100702
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` (same name)
- quantity: 20 → 40
- path: DELETE ops+demand → INSERT same demand; `local_deleted_demands`=`local_new_demands`=该单; insert_candidates=1 (凡改都走删+增)

## L1 (exit=0, 4.6s, pass=False)
- log: `local_test_order_change_qty_L1_20261104_100702.log`
- prep: `saved=item=01.04.00094B old_qty=20 prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|prio=10|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16|delay=
```
- ops:
```
(none)
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP local fixed level=1 trigger unresolved; restoring snapshot
INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}
INFO Rolled back CP candidate expansion (applied=0 local_ok=False)
INFO CP local trigger unresolved (applied=0); skipping plan export (noexport=1)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100706.log
CP local reschedule (重调度): type=order level=1 explicit affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=58 bom_expanded_roots=69 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: fail (no exported assignments) type=order
```

## L2 (exit=0, 15.4s, pass=True)
- log: `local_test_order_change_qty_L2_20261104_100702.log`
- prep: `saved=item=01.04.00094B old_qty=20 prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|prio=10|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=85 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (85 assignments applied)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100714.log
CP local reschedule (重调度): type=order level=2 explicit affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=58 bom_expanded_roots=69 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=order applied=85 named=1 incomplete=0 named_late=0 window_late=0 ok
```

## L3 (exit=0, 15.1s, pass=True)
- log: `local_test_order_change_qty_L3_20261104_100702.log`
- prep: `saved=item=01.04.00094B old_qty=20 prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|prio=10|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (87 assignments applied)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100733.log
CP local outcome: type=order applied=87 named=1 incomplete=0 named_late=0 window_late=0 ok
```
