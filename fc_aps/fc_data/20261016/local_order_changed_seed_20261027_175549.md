# scenario9 local_changed_demands (seed-only) @ 20261027_175549
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212`
- priority → 100, supply kept
- params: `cp.local_changed_demands` only; new/deleted empty; insert_candidates=0

## L1 (exit=0, 125.3s)
- log: `local_test_order_changed_seed_L1_20261027_175549.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01|ops=1 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01|ops=1`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=79 local_ok=False stage=solution_applied schedule_problems={'overload': 8}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261027175552.log
CP local L1: unlocked 4 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=157 tasks=87 loads=257 est_vars=1293; L1 roots=155 tasks=85 loads=251 est_vars=1263; caps roots=1500 tasks=2500 vars=60000
CP local hot-root list (level=1 n=155): {100 FC_OP_01.04.00789 qty=7} {101 FC_OP_01.04.00789 qty=7} {102 FC_OP_01.04.00789 qty=7} {107 FC_OP_01.04.00954 qty=24} {108 FC_OP_01.04.00955 qty=24} {110 FC_OP_01.04.00956 qty=24} {112 FC_OP_01.04.00957 qty=24} {114 FC_OP_03.01.03839 qty=18} {115 FC_OP_SYNC_G_FC-W-02611_1 qty=610.993} {116 FC_OP_SYNC_G_FC-W-02611_1 qty=540} {117 FC_OP_SYNC_G_FC-W-02611_1 qty=540} {118 FC_OP_SYNC_G_FC-W-03080_2 qty=510} {119 FC_OP_SYNC_G_FC-W-03080_2 qty=174} {120 FC_OP_SYNC_G_FC-W-03080_2 qty=522} {121 FC_OP_SYNC_G_FC-W-03080_2 qty=510} {122 FC_OP_SYNC_G_FC-W-03093_3 qty=14} {124 FC_OP_SYNC_G_FC-W-03106_2 qty=510} {125 FC_OP_SYNC_G_FC-W-03106_2 qty=510} {126 FC_OP_SYNC_G_FC-W-03106_2 qty=13} {127 FC_OP_SYNC_G_FC-W-03112_1 qty=52} {128 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {129 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {130 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {131 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {138 FC_OP_SYNC_G_FC-W-03158_1 qty=14} {140 FC_OP_SYNC_G_FCM-Q39-0111-1123_1 qty=26} {141 FC_OP_SYNC_G_FCM-QY-003_11 qty=20} {143 FC_OP_SYNC_G_FCM-W1182_2 qty=5} {144 FC_OP_SYNC_G_FCM-W1182_2 qty=13} {147 FC_OP_SYNC_G_FCM-W1441_3 qty=18} {149 FC_OP_SYNC_G_FCM-W2238_1 qty=10} {15 FC_UNIN_OP_R00287_01.04.00605_1P1 qty=440} {151 FC_OP_SYNC_G_FCM-W2350_4 qty=2} {153 FC_OP_SYNC_G_FCM-W2356_1 qty=30} {155 FC_OP_SYNC_G_FCM-W2357_1 qty=44} {156 FC_OP_SYNC_G_FCM-W2404_1 qty=30} {158 FC_OP_SYNC_G_FCM-W2405_1 qty=30} {160 FC_OP_SYNC_G_FCM-W2422_3 qty=15} {161 FC_OP_SYNC_G_FCM-W2422_3 qty=390} {162 FC_OP_SYNC_G_FCM-W2422_3 qty=450} {163 FC_OP_SYNC_G_FCM-W2444_2 qty=135} {164 FC_OP_SYNC_G_FCM-W2466_1 qty=412} {165 FC_OP_SYNC_G_FCM-W2466_4 qty=60} {168 FC_UNIN_OP_R00268_01.04.00652 qty=440} {17 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {171 FC_UNIN_OP_R00302_01.04.00646_1P1 qty=410} {172 FC_UNIN_OP_R00366_01.04.00648_1P1 qty=5} {173 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {181 Ship 01.04.00094B @ FC_FACTORY qty=20} {182 Ship 01.04.00110B @ FC_FACTORY qty=5} {183 Ship 01.04.00111B @ FC_FACTORY qty=18} {184 Ship 01.04.00115B @ FC_FACTORY qty=18} {185 Ship 01.04.00368 @ FC_FACTORY qty=53} {186 Ship 01.04.00368 @ FC_FACTORY qty=37} {187 Ship 01.04.00534 @ FC_FACTORY qty=10} {188 Ship 01.04.00599 @ FC_FACTORY qty=2} {189 Ship 01.04.00605 @ FC_FACTORY qty=30} {19 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {190 Ship 01.04.00605 @ FC_FACTORY qty=90} {191 Ship 01.04.00605 @ FC_FACTORY qty=30} {192 Ship 01.04.00605 @ FC_FACTORY qty=30} {193 Ship 01.04.00605 @ FC_FACTORY qty=60} {194 Ship 01.04.00607 @ FC_FACTORY qty=30} {195 Ship 01.04.00607 @ FC_FACTORY qty=30} {196 Ship 01.04.00607 @ FC_FACTORY qty=60} {197 Ship 01.04.00608 @ FC_FACTORY qty=76} {198 Ship 01.04.00644 @ FC_FACTORY qty=15} {199 Ship 01.04.00644 @ FC_FACTORY qty=390} {200 Ship 01.04.00644 @ FC_FACTORY qty=470} {201 Ship 01.04.00644 @ FC_FACTORY qty=390} {202 Ship 01.04.00646 @ FC_FACTORY qty=425} {203 Ship 01.04.00646 @ FC_FACTORY qty=390} {204 Ship 01.04.00647 @ FC_FACTORY qty=530} {205 Ship 01.04.00647 @ FC_FACTORY qty=320} {206 Ship 01.04.00648 @ FC_FACTORY qty=5} {207 Ship 01.04.00648 @ FC_FACTORY qty=390} {208 Ship 01.04.00648 @ FC_FACTORY qty=460} {209 Ship 01.04.00652 @ FC_FACTORY qty=18} {210 Ship 01.04.00652 @ FC_FACTORY qty=90} {211 Ship 01.04.00652 @ FC_FACTORY qty=30} ...
CP local reschedule (局部重调度): type=order level=1 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=66 level2_neighbors=2 bom_expanded_roots=89 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=order applied=79 window_late=1 unresolved
```

## L2 (exit=0, 5.6s)
- log: `local_test_order_changed_seed_L2_20261027_175549.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01|ops=1 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01|ops=1`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={'overload': 1}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261027175800.log
CP local L1: unlocked 4 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=157 tasks=87 loads=257 est_vars=1293; L1 roots=155 tasks=85 loads=251 est_vars=1263; caps roots=1500 tasks=2500 vars=60000
CP local level=2 already covers all movable roots; using level=3 global
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=order applied=87 window_late=0 ok
```

## L3 (exit=0, 5.2s)
- log: `local_test_order_changed_seed_L3_20261027_175549.log`
- bump: `before=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=10|qty=20|planned=20|delay=2 days 08:00:01|ops=1 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|delay=2 days 08:00:01|ops=1`
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|prio=100|qty=20|planned=20|due=2026-10-16|delay=00:00:00
```
- ops:
```
DLVR|qty=20|2026-10-16 23:59:59+08->2026-10-16 23:59:59+08|status=proposed
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=True stage=solution_applied schedule_problems={}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261027175809.log
CP local L1: unlocked 4 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=157 tasks=87 loads=257 est_vars=1293; L1 roots=155 tasks=85 loads=251 est_vars=1263; caps roots=1500 tasks=2500 vars=60000
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=order applied=87 window_late=0 ok
```
