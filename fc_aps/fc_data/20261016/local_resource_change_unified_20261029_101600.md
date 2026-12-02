# scenario9 unified resource-change @ 20261029_101600
- 口径: 数据改 capacity(max/calendar) + `cp.local_changed_resources` 点名 + `type=resource` L1/L2/L3

## H01 整机坏 maximum→0 / L1 (exit=0, 5.3s, pass=True)
- log: `local_res_A_equip_down_all_L1_20261029_101600.log`
- apply: `H01|max=0.00000000`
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
H04=11
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=25 local_ok=True stage=solution_applied schedule_problems={'overload': 2}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029101604.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=25 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整机坏 maximum→0 / L2 (exit=0, 125.5s, pass=True)
- log: `local_res_A_equip_down_all_L2_20261029_101600.log`
- apply: `H01|max=0.00000000`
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
H02=17
H03=4
H04=18
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=71 local_ok=True stage=solution_applied schedule_problems={'overload': 4}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029101612.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=71 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 整机坏 maximum→0 / L3 (exit=0, 125.9s, pass=True)
- log: `local_res_A_equip_down_all_L3_20261029_101600.log`
- apply: `H01|max=0.00000000`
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
H03=16
H04=20
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=75 local_ok=True stage=solution_applied schedule_problems={'overload': 8}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029101821.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=75 changed_resources=1 capacity_overloads=0 loads_on_changed=0 ok
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L1 (exit=0, 126.0s, pass=True)
- log: `local_res_B_equip_down_window_L1_20261029_101600.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_DOWN_TEST`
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
INFO CP result validation: applied=32 local_ok=True stage=solution_applied schedule_problems={'overload': 4}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029102030.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=32 changed_resources=1 capacity_overloads=0 loads_on_changed=11 ok
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L2 (exit=0, 126.3s, pass=True)
- log: `local_res_B_equip_down_window_L2_20261029_101600.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_DOWN_TEST`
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
H02=16
H03=3
H04=19
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=80 local_ok=True stage=solution_applied schedule_problems={'overload': 9}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029102239.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=80 changed_resources=1 capacity_overloads=0 loads_on_changed=11 ok
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L3 (exit=0, 126.2s, pass=True)
- log: `local_res_B_equip_down_window_L3_20261029_101600.log`
- apply: `H01|max=1.00000000|cal=CAL_H01_DOWN_TEST`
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
H04=17
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=84 local_ok=True stage=solution_applied schedule_problems={'overload': 4}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029102449.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=84 changed_resources=1 capacity_overloads=0 loads_on_changed=11 ok
```

## 四工段人数白班→8 / L1 (exit=0, 126.0s, pass=True)
- log: `local_res_C_person_cut_L1_20261029_101600.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=-10`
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
INFO CP result validation: applied=80 local_ok=False stage=solution_applied schedule_problems={'overload': 8}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029102658.log
CP local resource-change set: PERSON_制造部4工段
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=80 changed_resources=1 capacity_overloads=1 loads_on_changed=54 unresolved
```

## 四工段人数白班→8 / L2 (exit=0, 125.9s, pass=True)
- log: `local_res_C_person_cut_L2_20261029_101600.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=-10`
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
INFO CP result validation: applied=81 local_ok=False stage=solution_applied schedule_problems={'overload': 10}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029102907.log
CP local resource-change set: PERSON_制造部4工段
CP local level=2 adds no neighbors; using level=1
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=81 changed_resources=1 capacity_overloads=1 loads_on_changed=55 unresolved
```

## 四工段人数白班→8 / L3 (exit=0, 126.1s, pass=True)
- log: `local_res_C_person_cut_L3_20261029_101600.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=-10`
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
INFO CP result validation: applied=81 local_ok=False stage=solution_applied schedule_problems={'overload': 17}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029103116.log
CP local resource-change set: PERSON_制造部4工段
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=81 changed_resources=1 capacity_overloads=2 loads_on_changed=55 unresolved
```
