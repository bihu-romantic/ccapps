# optimized material delay L2 @ 20261029_140845

## 04.09.00289 到货推迟→2026-10-18 08:00:00+08 / L2 (exit=0, 125.5s, pass=True)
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
1 consumers first=2026-10-18 08:00:00+08 last=2026-10-18 08:31:00+08 use=20.00
before_arrival_consumers=0
```
engine:
```
engine=CCAPPS_scenario9-20261029140848.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (局部重调度): type=material level=2 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=155 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP local outcome: type=material applied=82 changed_materials=1 shortages_left=0 ok
```
