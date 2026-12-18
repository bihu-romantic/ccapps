# scenario9 unified resource-change (容量×时段) @ 20261104_100922
- 口径: **只改** `maximum_calendar` bucket (value×时段); 不改 `resource.maximum`; 点名 `cp.local_changed_resources`; `type=resource` L1/L2/L3

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L1 (exit=0, 125.7s, pass=True)
- log: `local_res_A_cap_zero_window_L1_20261104_100922.log`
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
WARNING CP soft preflight: engine problems before CP: {'overload': 9} (advisory; hard gate is model preflight)
INFO CP result validation: applied=23 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104100926.log
CP local resource-change set: H01
CP local reschedule (重调度): type=resource level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=23 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L2 (exit=0, 126.4s, pass=True)
- log: `local_res_A_cap_zero_window_L2_20261104_100922.log`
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
H02=14
H03=17
H04=18
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 9} (advisory; hard gate is model preflight)
INFO CP result validation: applied=82 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104101135.log
CP local resource-change set: H01
CP local reschedule (重调度): type=resource level=2 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=82 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整窗容量→0 2026-10-16 08:00:00+08..2026-10-19 08:00:00+08 / L3 (exit=0, 126.2s, pass=True)
- log: `local_res_A_cap_zero_window_L3_20261104_100922.log`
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
WARNING CP soft preflight: engine problems before CP: {'overload': 9} (advisory; hard gate is model preflight)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104101344.log
CP local resource-change set: H01
CP local selected level=3 global; future work is movable, history remains frozen
CP local outcome: type=resource applied=84 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L1 (exit=0, 125.7s, pass=True)
- log: `local_res_B_cap_zero_day_L1_20261104_100922.log`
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
H03=18
H04=9
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 6} (advisory; hard gate is model preflight)
INFO CP result validation: applied=34 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104101554.log
CP local resource-change set: H01
CP local reschedule (重调度): type=resource level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=34 changed_resources=1 capacity_overloads=0 loads_on_changed=11 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L2 (exit=0, 126.0s, pass=True)
- log: `local_res_B_cap_zero_day_L2_20261104_100922.log`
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
H03=18
H04=17
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 6} (advisory; hard gate is model preflight)
INFO CP result validation: applied=82 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104101802.log
CP local resource-change set: H01
CP local reschedule (重调度): type=resource level=2 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=82 changed_resources=1 capacity_overloads=0 loads_on_changed=10 ok
```

## H01 一天容量→0 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L3 (exit=0, 125.8s, pass=True)
- log: `local_res_B_cap_zero_day_L3_20261104_100922.log`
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
H02=11
H03=19
H04=18
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 6} (advisory; hard gate is model preflight)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104102012.log
CP local resource-change set: H01
CP local selected level=3 global; future work is movable, history remains frozen
CP local outcome: type=resource applied=84 changed_resources=1 capacity_overloads=0 loads_on_changed=10 ok
```

## 四工段白班容量→8 / L1 (exit=0, 126.0s, pass=True)
- log: `local_res_C_cap_person_day_L1_20261104_100922.log`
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
person_loads=53
covers:
10-16 value=22 prio=0
10-16 value=8 prio=-10
10-17 value=22 prio=3
10-17 value=8 prio=-10
10-18 value=22 prio=6
10-18 value=8 prio=-10
```
```
WARNING CP soft preflight: engine problems before CP: {'overload': 11} (advisory; hard gate is model preflight)
INFO CP result validation: applied=79 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104102221.log
CP local resource-change set: PERSON_制造部4工段
CP local reschedule (重调度): type=resource level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=79 changed_resources=1 capacity_overloads=0 loads_on_changed=53 ok
```

## 四工段白班容量→8 / L2 (exit=0, 125.8s, pass=True)
- log: `local_res_C_cap_person_day_L2_20261104_100922.log`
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
WARNING CP soft preflight: engine problems before CP: {'overload': 11} (advisory; hard gate is model preflight)
INFO CP result validation: applied=80 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104102430.log
CP local resource-change set: PERSON_制造部4工段
CP local level=2 adds no neighbors; using level=1
CP local reschedule (重调度): type=resource level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=80 changed_resources=1 capacity_overloads=0 loads_on_changed=54 ok
```

## 四工段白班容量→8 / L3 (exit=0, 125.9s, pass=True)
- log: `local_res_C_cap_person_day_L3_20261104_100922.log`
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
WARNING CP soft preflight: engine problems before CP: {'overload': 11} (advisory; hard gate is model preflight)
INFO CP result validation: applied=83 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261104102639.log
CP local resource-change set: PERSON_制造部4工段
CP local selected level=3 global; future work is movable, history remains frozen
CP local outcome: type=resource applied=83 changed_resources=1 capacity_overloads=0 loads_on_changed=55 ok
```
