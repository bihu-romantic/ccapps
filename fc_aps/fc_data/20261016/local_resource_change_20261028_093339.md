# scenario9 resource-change (H01 down) @ 20261028_093339
- broken: `H01` maximum→0
- type=`resource`, `cp.local_changed_resources=H01`, skip_supply=1
- seed = roots still loaded on changed resource in window

## L1 (exit=0, 5.2s)
- log: `local_test_resource_change_L1_20261028_093339.log`
- break: `before=H01|max=1.00000000|constrained=true after=H01|max=0.00000000|constrained=true`
- H01 before: `8 loads; samples: FC_OP_SYNC_G_FCM-W2238_1__H01__P3@2026-10-16 08:00:01->2026-10-16 08:12:04|qty=10 ; FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:05->2026-10-16 08:17:05|qty=5 ; FC_UNIN_OP_R00190_01.04.00774_1P1@2026-10-16 08:17:05->2026-10-16 08:31:01|qty=11 ; FC_OP_01.04.00789__H01__P6@2026-10-16 08:32:04->2026-10-16 09:37:56|qty=52 ; FC_OP_01.04.00956__H01__P3@2026-10-16 09:38:31->2026-10-16 10:02:31|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 10:02:31->2026-10-16 10:26:31|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 10:26:31->2026-10-16 19:08:21|qty=505 ; FC_OP_01.04.00789__H01__P3@2026-10-16 19:08:21->2026-10-16 19:26:05|qty=7`
- H01 after: `8 loads; samples: FC_OP_SYNC_G_FCM-W2238_1__H01__P3@2026-10-16 08:00:01->2026-10-16 08:12:03|qty=10 ; FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:05->2026-10-16 08:17:05|qty=5 ; FC_OP_01.04.00789__H01__P6@2026-10-16 08:32:04->2026-10-16 09:37:56|qty=52 ; FC_OP_01.04.00956__H01__P3@2026-10-16 09:38:31->2026-10-16 10:02:31|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 10:02:31->2026-10-16 10:26:31|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 10:26:31->2026-10-16 19:08:21|qty=505 ; FC_OP_01.04.00789__H01__P3@2026-10-16 19:08:21->2026-10-16 19:26:05|qty=7 ; FC_UNIN_QYJG_01.04.00648_WWDDQYJG2610106592_R00366@2026-10-16 19:26:05->2026-10-17 07:26:05|qty=720`
- machine loads before:
```
H01=23
H02=13
H03=18
H04=9
```
- machine loads after:
```
H01=22
H02=13
H03=17
H04=9
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=40 local_ok=False stage=solution_applied schedule_problems={'overload': 9}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028093343.log
CP local resource-change set: H01
CP local L1: unlocked 70 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=155 tasks=85 loads=251 est_vars=1263; L1 roots=110 tasks=40 loads=116 est_vars=588; caps roots=1500 tasks=2500 vars=60000
CP local hot-root list (level=1 n=110): {101 FC_OP_01.04.00789 qty=7} {102 FC_OP_01.04.00789 qty=7} {107 FC_OP_01.04.00954 qty=24} {108 FC_OP_01.04.00955 qty=24} {110 FC_OP_01.04.00956 qty=24} {112 FC_OP_01.04.00957 qty=24} {127 FC_OP_SYNC_G_FC-W-03112_1 qty=52} {128 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {129 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {130 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {131 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {149 FC_OP_SYNC_G_FCM-W2238_1 qty=10} {153 FC_OP_SYNC_G_FCM-W2356_1 qty=30} {156 FC_OP_SYNC_G_FCM-W2404_1 qty=30} {158 FC_OP_SYNC_G_FCM-W2405_1 qty=30} {172 FC_UNIN_OP_R00366_01.04.00648_1P1 qty=5} {181 Ship 01.04.00094B @ FC_FACTORY qty=20} {182 Ship 01.04.00110B @ FC_FACTORY qty=5} {183 Ship 01.04.00111B @ FC_FACTORY qty=18} {184 Ship 01.04.00115B @ FC_FACTORY qty=18} {185 Ship 01.04.00368 @ FC_FACTORY qty=53} {186 Ship 01.04.00368 @ FC_FACTORY qty=37} {187 Ship 01.04.00534 @ FC_FACTORY qty=10} {188 Ship 01.04.00599 @ FC_FACTORY qty=2} {189 Ship 01.04.00605 @ FC_FACTORY qty=30} {190 Ship 01.04.00605 @ FC_FACTORY qty=90} {191 Ship 01.04.00605 @ FC_FACTORY qty=30} {192 Ship 01.04.00605 @ FC_FACTORY qty=30} {193 Ship 01.04.00605 @ FC_FACTORY qty=60} {194 Ship 01.04.00607 @ FC_FACTORY qty=30} {195 Ship 01.04.00607 @ FC_FACTORY qty=30} {196 Ship 01.04.00607 @ FC_FACTORY qty=60} {197 Ship 01.04.00608 @ FC_FACTORY qty=76} {198 Ship 01.04.00644 @ FC_FACTORY qty=15} {199 Ship 01.04.00644 @ FC_FACTORY qty=390} {200 Ship 01.04.00644 @ FC_FACTORY qty=470} {201 Ship 01.04.00644 @ FC_FACTORY qty=390} {202 Ship 01.04.00646 @ FC_FACTORY qty=425} {203 Ship 01.04.00646 @ FC_FACTORY qty=390} {204 Ship 01.04.00647 @ FC_FACTORY qty=530} {205 Ship 01.04.00647 @ FC_FACTORY qty=320} {206 Ship 01.04.00648 @ FC_FACTORY qty=5} {207 Ship 01.04.00648 @ FC_FACTORY qty=390} {208 Ship 01.04.00648 @ FC_FACTORY qty=460} {209 Ship 01.04.00652 @ FC_FACTORY qty=18} {210 Ship 01.04.00652 @ FC_FACTORY qty=90} {211 Ship 01.04.00652 @ FC_FACTORY qty=30} {212 Ship 01.04.00652 @ FC_FACTORY qty=30} {213 Ship 01.04.00652 @ FC_FACTORY qty=60} {214 Ship 01.04.00658 @ FC_FACTORY qty=670} {215 Ship 01.04.00658 @ FC_FACTORY qty=396} {216 Ship 01.04.00659 @ FC_FACTORY qty=412} {217 Ship 01.04.00697 @ FC_FACTORY qty=43} {218 Ship 01.04.00697 @ FC_FACTORY qty=540} {219 Ship 01.04.00697 @ FC_FACTORY qty=540} {220 Ship 01.04.00697 @ FC_FACTORY qty=611} {221 Ship 01.04.00713 @ FC_FACTORY qty=60} {222 Ship 01.04.00774 @ FC_FACTORY qty=11} {223 Ship 01.04.00775 @ FC_FACTORY qty=174} {224 Ship 01.04.00775 @ FC_FACTORY qty=510} {225 Ship 01.04.00775 @ FC_FACTORY qty=522} {226 Ship 01.04.00775 @ FC_FACTORY qty=510} {227 Ship 01.04.00779B @ FC_FACTORY qty=14} {228 Ship 01.04.00789 @ FC_FACTORY qty=52} {229 Ship 01.04.00789 @ FC_FACTORY qty=7} {230 Ship 01.04.00789 @ FC_FACTORY qty=7} {231 Ship 01.04.00789 @ FC_FACTORY qty=7} {232 Ship 01.04.00789 @ FC_FACTORY qty=7} {233 Ship 01.04.00790 @ FC_FACTORY qty=500} {234 Ship 01.04.00790 @ FC_FACTORY qty=515} {235 Ship 01.04.00790 @ FC_FACTORY qty=500} {236 Ship 01.04.00791 @ FC_FACTORY qty=480} {237 Ship 01.04.00791 @ FC_FACTORY qty=510} {238 Ship 01.04.00791 @ FC_FACTORY qty=510} {239 Ship 01.04.00792 @ FC_FACTORY qty=467} {240 Ship 01.04.00797 @ FC_FACTORY qty=184} {241 Ship 01.04.00797 @ FC_FACTORY qty=8} {242 Ship 01.04.00799 @ FC_FACTORY qty=290} {243 Ship 01.04.00799 @ FC_FACTORY qty=356} {244 Ship 01.04.00800 @ FC_FACTORY qty=200} ...
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=40 changed_resources=1 loads_left_on_changed=22 unresolved
```

## L2 (exit=0, 125.3s)
- log: `local_test_resource_change_L2_20261028_093339.log`
- break: `before=H01|max=1.00000000|constrained=true after=H01|max=0.00000000|constrained=true`
- H01 before: `8 loads; samples: FC_OP_SYNC_G_FCM-W2238_1__H01__P3@2026-10-16 08:00:01->2026-10-16 08:12:04|qty=10 ; FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:05->2026-10-16 08:17:05|qty=5 ; FC_UNIN_OP_R00190_01.04.00774_1P1@2026-10-16 08:17:05->2026-10-16 08:31:01|qty=11 ; FC_OP_01.04.00789__H01__P6@2026-10-16 08:32:04->2026-10-16 09:37:56|qty=52 ; FC_OP_01.04.00956__H01__P3@2026-10-16 09:38:31->2026-10-16 10:02:31|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 10:02:31->2026-10-16 10:26:31|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 10:26:31->2026-10-16 19:08:21|qty=505 ; FC_OP_01.04.00789__H01__P3@2026-10-16 19:08:21->2026-10-16 19:26:05|qty=7`
- H01 after: `8 loads; samples: FC_OP_SYNC_G_FCM-W2238_1__H01__P3@2026-10-16 08:00:00->2026-10-16 08:12:02|qty=10 ; FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:02->2026-10-16 08:17:02|qty=5 ; FC_OP_SYNC_G_FCM-W1182_2__H01__P5@2026-10-16 08:17:02->2026-10-16 08:24:32|qty=5 ; FC_OP_01.04.00956__H01__P3@2026-10-16 08:24:32->2026-10-16 08:48:32|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 08:48:32->2026-10-16 09:12:32|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 09:12:32->2026-10-16 17:54:22|qty=505 ; FC_OP_SYNC_G_FCM-W2466_4__H01__P3@2026-10-16 17:54:22->2026-10-16 18:56:22|qty=60 ; FC_OP_SYNC_G_FC-W-03371_1__H01__P5@2026-10-16 18:56:22->2026-10-16 19:04:38|qty=8`
- machine loads before:
```
H01=23
H02=13
H03=18
H04=9
```
- machine loads after:
```
H01=24
H02=16
H03=3
H04=11
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=82 local_ok=False stage=solution_applied schedule_problems={'overload': 2}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028093351.log
CP local resource-change set: H01
CP local L1: unlocked 70 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=155 tasks=85 loads=251 est_vars=1263; L1 roots=110 tasks=40 loads=116 est_vars=588; caps roots=1500 tasks=2500 vars=60000
CP local hot-root list (level=2 n=155): {100 FC_OP_01.04.00789 qty=7} {101 FC_OP_01.04.00789 qty=7} {102 FC_OP_01.04.00789 qty=7} {107 FC_OP_01.04.00954 qty=24} {108 FC_OP_01.04.00955 qty=24} {110 FC_OP_01.04.00956 qty=24} {112 FC_OP_01.04.00957 qty=24} {114 FC_OP_03.01.03839 qty=18} {115 FC_OP_SYNC_G_FC-W-02611_1 qty=610.993} {116 FC_OP_SYNC_G_FC-W-02611_1 qty=540} {117 FC_OP_SYNC_G_FC-W-02611_1 qty=540} {118 FC_OP_SYNC_G_FC-W-03080_2 qty=510} {119 FC_OP_SYNC_G_FC-W-03080_2 qty=174} {120 FC_OP_SYNC_G_FC-W-03080_2 qty=522} {121 FC_OP_SYNC_G_FC-W-03080_2 qty=510} {122 FC_OP_SYNC_G_FC-W-03093_3 qty=14} {124 FC_OP_SYNC_G_FC-W-03106_2 qty=510} {125 FC_OP_SYNC_G_FC-W-03106_2 qty=510} {126 FC_OP_SYNC_G_FC-W-03106_2 qty=13} {127 FC_OP_SYNC_G_FC-W-03112_1 qty=52} {128 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {129 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {130 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {131 FC_OP_SYNC_G_FC-W-03112_1 qty=7} {138 FC_OP_SYNC_G_FC-W-03158_1 qty=14} {140 FC_OP_SYNC_G_FCM-Q39-0111-1123_1 qty=26} {141 FC_OP_SYNC_G_FCM-QY-003_11 qty=20} {143 FC_OP_SYNC_G_FCM-W1182_2 qty=5} {144 FC_OP_SYNC_G_FCM-W1182_2 qty=13} {147 FC_OP_SYNC_G_FCM-W1441_3 qty=18} {149 FC_OP_SYNC_G_FCM-W2238_1 qty=10} {15 FC_UNIN_OP_R00287_01.04.00605_1P1 qty=440} {151 FC_OP_SYNC_G_FCM-W2350_4 qty=2} {153 FC_OP_SYNC_G_FCM-W2356_1 qty=30} {155 FC_OP_SYNC_G_FCM-W2357_1 qty=44} {156 FC_OP_SYNC_G_FCM-W2404_1 qty=30} {158 FC_OP_SYNC_G_FCM-W2405_1 qty=30} {160 FC_OP_SYNC_G_FCM-W2422_3 qty=15} {161 FC_OP_SYNC_G_FCM-W2422_3 qty=390} {162 FC_OP_SYNC_G_FCM-W2422_3 qty=450} {163 FC_OP_SYNC_G_FCM-W2444_2 qty=135} {164 FC_OP_SYNC_G_FCM-W2466_1 qty=412} {165 FC_OP_SYNC_G_FCM-W2466_4 qty=60} {168 FC_UNIN_OP_R00268_01.04.00652 qty=440} {17 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {171 FC_UNIN_OP_R00302_01.04.00646_1P1 qty=410} {172 FC_UNIN_OP_R00366_01.04.00648_1P1 qty=5} {173 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {181 Ship 01.04.00094B @ FC_FACTORY qty=20} {182 Ship 01.04.00110B @ FC_FACTORY qty=5} {183 Ship 01.04.00111B @ FC_FACTORY qty=18} {184 Ship 01.04.00115B @ FC_FACTORY qty=18} {185 Ship 01.04.00368 @ FC_FACTORY qty=53} {186 Ship 01.04.00368 @ FC_FACTORY qty=37} {187 Ship 01.04.00534 @ FC_FACTORY qty=10} {188 Ship 01.04.00599 @ FC_FACTORY qty=2} {189 Ship 01.04.00605 @ FC_FACTORY qty=30} {19 FC_UNIN_OP_R00415_03.01.03846_1P1 qty=36} {190 Ship 01.04.00605 @ FC_FACTORY qty=90} {191 Ship 01.04.00605 @ FC_FACTORY qty=30} {192 Ship 01.04.00605 @ FC_FACTORY qty=30} {193 Ship 01.04.00605 @ FC_FACTORY qty=60} {194 Ship 01.04.00607 @ FC_FACTORY qty=30} {195 Ship 01.04.00607 @ FC_FACTORY qty=30} {196 Ship 01.04.00607 @ FC_FACTORY qty=60} {197 Ship 01.04.00608 @ FC_FACTORY qty=76} {198 Ship 01.04.00644 @ FC_FACTORY qty=15} {199 Ship 01.04.00644 @ FC_FACTORY qty=390} {200 Ship 01.04.00644 @ FC_FACTORY qty=470} {201 Ship 01.04.00644 @ FC_FACTORY qty=390} {202 Ship 01.04.00646 @ FC_FACTORY qty=425} {203 Ship 01.04.00646 @ FC_FACTORY qty=390} {204 Ship 01.04.00647 @ FC_FACTORY qty=530} {205 Ship 01.04.00647 @ FC_FACTORY qty=320} {206 Ship 01.04.00648 @ FC_FACTORY qty=5} {207 Ship 01.04.00648 @ FC_FACTORY qty=390} {208 Ship 01.04.00648 @ FC_FACTORY qty=460} {209 Ship 01.04.00652 @ FC_FACTORY qty=18} {210 Ship 01.04.00652 @ FC_FACTORY qty=90} {211 Ship 01.04.00652 @ FC_FACTORY qty=30} ...
CP local reschedule (局部重调度): type=resource level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=resource applied=82 changed_resources=1 loads_left_on_changed=24 unresolved
```

## L3 (exit=0, 5.5s)
- log: `local_test_resource_change_L3_20261028_093339.log`
- break: `before=H01|max=1.00000000|constrained=true after=H01|max=0.00000000|constrained=true`
- H01 before: `8 loads; samples: FC_OP_SYNC_G_FCM-W2238_1__H01__P3@2026-10-16 08:00:01->2026-10-16 08:12:04|qty=10 ; FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:05->2026-10-16 08:17:05|qty=5 ; FC_UNIN_OP_R00190_01.04.00774_1P1@2026-10-16 08:17:05->2026-10-16 08:31:01|qty=11 ; FC_OP_01.04.00789__H01__P6@2026-10-16 08:32:04->2026-10-16 09:37:56|qty=52 ; FC_OP_01.04.00956__H01__P3@2026-10-16 09:38:31->2026-10-16 10:02:31|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 10:02:31->2026-10-16 10:26:31|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 10:26:31->2026-10-16 19:08:21|qty=505 ; FC_OP_01.04.00789__H01__P3@2026-10-16 19:08:21->2026-10-16 19:26:05|qty=7`
- H01 after: `8 loads; samples: FC_UNIN_OP_R00366_01.04.00648_1P1@2026-10-16 08:12:05->2026-10-16 08:17:05|qty=5 ; FC_OP_01.04.00789__H01__P6@2026-10-16 08:32:04->2026-10-16 09:37:56|qty=52 ; FC_OP_01.04.00956__H01__P3@2026-10-16 09:38:31->2026-10-16 10:02:31|qty=24 ; FC_OP_01.04.00957__H01__P3@2026-10-16 10:02:31->2026-10-16 10:26:31|qty=24 ; FC_UNIN_OP_R00122_01.04.00800_1P1@2026-10-16 10:26:31->2026-10-16 19:08:21|qty=505 ; FC_OP_01.04.00789__H01__P3@2026-10-16 19:08:21->2026-10-16 19:26:05|qty=7 ; FC_UNIN_QYJG_01.04.00648_WWDDQYJG2610106592_R00366@2026-10-16 19:26:05->2026-10-17 07:26:05|qty=720 ; FC_OP_SYNC_G_FCM-W2356_1__H01__P3@2026-10-17 07:26:05->2026-10-17 08:02:14|qty=30`
- machine loads before:
```
H01=23
H02=13
H03=18
H04=9
```
- machine loads after:
```
H01=22
H02=12
H03=18
H04=9
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={'overload': 8}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261028093559.log
CP local resource-change set: H01
CP local L1: unlocked 70 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=155 tasks=85 loads=251 est_vars=1263; L1 roots=110 tasks=40 loads=116 est_vars=588; caps roots=1500 tasks=2500 vars=60000
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=resource applied=87 changed_resources=1 loads_left_on_changed=22 unresolved
```
