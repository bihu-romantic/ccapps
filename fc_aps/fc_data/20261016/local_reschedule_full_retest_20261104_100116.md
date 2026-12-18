# 重调度全量复测 @ 20261104_100116
- binary: full 设备/人员/模具 Cumulative (no local skip)
- quality gate: removed (有解+触发清掉即可)


## `test_local_order_insert_s9.py` (exit=0, 51.3s)
- suite elapsed: **27.5 min**
- suite log: `local_reschedule_full_retest_20261104_100116.log`

## Case exits

| script | case | exit line |
|--------|------|----------|
| `test_local_order_insert_s9.py` | `INSERT + L1` | exit=0 7.7s dem=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=0|due=2026-10-16|delay= |
| `test_local_order_insert_s9.py` | `INSERT + L2` | exit=0 15.0s dem=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00 |
| `test_local_order_insert_s9.py` | `INSERT + L3` | exit=0 11.4s dem=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00 |
| `test_local_order_delete_s9.py` | `PURE DELETE + L1` | exit=0 5.3s |
| `test_local_order_delete_s9.py` | `PURE DELETE + L2` | exit=0 5.6s |
| `test_local_order_delete_s9.py` | `PURE DELETE + L3` | exit=0 5.1s |
| `test_local_order_delete_insert_s9.py` | `DELETE+INSERT L1` | exit=0 4.5s insert=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=0|due=2026-10-16|delay= alarm_ontime=0 late=17 |
| `test_local_order_delete_insert_s9.py` | `DELETE+INSERT L2` | exit=0 126.3s insert=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00 alarm_ontime=17 late=0 |
| `test_local_order_delete_insert_s9.py` | `DELETE+INSERT L3` | exit=0 126.1s insert=TEST_LOCAL_ORDER_INSERT_20261016|qty=40|planned=40|due=2026-10-16|delay=00:00:00 alarm_ontime=17 late=0 |
| `test_local_order_change_qty_s9.py` | `CHANGE-QTY L1` | exit=0 4.6s pass=False dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16|delay= |
| `test_local_order_change_qty_s9.py` | `CHANGE-QTY L2` | exit=0 15.4s pass=True dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=00:00:00 |
| `test_local_order_change_qty_s9.py` | `CHANGE-QTY L3` | exit=0 15.1s pass=True dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=00:00:00 |
| `test_local_order_change_prio_s9.py` | `CHANGE-PRIO L1` | exit=0 4.8s dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=0|due=2026-10-16|delay= |
| `test_local_order_change_prio_s9.py` | `CHANGE-PRIO L2` | exit=0 8.9s dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00 |
| `test_local_order_change_prio_s9.py` | `CHANGE-PRIO L3` | exit=0 7.0s dem=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00 |
| `test_local_material_supply_s9.py` | `A_delay_arrival_L1` | exit=0 5.0s pass=True |
| `test_local_material_supply_s9.py` | `A_delay_arrival_L2` | exit=0 7.6s pass=True |
| `test_local_material_supply_s9.py` | `A_delay_arrival_L3` | exit=0 6.6s pass=True |
| `test_local_material_supply_s9.py` | `B_cut_qty_L1` | exit=0 4.3s pass=True |
| `test_local_material_supply_s9.py` | `B_cut_qty_L2` | exit=0 12.5s pass=True |
| `test_local_material_supply_s9.py` | `B_cut_qty_L3` | exit=0 6.1s pass=True |
| `test_local_resource_change_s9.py` | `A_cap_zero_window_L1` | exit=0 125.7s pass=True |
| `test_local_resource_change_s9.py` | `A_cap_zero_window_L2` | exit=0 126.4s pass=True |
| `test_local_resource_change_s9.py` | `A_cap_zero_window_L3` | exit=0 126.2s pass=True |
| `test_local_resource_change_s9.py` | `B_cap_zero_day_L1` | exit=0 125.7s pass=True |
| `test_local_resource_change_s9.py` | `B_cap_zero_day_L2` | exit=0 126.0s pass=True |
| `test_local_resource_change_s9.py` | `B_cap_zero_day_L3` | exit=0 125.8s pass=True |
| `test_local_resource_change_s9.py` | `C_cap_person_day_L1` | exit=0 126.0s pass=True |
| `test_local_resource_change_s9.py` | `C_cap_person_day_L2` | exit=0 125.8s pass=True |
| `test_local_resource_change_s9.py` | `C_cap_person_day_L3` | exit=0 125.9s pass=True |
- pass_lines≈0 fail_lines≈0
- overload hints:
  - `INSERT + L1: INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}`
  - `INSERT + L2: INFO CP result validation: applied=86 local_ok=True stage=solution_applied schedule_problems={}`
  - `INSERT + L3: INFO CP result validation: applied=88 local_ok=True stage=solution_applied schedule_problems={}`
- report: `local_order_insert_20261104_100116.md`

## `test_local_order_delete_s9.py` (exit=0, 27.9s)
- pass_lines≈0 fail_lines≈0
- overload hints:
  - `PURE DELETE + L1: INFO CP result validation: applied=0 local_ok=True stage=local_delete_complete schedule_problems={'material shortage': 2, 'overload': 4}`
  - `PURE DELETE + L2: INFO CP result validation: applied=0 local_ok=True stage=local_delete_complete schedule_problems={'material shortage': 2, 'overload': 4}`
  - `PURE DELETE + L3: INFO CP result validation: applied=0 local_ok=True stage=local_delete_complete schedule_problems={'material shortage': 2, 'overload': 4}`
- report: `local_order_delete_pure_20261104_100207.md`

## `test_local_order_delete_insert_s9.py` (exit=0, 266.7s)
- pass_lines≈0 fail_lines≈0
- overload hints:
  - `DELETE+INSERT L1: INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}`
  - `DELETE+INSERT L2: INFO CP result validation: applied=89 local_ok=True stage=solution_applied schedule_problems={}`
  - `DELETE+INSERT L3: INFO CP result validation: applied=90 local_ok=True stage=solution_applied schedule_problems={}`
- report: `local_order_delete_insert_20261104_100235.md`

## `test_local_order_change_qty_s9.py` (exit=0, 45.8s)
- pass_lines≈2 fail_lines≈1
- overload hints:
  - `CHANGE-QTY L1: INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}`
  - `CHANGE-QTY L2: INFO CP result validation: applied=85 local_ok=True stage=solution_applied schedule_problems={}`
  - `CHANGE-QTY L3: INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}`
- report: `local_order_change_qty_20261104_100702.md`

## `test_local_order_change_prio_s9.py` (exit=0, 30.3s)
- pass_lines≈0 fail_lines≈0
- overload hints:
  - `CHANGE-PRIO L1: INFO CP result validation: applied=0 local_ok=False stage=cascade_restored schedule_problems={'overload': 4}`
  - `CHANGE-PRIO L2: INFO CP result validation: applied=85 local_ok=True stage=solution_applied schedule_problems={}`
  - `CHANGE-PRIO L3: INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}`
- report: `local_order_change_prio_20261104_100748.md`

## `test_local_material_supply_s9.py` (exit=0, 64.4s)
- pass_lines≈6 fail_lines≈0
- report: `local_material_supply_20261104_100818.md`

## `test_local_resource_change_s9.py` (exit=0, 1162.3s)
- pass_lines≈9 fail_lines≈0
- report: `local_resource_change_unified_20261104_100922.md`
