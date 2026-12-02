# cut_qty material supply @ 20261029_141958
- item=04.09.00289 PO qty→5 arrive=2026-10-16 08:00:00+08

## 04.09.00289 供应数量→5 / L1 (exit=0, 5.3s, shortages_left=? ?, use=0)
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- MO142: `142 missing`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
engine:
```
engine=CCAPPS_scenario9-20261029142002.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (局部重调度): type=material level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: fail (no exported assignments) type=material
```

## 04.09.00289 供应数量→5 / L2 (exit=0, 125.6s, shortages_left=0 ok, use=0)
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- MO142: `142 missing`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
engine:
```
engine=CCAPPS_scenario9-20261029142011.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (局部重调度): type=material level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=material applied=81 changed_materials=1 shortages_left=0 ok
```

## 04.09.00289 供应数量→5 / L3 (exit=0, 5.4s, shortages_left=0 ok, use=0)
- apply: `buffer infinite|onhand=20.00000000 -> default|onhand=0.00000000; PO_TEST_04.09.00289|qty=5.00000000|arr=2026-10-16 08:00:00+08|status=confirmed`
- MO142: `142 missing`
- before:
```
buffer type=default onhand=0.00000000
STCK qty=0.00000000 arr=1971-01-01 00:00:00+08 status=closed
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
1 consumers first=2026-10-16 10:16:24+08 last=2026-10-16 10:47:24+08 use=20.00
before_arrival_consumers=1
```
- after:
```
buffer type=default onhand=0.00000000
STCK missing
PO qty=5.00000000 arr=2026-10-16 08:00:00+08 status=confirmed
0 consumers first=none last=none use=0
before_arrival_consumers=0
```
engine:
```
engine=CCAPPS_scenario9-20261029142220.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local selected level=3 global; no work orders are frozen
CP local outcome: type=material applied=86 changed_materials=1 shortages_left=0 ok
```
