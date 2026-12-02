# scenario9 unified resource-change (容量×时段) @ 20261029_111827
- 口径: **只改** `maximum_calendar` bucket (value×时段); 不改 `resource.maximum`; 点名 `cp.local_changed_resources`; `type=resource` L1/L2/L3

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L1 (exit=0, 126.8s, pass=True)
- log: `local_res_A_cap_zero_window_L1_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-16 08:00:00+08..2026-10-19 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_window=0 dist:
H02=13
H03=18
H04=10
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=33 local_ok=True stage=solution_applied schedule_problems={'overload': 3}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029111831.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=33 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L2 (exit=0, 125.8s, pass=True)
- log: `local_res_A_cap_zero_window_L2_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-16 08:00:00+08..2026-10-19 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_window=0 dist:
H02=16
H03=3
H04=19
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=80 local_ok=True stage=solution_applied schedule_problems={'overload': 5}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029112040.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=80 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L3 (exit=0, 125.5s, pass=True)
- log: `local_res_A_cap_zero_window_L3_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-16 08:00:00+08..2026-10-19 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_window=0 dist:
H02=13
H03=18
H04=18
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={'overload': 4}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029112249.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=84 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L1 (exit=0, 125.6s, pass=True)
- log: `local_res_B_cap_zero_day_L1_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-17 08:00:00+08..2026-10-18 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_in_outage=8 H01_full_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_in_outage=0 H01_full_window=11 dist:
H01=11
H02=13
H03=17
H04=10
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=33 local_ok=True stage=solution_applied schedule_problems={'overload': 5}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029112458.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=33 changed_resources=1 capacity_overloads=0 loads_on_changed=11 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L2 (exit=0, 125.5s, pass=True)
- log: `local_res_B_cap_zero_day_L2_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-17 08:00:00+08..2026-10-18 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_in_outage=8 H01_full_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_in_outage=0 H01_full_window=17 dist:
H01=17
H02=14
H03=3
H04=17
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=81 local_ok=True stage=solution_applied schedule_problems={'overload': 6}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029112706.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=81 changed_resources=1 capacity_overloads=0 loads_on_changed=17 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L3 (exit=0, 125.7s, pass=True)
- log: `local_res_B_cap_zero_day_L3_20261029_111827.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_CAP_TEST|cap=0|2026-10-17 08:00:00+08..2026-10-18 08:00:00+08|prio=0`
- changed: `H01`
- before:
```
H01_in_outage=8 H01_full_window=23 dist:
H01=23
H02=13
H03=18
H04=9
```
- after:
```
H01_in_outage=0 H01_full_window=10 dist:
H01=10
H02=13
H03=17
H04=18
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={'overload': 2}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029112915.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=84 changed_resources=1 capacity_overloads=0 loads_on_changed=10 ok
```

## 四工段白班容量→8 / L1 (exit=0, 125.4s, pass=True)
- log: `local_res_C_cap_person_day_L1_20261029_111827.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; day-shift cap=8 prio=-10 ×3d`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
- after:
```
person_loads=55
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=81 local_ok=True stage=solution_applied schedule_problems={'overload': 9}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029113124.log
CP local resource-change set: PERSON_制造部4工段
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=81 changed_resources=1 capacity_overloads=0 loads_on_changed=55 ok
```

## 四工段白班容量→8 / L2 (exit=0, 125.5s, pass=True)
- log: `local_res_C_cap_person_day_L2_20261029_111827.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; day-shift cap=8 prio=-10 ×3d`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
- after:
```
person_loads=54
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=80 local_ok=True stage=solution_applied schedule_problems={'overload': 11}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029113332.log
CP local resource-change set: PERSON_制造部4工段
CP local level=2 adds no neighbors; using level=1
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=80 changed_resources=1 capacity_overloads=0 loads_on_changed=54 ok
```

## 四工段白班容量→8 / L3 (exit=0, 125.6s, pass=True)
- log: `local_res_C_cap_person_day_L3_20261029_111827.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; day-shift cap=8 prio=-10 ×3d`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
- after:
```
person_loads=56
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=82 local_ok=True stage=solution_applied schedule_problems={'overload': 6}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029113541.log
CP local resource-change set: PERSON_制造部4工段
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=82 changed_resources=1 capacity_overloads=0 loads_on_changed=56 ok
```
