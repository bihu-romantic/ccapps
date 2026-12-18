# insert auto constraint check @ 20261029_192641
- exit=0 elapsed=125.3s
- filled=True local_ok=True gate_ok=True gate_regressed=False
- dem: `TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00`
- ops:
```
DLVR|qty=40|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
- log: `local_test_order_insert_auto_constraints_20261029_192641.log` engine=`CCAPPS_scenario9-20261029192644.log`

## python
```
WARNING CP soft preflight: 4 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600), TEST_LOCAL_ORDER_INSERT_20261016(0/40)
INFO CP local cascade: trying level 1
INFO CP local cascade: level 1 produced no solution; restoring baseline
INFO CP local cascade: trying level 2
INFO CP local cascade: level 2 ok (85 assignments, trigger cleared, stage=solution_applied)
INFO CP result validation: applied=85 local_ok=True stage=solution_applied schedule_problems={'overload': 5}
INFO Kept CP candidate expansion (85 assignments applied)
EXIT:0
```

## engine
```
CP local cascade snapshot: 2637 operationplans
CP local reschedule (局部重调度): type=order level=1 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=61 bom_expanded_roots=71 hot_roots=73 frozen_roots=89 frozen_nodes=158 (non-hot confirmed for this solve)
CP local reschedule: baseline preflight is diagnostic only; continuing to repair
CP local outcome: fail (no exported assignments) type=order
CP local cascade restored: 2637 operationplans, neutralized_extras=0 warnings=0
CP local reschedule (局部重调度): type=order level=2 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=61 bom_expanded_roots=71 hot_roots=160 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local reschedule: baseline preflight is diagnostic only; continuing to repair
CP capacity overload: Resource 'MOLD_FC-W-03080' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FC-W-03112' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FC-W-03112' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FCM-1149' has capacity shortage of 2
CP capacity overload: Resource 'MOLD_FCM-W2405' has capacity shortage of 1
CP local outcome: type=order applied=85 named=1 incomplete=0 named_late=0 window_late=1 ok
CP local quality gate: shortages=0 (baseline=2) overloads=5 (baseline=9) ok
```

## out_problem counts
```
invalid data|9013
overload|4
```

## overload detail
```
capacity|overload|Resource 'MOLD_FC-W-03112' has capacity shortage of 1
capacity|overload|Resource 'MOLD_FCM-1149' has capacity shortage of 2
capacity|overload|Resource 'MOLD_FC-W-03112' has capacity shortage of 1
capacity|overload|Resource 'MOLD_FC-W-03080' has capacity shortage of 1
```
