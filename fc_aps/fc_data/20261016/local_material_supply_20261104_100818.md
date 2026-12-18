# scenario9 material supply-change @ 20261104_100818
- 口径: 外购 infinite→default+onhand=0; confirmed **PO 到货/数量** + 点名 `cp.local_changed_materials` + `type=material`

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L1 (exit=0, 5.0s, pass=True)
- log: `local_mat_A_delay_arrival_L1_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=20.00000000|arr=2026-10-18 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP local fixed level=1 trigger unresolved; restoring snapshot
INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'material shortage': 1, 'overload': 3}
INFO CP local trigger unresolved (applied=0); skipping plan export (noexport=1)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100822.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (重调度): type=material level=1 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=material applied=0 changed_materials=1 shortages_left=1 unresolved
```

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L2 (exit=0, 7.6s, pass=True)
- log: `local_mat_A_delay_arrival_L2_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=20.00000000|arr=2026-10-18 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-18 08:00:00+08 last=2026-10-18 08:31:00+08 use=20.00
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP result validation: applied=85 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100831.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (重调度): type=material level=2 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=material applied=85 changed_materials=1 shortages_left=0 ok
```

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L3 (exit=0, 6.6s, pass=True)
- log: `local_mat_A_delay_arrival_L3_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=20.00000000|arr=2026-10-18 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-18 08:00:00+08 last=2026-10-18 08:31:00+08 use=20.00
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100843.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local selected level=3 global; future work is movable, history remains frozen
CP local outcome: type=material applied=87 changed_materials=1 shortages_left=0 ok
```

## 04.09.00289 供应数量→5 / L1 (exit=0, 4.3s, pass=True)
- log: `local_mat_B_cut_qty_L1_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP local fixed level=1 trigger unresolved; restoring snapshot
INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'material shortage': 1, 'overload': 3}
INFO CP local trigger unresolved (applied=0); skipping plan export (noexport=1)
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100853.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (重调度): type=material level=1 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=material applied=0 changed_materials=1 shortages_left=1 unresolved
```

## 04.09.00289 供应数量→5 / L2 (exit=0, 12.5s, pass=True)
- log: `local_mat_B_cut_qty_L2_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100900.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (重调度): type=material level=2 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=material applied=84 changed_materials=1 shortages_left=0 ok
```

## 04.09.00289 供应数量→5 / L3 (exit=0, 6.1s, pass=True)
- log: `local_mat_B_cut_qty_L3_20261104_100818.log`
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
```
WARNING CP soft preflight: engine problems before CP: {'material shortage': 1, 'overload': 4} (advisory; hard gate is model preflight)
INFO CP result validation: applied=86 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100917.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local selected level=3 global; future work is movable, history remains frozen
CP local outcome: type=material applied=86 changed_materials=1 shortages_left=0 ok
```
