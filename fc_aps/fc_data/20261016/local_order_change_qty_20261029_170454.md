# scenario9 change-qty = delete+insert same order @ 20261029_170454
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` (same name)
- quantity: 20 → 40
- path: DELETE ops+demand → INSERT same demand; `local_deleted_demands`=`local_new_demands`=该单; insert_candidates=1 (凡改都走删+增)

## L1 (exit=0, 127.3s, pass=True)
- log: `local_test_order_change_qty_L1_20261029_170454.log`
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
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/40), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 6 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=256 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=83 local_ok=True stage=solution_applied schedule_problems={'overload': 10}
INFO Kept CP candidate expansion (83 assignments applied)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029170459.log
CP local reschedule (局部重调度): type=order level=1 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=67 level2_neighbors=2 bom_expanded_roots=91 hot_roots=158 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=order applied=83 named=1 incomplete=0 named_late=0 window_late=3 ok
```

## L2 (exit=1, 126.4s, pass=True)
- log: `local_test_order_change_qty_L2_20261029_170454.log`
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
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/40), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 6 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=256 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={'overload': 9}
INFO Kept CP candidate expansion (87 assignments applied)
EXIT:1
```
engine:
```
engine=CCAPPS_scenario9-20261029170710.log
CP local outcome: type=order applied=87 named=1 incomplete=0 named_late=0 window_late=0 ok
```

## L3 (exit=0, 127.0s, pass=True)
- log: `local_test_order_change_qty_L3_20261029_170454.log`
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
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/40), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 6 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=256 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={'overload': 12}
INFO Kept CP candidate expansion (87 assignments applied)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029170920.log
CP local outcome: type=order applied=87 named=1 incomplete=0 named_late=0 window_late=0 ok
```
