# scenario9 local delete-order @ 20261027_162230
- delete: `FC_UNIN_QYJG_01.04.00646_WWDDQYJG2610106513_R00302` (baseline fully planned 800 on H03)
- expect incomplete seeds: `FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122`, `FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196`, `FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374`

## L1 (exit=0, 5.4s)
- log: `local_test_order_delete_L1_20261027_162230.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H03@2026-10-18 qty=800
MOLD_FCM-W2422@2026-10-18 qty=800
PERSON_制造部4工段@2026-10-18 qty=800`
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
- H03 loads 2026-10-18 after:
```
FC_UNIN_QYJG_01.04.00605_WWDDQYJG2610106592_R00287|2026-10-18|440
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 3 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 1}
INFO Rolled back unapplied CP candidate expansion
EXIT:0
```

## L2 (exit=0, 5.2s)
- log: `local_test_order_delete_L2_20261027_162230.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H03@2026-10-18 qty=800
MOLD_FCM-W2422@2026-10-18 qty=800
PERSON_制造部4工段@2026-10-18 qty=800`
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
- H03 loads 2026-10-18 after:
```
FC_UNIN_QYJG_01.04.00605_WWDDQYJG2610106592_R00287|2026-10-18|440
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 3 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 1}
INFO Rolled back unapplied CP candidate expansion
EXIT:0
```

## L3 (exit=0, 5.2s)
- log: `local_test_order_delete_L3_20261027_162230.log`
- deleted demand remaining rows: 0
- freed resources (pre-delete): `H03@2026-10-18 qty=800
MOLD_FCM-W2422@2026-10-18 qty=800
PERSON_制造部4工段@2026-10-18 qty=800`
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
- H03 loads 2026-10-18 after:
```
FC_UNIN_QYJG_01.04.00605_WWDDQYJG2610106592_R00287|2026-10-18|440
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP local insert: locking historical proposed plan; generating candidates only for unplanned demand
INFO CP local insert demands: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122,FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196,FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374
INFO CP candidate expansion added 3 operation plans for 3 incomplete demands
INFO CP local insert: tagged 3 manufacturing root(s)
INFO CP candidate detail: ref=251 op=FC_UNIN_OP_R00122_01.04.00800_1P1 demand=FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122 owner= owner_demand=
INFO CP candidate detail: ref=252 op=FC_UNIN_OP_R00196_01.04.00776_1P1 demand=FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196 owner= owner_demand=
INFO CP candidate detail: ref=253 op=FC_UNIN_OP_R00374_01.04.00978_1P1 demand=FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374 owner= owner_demand=
INFO Running CP-SAT after FAS (throughput, horizon 3 days, objective lexicographic, throughput=personnel, lot_split=0)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 1}
INFO Rolled back unapplied CP candidate expansion
EXIT:0
```
