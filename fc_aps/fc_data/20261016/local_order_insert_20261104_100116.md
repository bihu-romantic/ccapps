# scenario9 insert-order @ 20261104_100116
- insert: `TEST_LOCAL_ORDER_INSERT_20261016` item=`01.04.00094B` qty=40
- L1=lock-all; L2/L3 reschedule with insert candidates

## L1 (exit=0, 7.7s)
- log: `local_test_order_insert_L1_20261104_100116.log`
- demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=0|due=2026-10-16|delay=
```
- ops:
```
(none)
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 84 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP local fixed level=1 trigger unresolved; restoring snapshot
INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}
INFO Rolled back CP candidate expansion (applied=0 local_ok=False)
INFO CP local trigger unresolved (applied=0); skipping plan export (noexport=1)
EXIT:0
```

## L2 (exit=0, 15.0s)
- log: `local_test_order_insert_L2_20261104_100116.log`
- demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 84 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=86 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (86 assignments applied)
EXIT:0
```

## L3 (exit=0, 11.4s)
- log: `local_test_order_insert_L3_20261104_100116.log`
- demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 84 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 3 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=88 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (88 assignments applied)
EXIT:0
```
