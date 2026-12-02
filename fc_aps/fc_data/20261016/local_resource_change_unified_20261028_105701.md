# scenario9 unified resource-change @ 20261028_105701
- 口径: 数据改 capacity(max/calendar) + `cp.local_changed_resources` 点名 + `type=resource` L1/L2/L3

## H01 整机坏 maximum→0 / L1 (exit=0, 6.0s, pass=True)
- log: `local_res_A_equip_down_all_L1_20261028_105701.log`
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
engine=CCAPPS_scenario9-20261028105706.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=25 changed_resources=1 loads_left_on_changed=0 ok
```

## H01 整机坏 maximum→0 / L2 (exit=0, 126.8s, pass=True)
- log: `local_res_A_equip_down_all_L2_20261028_105701.log`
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
engine=CCAPPS_scenario9-20261028105715.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=71 changed_resources=1 loads_left_on_changed=0 ok
```

## H01 整机坏 maximum→0 / L3 (exit=0, 125.9s, pass=True)
- log: `local_res_A_equip_down_all_L3_20261028_105701.log`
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
INFO CP result validation: applied=72 local_ok=True stage=solution_applied schedule_problems={'overload': 5}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028105925.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=72 changed_resources=1 loads_left_on_changed=0 ok
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L1 (exit=0, 5.6s, pass=False)
- log: `local_res_B_equip_down_window_L1_20261028_105701.log`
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
H01_in_outage=8 H01_full_window=22 dist:
H01=22
H02=13
H03=17
H04=9
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=40 local_ok=False stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110135.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=40 changed_resources=1 loads_left_on_changed=22 unresolved
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L2 (exit=0, 125.6s, pass=False)
- log: `local_res_B_equip_down_window_L2_20261028_105701.log`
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
H01_in_outage=13 H01_full_window=22 dist:
H01=22
H02=15
H03=3
H04=14
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=82 local_ok=False stage=solution_applied schedule_problems={'overload': 8}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110143.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=82 changed_resources=1 loads_left_on_changed=22 unresolved
```

## H01 时段坏 2026-10-17 08:00:00+08..2026-10-18 08:00:00+08 / L3 (exit=0, 5.7s, pass=False)
- log: `local_res_B_equip_down_window_L3_20261028_105701.log`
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
H01_in_outage=8 H01_full_window=21 dist:
H01=21
H02=12
H03=19
H04=9
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110352.log
CP local resource-change set: H01
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=87 changed_resources=1 loads_left_on_changed=21 unresolved
```

## 四工段人数白班→8 / L1 (exit=0, 5.6s, pass=True)
- log: `local_res_C_person_cut_L1_20261028_105701.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=200`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
- after:
```
person_loads=61
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110400.log
CP local resource-change set: PERSON_制造部4工段
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=87 changed_resources=1 loads_left_on_changed=61 unresolved
```

## 四工段人数白班→8 / L2 (exit=0, 5.8s, pass=True)
- log: `local_res_C_person_cut_L2_20261028_105701.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=200`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
- after:
```
person_loads=61
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110409.log
CP local resource-change set: PERSON_制造部4工段
CP local level=2 adds no neighbors; using level=1
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=61 level2_neighbors=0 bom_expanded_roots=96 hot_roots=157 frozen_roots=0 frozen_nodes=0 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=87 changed_resources=1 loads_left_on_changed=61 unresolved
```

## 四工段人数白班→8 / L3 (exit=0, 5.4s, pass=True)
- log: `local_res_C_person_cut_L3_20261028_105701.log`
- apply: `PERSON_制造部4工段|max=25.00000000|cal=CAL_PERSON_制造部4工段; 3 cover buckets value=8 prio=200`
- changed: `PERSON_制造部4工段`
- before:
```
person_loads=63
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
- after:
```
person_loads=61
covers:
10-16 value=8 prio=200
10-16 value=22 prio=0
10-17 value=8 prio=200
10-17 value=22 prio=3
10-18 value=8 prio=200
10-18 value=22 prio=6
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028110417.log
CP local resource-change set: PERSON_制造部4工段
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=87 changed_resources=1 loads_left_on_changed=61 unresolved
```
