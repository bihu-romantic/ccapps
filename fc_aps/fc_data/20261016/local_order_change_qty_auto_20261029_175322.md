# change-qty auto cascade @ 20261029_175322
- exit=0 elapsed=126.7s pass=True
- dem: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=00:00:00`
- log: `local_test_order_change_qty_auto_20261029_175322.log`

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
INFO CP local cascade: trying level 1
INFO CP local cascade: level 1 ok (83 assignments, trigger cleared)
INFO CP result validation: applied=83 local_ok=True stage=solution_applied schedule_problems={'overload': 5}
INFO Kept CP candidate expansion (83 assignments applied)
EXIT:0
```

engine:
```
engine=CCAPPS_scenario9-20261029175326.log
CP local reschedule (局部重调度): type=order level=1 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=67 level2_neighbors=2 bom_expanded_roots=91 hot_roots=158 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=order applied=83 named=1 incomplete=0 named_late=0 window_late=1 ok
```
