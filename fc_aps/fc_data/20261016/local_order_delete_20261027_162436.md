# scenario9 local delete-order @ 20261027_162436

## Verdict
- Delete `R00373` (H01×1200) then local `type=order`: **L3 ok** (`applied=4 local_ok=True`), 3 incomplete UNIN pulled onto H01 starting `2026-10-19 07:58` (was horizon dump `10-29`).
- **L2** applied but finishes `10-22~10-24` (`local_ok=False`). **L1** no CP solution (`applied=0`); leftover MRP candidates at `10-29` (rollback incomplete).
- L3 process later aborted (`corrupted double-linked list` on last_currentdate); plan export already done.
- Script: `fc_data/20261016/test_local_order_delete_s9.py`

- delete: `FC_UNIN_QY_01.04.00978_SCQY2610000165_R00373` (baseline fully planned 1200 on H01)
- expect incomplete seeds: `FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122`, `FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196`, `FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374`

## L1 (exit=0, 5.4s)
- log: `local_test_order_delete_L1_20261027_162436.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- incomplete before delete:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=0|due=2027-05-01
```
- incomplete after local:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=360|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=300|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=600|due=2027-05-01
```
- seed MOs after:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|MO qty=360|2026-10-29 17:48:00+08->2026-10-30 00:00:00+08
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|MO qty=300|2026-10-29 17:40:00+08->2026-10-30 00:00:00+08
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|MO qty=600|2026-10-29 11:20:00+08->2026-10-30 00:00:00+08
```
- H01 loads in 3-day window after:
```
?|2026-10-16 08:00:01+08|2026-10-16 08:12:04+08|qty=10
?|2026-10-16 08:12:05+08|2026-10-16 08:17:05+08|qty=5
?|2026-10-16 08:32:04+08|2026-10-16 09:37:56+08|qty=52
?|2026-10-16 09:38:31+08|2026-10-16 10:02:31+08|qty=24
?|2026-10-16 10:02:31+08|2026-10-16 10:26:31+08|qty=24
?|2026-10-16 10:26:31+08|2026-10-16 19:08:21+08|qty=505
?|2026-10-16 19:08:21+08|2026-10-16 19:26:05+08|qty=7
FC_UNIN_QYJG_01.04.00648_WWDDQYJG2610106592_R00366|2026-10-16 19:26:05+08|2026-10-17 07:26:05+08|qty=720
?|2026-10-17 07:26:05+08|2026-10-17 08:02:14+08|qty=30
?|2026-10-17 08:08:05+08|2026-10-17 08:32:05+08|qty=24
?|2026-10-17 08:32:05+08|2026-10-17 08:56:05+08|qty=24
FC_UNIN_QY_01.04.00774_SCQY2610000165_R00190|2026-10-17 08:56:05+08|2026-10-17 10:12:05+08|qty=60
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 9 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=255 owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=259 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 1}
INFO Rolled back unapplied CP candidate expansion
EXIT:0
```

## L2 (exit=0, 5.9s)
- log: `local_test_order_delete_L2_20261027_162436.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- incomplete before delete:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=0|due=2027-05-01
```
- incomplete after local:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=360|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=300|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=600|due=2027-05-01
```
- seed MOs after:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|MO qty=360|2026-10-22 23:59:59+08->2026-10-23 06:11:59+08
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|MO qty=300|2026-10-23 06:11:59+08->2026-10-23 12:31:59+08
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|MO qty=600|2026-10-23 12:31:59+08->2026-10-24 01:11:59+08
```
- H01 loads in 3-day window after:
```
?|2026-10-16 08:00:01+08|2026-10-16 08:12:04+08|qty=10
?|2026-10-16 08:12:05+08|2026-10-16 08:17:05+08|qty=5
?|2026-10-16 08:32:04+08|2026-10-16 09:37:56+08|qty=52
?|2026-10-16 09:38:31+08|2026-10-16 10:02:31+08|qty=24
?|2026-10-16 10:02:31+08|2026-10-16 10:26:31+08|qty=24
?|2026-10-16 10:26:31+08|2026-10-16 19:08:21+08|qty=505
?|2026-10-16 19:08:21+08|2026-10-16 19:26:05+08|qty=7
FC_UNIN_QYJG_01.04.00648_WWDDQYJG2610106592_R00366|2026-10-16 19:26:05+08|2026-10-17 07:26:05+08|qty=720
?|2026-10-17 07:26:05+08|2026-10-17 08:02:14+08|qty=30
?|2026-10-17 08:08:05+08|2026-10-17 08:32:05+08|qty=24
?|2026-10-17 08:32:05+08|2026-10-17 08:56:05+08|qty=24
FC_UNIN_QY_01.04.00774_SCQY2610000165_R00190|2026-10-17 08:56:05+08|2026-10-17 10:12:05+08|qty=60
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 9 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=255 owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=259 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=4 local_ok=False stage=solution_applied schedule_problems={'material shortage': 2, 'overload': 1}
INFO Kept CP candidate expansion (4 assignments applied)
EXIT:0
```

## L3 (exit=1, 5.3s)
- log: `local_test_order_delete_L3_20261027_162436.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H01@2026-10-17 qty=1200
MOLD_FC-W-03105@2026-10-17 qty=1200
PERSON_制造部4工段@2026-10-17 qty=1200`
- incomplete before delete:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=0|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=0|due=2027-05-01
```
- incomplete after local:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|qty=360|planned=360|due=2027-05-01
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|qty=300|planned=300|due=2027-05-01
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|qty=600|planned=600|due=2027-05-01
```
- seed MOs after:
```
FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122|MO qty=360|2026-10-19 07:58:43+08->2026-10-19 14:10:43+08
FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196|MO qty=300|2026-10-19 14:10:43+08->2026-10-19 20:30:43+08
FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374|MO qty=600|2026-10-19 20:30:43+08->2026-10-20 09:10:43+08
```
- H01 loads in 3-day window after:
```
?|2026-10-16 08:00:01+08|2026-10-16 08:12:04+08|qty=10
?|2026-10-16 08:12:05+08|2026-10-16 08:17:05+08|qty=5
?|2026-10-16 08:32:04+08|2026-10-16 09:37:56+08|qty=52
?|2026-10-16 09:38:31+08|2026-10-16 10:02:31+08|qty=24
?|2026-10-16 10:02:31+08|2026-10-16 10:26:31+08|qty=24
?|2026-10-16 10:26:31+08|2026-10-16 19:08:21+08|qty=505
?|2026-10-16 19:08:21+08|2026-10-16 19:26:05+08|qty=7
FC_UNIN_QYJG_01.04.00648_WWDDQYJG2610106592_R00366|2026-10-16 19:26:05+08|2026-10-17 07:26:05+08|qty=720
?|2026-10-17 07:26:05+08|2026-10-17 08:02:14+08|qty=30
?|2026-10-17 08:08:05+08|2026-10-17 08:32:05+08|qty=24
?|2026-10-17 08:32:05+08|2026-10-17 08:56:05+08|qty=24
FC_UNIN_QY_01.04.00774_SCQY2610000165_R00190|2026-10-17 08:56:05+08|2026-10-17 10:12:05+08|qty=60
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 9 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_OP_SYNC_G_FC-W-03105_4 demand= owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=251 owner_demand=
INFO CP candidate detail: ref=254 op=FC_OP_SYNC_G_FC-W-03105_4__H01__P6 demand= owner=252 owner_demand=
INFO CP candidate detail: ref=255 op=FC_OP_SYNC_G_FC-W-03112_1 demand= owner= owner_demand=
INFO CP candidate detail: ref=256 op=FC_OP_SYNC_G_FC-W-03112_1__E11 demand= owner=255 owner_demand=
INFO CP candidate detail: ref=257 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=258 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=259 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=4 local_ok=True stage=solution_applied schedule_problems={}
INFO Kept CP candidate expansion (4 assignments applied)
EXIT:1
```
