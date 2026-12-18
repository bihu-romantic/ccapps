# preflight hard/soft smoke 20261030_143755

H01 window capacity → 0; skip-supply CP on loaded baseline.

- apply: `H01|cal=CAL_H01_CAP_TEST`

## A hard (seed continue, local=0)
- exit=0 elapsed=5.5s
- hard_block=True conflict_lines=True
- log=`preflight_hard_A_20261030_143755.log`

```
engine=CCAPPS_scenario9-20261030143759.log
CP preflight model check: status=3 wall=0.00698227s seed_feasible=0 conflicts=1
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=97 op='FC_OP_01.04.00652__H01__P3' [2026-10-19T00:59:16,2026-10-19T01:20:56)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=97 op='FC_OP_01.04.00652__H01__P3' [2026-10-19T00:59:16,2026-10-19T01:20:56)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=103 op='FC_OP_01.04.00789__H01__P3' [2026-10-16T19:08:21,2026-10-16T19:26:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=103 op='FC_OP_01.04.00789__H01__P3' [2026-10-16T19:08:21,2026-10-16T19:26:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=104 op='FC_OP_01.04.00789__H01__P3' [2026-10-19T07:40:59,2026-10-19T07:58:43)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=104 op='FC_OP_01.04.00789__H01__P3' [2026-10-19T07:40:59,2026-10-19T07:58:43)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=86 op='FC_OP_01.04.00789__H01__P6' [2026-10-16T08:32:04,2026-10-16T09:37:56)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=86 op='FC_OP_01.04.00789__H01__P6' [2026-10-16T08:32:04,2026-10-16T09:37:56)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=105 op='FC_OP_01.04.00789__H01__P6' [2026-10-19T06:36:06,2026-10-19T06:44:58)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=105 op='FC_OP_01.04.00789__H01__P6' [2026-10-19T06:36:06,2026-10-19T06:44:58)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=95 op='FC_OP_01.04.00954__H01__P4' [2026-10-17T08:08:05,2026-10-17T08:32:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=95 op='FC_OP_01.04.00954__H01__P4' [2026-10-17T08:08:05,2026-10-17T08:32:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=109 op='FC_OP_01.04.00955__H01__P4' [2026-10-17T08:32:05,2026-10-17T08:56:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=109 op='FC_OP_01.04.00955__H01__P4' [2026-10-17T08:32:05,2026-10-17T08:56:05)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=111 op='FC_OP_01.04.00956__H01__P3' [2026-10-16T09:38:31,2026-10-16T10:02:31)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=111 op='FC_OP_01.04.00956__H01__P3' [2026-10-16T09:38:31,2026-10-16T10:02:31)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=113 op='FC_OP_01.04.00957__H01__P3' [2026-10-16T10:02:31,2026-10-16T10:26:31)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=113 op='FC_OP_01.04.00957__H01__P3' [2026-10-16T10:02:31,2026-10-16T10:26:31)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=29 op='FC_OP_SYNC_G_FC-W-03105_4__H01__P6' [2026-10-17T10:12:05,2026-10-17T21:04:25)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=29 op='FC_OP_SYNC_G_FC-W-03105_4__H01__P6' [2026-10-17T10:12:05,2026-10-17T21:04:25)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=150 op='FC_OP_SYNC_G_FCM-W2238_1__H01__P3' [2026-10-16T08:00:01,2026-10-16T08:12:03)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=150 op='FC_OP_SYNC_G_FCM-W2238_1__H01__P3' [2026-10-16T08:00:01,2026-10-16T08:12:03)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=14 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P2' [2026-10-19T06:46:44,2026-10-19T07:40:59)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=14 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P2' [2026-10-19T06:46:44,2026-10-19T07:40:59)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=13 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P3' [2026-10-17T07:26:05,2026-10-17T08:02:14)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=13 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P3' [2026-10-17T07:26:05,2026-10-17T08:02:14)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=154 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P3' [2026-10-17T21:07:41,2026-10-17T21:43:50)
CP preflight conflict: capacity_zero resource='H01' cat='设备' ref=154 op='FC_OP_SYNC_G_FCM-W2356_1__H01__P3' [2026-10-17T21:07:41,2026-10-17T21:43:50)
```

## B soft (local reschedule=1)
- exit=0 elapsed=4.2s
- soft_ok=True hard_blocked=False
- log=`preflight_soft_B_20261030_143755.log`

```
engine=CCAPPS_scenario9-20261030143805.log
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP preflight model check: status=1 wall=0.00146233s seed_feasible=0 conflicts=0
CP preflight MODEL_INVALID validate='Possible integer overflow in objective: vars: 483
CP preflight solution_info='Possible integer overflow in objective: vars: 483
CP preflight inconclusive (status=1); continuing with advisory seed
CP local outcome: fail (no exported assignments) type=resource
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 8} (advisory; hard gate is model preflight)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 8}
EXIT:0
```

**PASS**=True
