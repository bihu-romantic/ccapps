# scenario9 change-priority (shared order framework) @ 20261027_175353
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212`
- priority → 100
- path: clear supply + `cp.local_new_demands` insert-candidates (same framework as insert/qty-up); `cp.local_deleted_demands` = same name for residual seed

## L1 (exit=0, 6.1s)
- log: `local_test_order_change_prio_L1_20261027_175353.log`
- prep: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/20), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 4 operation plans for 1 incomplete demands
INFO CP local insert: tagged 0 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=254 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=3 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (3 assignments applied)
EXIT:0
```

## L2 (exit=0, 5.4s)
- log: `local_test_order_change_prio_L2_20261027_175353.log`
- prep: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/20), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 4 operation plans for 1 incomplete demands
INFO CP local insert: tagged 0 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=254 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=3 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (3 assignments applied)
EXIT:0
```

## L3 (exit=0, 5.1s)
- log: `local_test_order_change_prio_L3_20261027_175353.log`
- prep: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|ops=0`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_ALARM_QYJG_01.04.00094B_20261016_R00212(0/20), FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for 1 named demand(s)
INFO CP local insert demands: FC_ALARM_QYJG_01.04.00094B_20261016_R00212
INFO CP candidate expansion added 4 operation plans for 1 incomplete demands
INFO CP local insert: tagged 0 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO CP candidate detail: ref=254 op=Ship 01.04.00094B @ FC_FACTORY demand=FC_ALARM_QYJG_01.04.00094B_20261016_R00212 owner= owner_demand=
INFO CP result validation: applied=3 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (3 assignments applied)
EXIT:0
```
