# focused material delay (default+PO) @ 20261029_135444

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L1 (exit=0, 5.8s, pass=True)
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=20.00000000|arr=2026-10-18 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-19 07:08:38+08 last=2026-10-19 07:39:38+08 use=20.00
before_arrival_consumers=0
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=1 local_ok=False stage=solution_applied schedule_problems={'material shortage': 1}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029135448.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (局部重调度): type=material level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=material applied=1 changed_materials=1 shortages_left=1 unresolved
```

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L3 (exit=0, 5.9s, pass=False)
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=20.00000000|arr=2026-10-18 08:00:00+08|status=confirmed`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=20.00000000 arr=2026-10-18 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
```
INFO CP local skip-supply: keeping loaded plan, running CP only (no FAS/MRP rebuild)
WARNING CP soft preflight: 3 open demands in the 3-day window incomplete after FAS; continuing CP (cp.abort_on_conflict=0). samples: FC_UNIN_QYJG_01.04.00800_WWDDQYJG2610106513_R00122(0/360), FC_UNIN_QY_01.04.00776_SCQY2610000136_R00196(0/300), FC_UNIN_QY_01.04.00978_SCQY2610000136_R00374(0/600)
INFO CP result validation: applied=87 local_ok=False stage=solution_applied schedule_problems={'material shortage': 1}
EXIT:0
```
engine:
```
engine=CCAPPS_scenario9-20261029135457.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=material applied=87 changed_materials=1 shortages_left=1 unresolved
```
