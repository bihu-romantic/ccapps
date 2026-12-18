# scenario9 change-priority = delete+insert same order @ 20261104_100748
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` (same name)
- priority → 100
- path: DELETE ops+demand → INSERT same demand; `local_deleted_demands`=`local_new_demands`=该单; insert_candidates=1 (与增删订单同一框架)

## L1 (exit=0, 4.8s)
- log: `local_test_order_change_prio_L1_20261104_100748.log`
- prep: `saved=item=01.04.00094B qty=20 old_prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=0|due=2026-10-16|delay=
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

## L2 (exit=0, 8.9s)
- log: `local_test_order_change_prio_L2_20261104_100748.log`
- prep: `saved=item=01.04.00094B qty=20 old_prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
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

## L3 (exit=0, 7.0s)
- log: `local_test_order_change_prio_L3_20261104_100748.log`
- prep: `saved=item=01.04.00094B qty=20 old_prio=10 planned=20 delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=0|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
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
