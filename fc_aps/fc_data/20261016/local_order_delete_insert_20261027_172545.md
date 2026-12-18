# scenario9 delete+insert @ 20261027_172545
- delete: `FC_UNIN_QY_01.04.00978_SCQY2610000165_R00373`
- insert: `TEST_LOCAL_ORDER_INSERT_20261016` qty=40

## L1 (exit=1, 4.9s)
- log: `local_test_order_delins_L1_20261027_172545.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=2 days 08:10:39
```
- insert ops:
```
DLVR|qty=40|2026-10-19 08:10:38+08->2026-10-19 08:10:38+08
```
- window ALARM ontime=16 late=1
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600), TEST_LOCAL_ORDER_INSERT_20261016(0/40)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 8 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=258 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP result validation: applied=4 local_ok=False stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (4 assignments applied)
EXIT:1
```

## L2 (exit=1, 4.8s)
- log: `local_test_order_delins_L2_20261027_172545.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=2 days 08:10:39
```
- insert ops:
```
DLVR|qty=40|2026-10-19 08:10:38+08->2026-10-19 08:10:38+08
```
- window ALARM ontime=16 late=1
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600), TEST_LOCAL_ORDER_INSERT_20261016(0/40)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 8 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=258 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP result validation: applied=4 local_ok=False stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (4 assignments applied)
EXIT:1
```

## L3 (exit=1, 4.8s)
- log: `local_test_order_delins_L3_20261027_172545.log`
- deleted remaining: 0
- freed: `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- insert demand:
```
TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=2 days 08:10:39
```
- insert ops:
```
DLVR|qty=40|2026-10-19 08:10:38+08->2026-10-19 08:10:38+08
```
- window ALARM ontime=16 late=1
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600), TEST_LOCAL_ORDER_INSERT_20261016(0/40)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: TEST_LOCAL_ORDER_INSERT_20261016
INFO CP candidate expansion added 8 operation plans for 1 incomplete demands
INFO CP local insert: tagged 1 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FCM-QY-003_11 demand= owner= owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FCM-QY-003_11__H01__P1 demand= owner=253 owner_demand=
INFO CP candidate detail: ref=255 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=258 op=Ship 01.04.00094B @ FC_FACTORY demand=TEST_LOCAL_ORDER_INSERT_20261016 owner= owner_demand=
INFO CP result validation: applied=4 local_ok=False stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (4 assignments applied)
EXIT:1
```
