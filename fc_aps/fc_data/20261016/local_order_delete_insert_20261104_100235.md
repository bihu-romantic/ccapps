# scenario9 delete+insert @ 20261104_100235
- delete: `FC_UNIN_QY_01.04.00978_SCQY2610000165_R00373`
- insert: `TEST_LOCAL_ORDER_INSERT_20261016` qty=40

## L1 (exit=0, 4.5s)
- log: `local_test_order_delins_L1_20261104_100235.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=0|due=2026-10-16|delay=
```
- insert ops:
```
(none)
```
- window ALARM ontime=0 late=17
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 13 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=257 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=257 owner_demand=
INFO CP candidate detail: ref=259 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=260 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=259 owner_demand=
INFO CP candidate detail: ref=261 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand= owner=262 owner_demand=
INFO CP candidate detail: ref=262 op=Replenish 01.04.00978 @ FC_FACTORY demand= owner= owner_demand=
INFO CP candidate detail: ref=263 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP local fixed level=1 trigger unresolved; restoring snapshot
INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}
INFO Rolled back CP candidate expansion (applied=0 local_ok=False)
INFO CP local trigger unresolved (applied=0); skipping plan export (noexport=1)
EXIT:0
```

## L2 (exit=0, 126.3s)
- log: `local_test_order_delins_L2_20261104_100235.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- insert ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08
```
- window ALARM ontime=17 late=0
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 13 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=257 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=257 owner_demand=
INFO CP candidate detail: ref=259 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=260 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=259 owner_demand=
INFO CP candidate detail: ref=261 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand= owner=262 owner_demand=
INFO CP candidate detail: ref=262 op=Replenish 01.04.00978 @ FC_FACTORY demand= owner= owner_demand=
INFO CP candidate detail: ref=263 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP result validation: applied=89 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (89 assignments applied)
EXIT:0
```

## L3 (exit=0, 126.1s)
- log: `local_test_order_delins_L3_20261104_100235.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00
```
- insert ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08
```
- window ALARM ontime=17 late=0
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 of 1 named demand(s)
INFO CP local insert: fenced 83 non-insert open/quote demand(s) during candidate MRP
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 13 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=257 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=257 owner_demand=
INFO CP candidate detail: ref=259 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=260 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=259 owner_demand=
INFO CP candidate detail: ref=261 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand= owner=262 owner_demand=
INFO CP candidate detail: ref=262 op=Replenish 01.04.00978 @ FC_FACTORY demand= owner= owner_demand=
INFO CP candidate detail: ref=263 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP result validation: applied=90 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (90 assignments applied)
EXIT:0
```
