# insert conflict check @ 20261029_194525
- exit=0 125.5s dem=`TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00`
- quality_gate_present=False
- overload_in_log=True overload_in_db=True

## python
```
INFO CP local cascade: trying level 1
INFO CP local cascade: level 1 produced no solution; restoring baseline
INFO CP local cascade: trying level 2
INFO CP local cascade: level 2 ok (84 assignments, trigger cleared, stage=solution_applied)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={'overload': 7}
EXIT:0
```

## engine
```
CP local cascade snapshot: 2637 operationplans
CP local outcome: fail (no exported assignments) type=order
CP local cascade restored: 2637 operationplans, neutralized_extras=0 warnings=0
CP capacity overload: Resource 'MOLD_FC-W-03080' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FC-W-03080' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FC-W-03105' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FC-W-03112' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FCM-1149' has capacity shortage of 2
CP capacity overload: Resource 'MOLD_FCM-W2404' has capacity shortage of 1
CP capacity overload: Resource 'MOLD_FCM-W2405' has capacity shortage of 1
CP local outcome: type=order applied=84 named=1 incomplete=0 named_late=0 window_late=1 ok
```

## out_problem
```
invalid data|9013
overload|6
```

## overload
```
capacity | 2026-10-16 08:00:00+08 -> 2026-10-16 08:10:29+08 | Resource 'MOLD_FCM-1149' has capacity shortage of 2
capacity | 2026-10-16 08:08:52+08 -> 2026-10-16 10:09:07+08 | Resource 'MOLD_FC-W-03112' has capacity shortage of 1
capacity | 2026-10-16 09:19:30+08 -> 2026-10-16 11:40:24+08 | Resource 'MOLD_FC-W-03080' has capacity shortage of 1
capacity | 2026-10-16 09:30:00+08 -> 2026-10-16 09:52:00+08 | Resource 'MOLD_FCM-W2404' has capacity shortage of 1
capacity | 2026-10-17 17:03:20+08 -> 2026-10-17 17:46:44+08 | Resource 'MOLD_FC-W-03080' has capacity shortage of 1
capacity | 2026-10-17 18:36:22+08 -> 2026-10-17 20:08:57+08 | Resource 'MOLD_FC-W-03105' has capacity shortage of 1
```
