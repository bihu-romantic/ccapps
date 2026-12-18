# scenario9 four-solver constraint smoke @ 20261103_091432

**4/4 solvers passed**
- constraint=`capa,mfg_lt,po_lt` plantype=1 (API default)
- case: order change-qty auto → `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` qty=40

## mrp pass=True (9.2s)
- http=202 final=`Done` qty_ok=True scope_empty=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261103091438.log`
- outcomes:
```
CP local reschedule (重调度): type=order level=1 auto affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=17 ok
```

## fas pass=True (6.1s)
- http=202 final=`Done` qty_ok=True scope_empty=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261103091451.log`
- outcomes:
```
CP local reschedule (重调度): type=order level=1 auto affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
Plan constraints applied (FAS): plantype=1 bits=52 capa=1 fence=0 mfg_lt=1 po_lt=1
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=17 ok
```

## cp pass=True (12.1s)
- http=202 final=`Done` qty_ok=True scope_empty=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261103091501.log`
- outcomes:
```
CP local reschedule (重调度): type=order level=1 explicit affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=3 level2_neighbors=58 bom_expanded_roots=70 hot_roots=73 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP preflight soft (local reschedule): baseline seed not feasible; continuing search
CP local outcome: fail (no exported assignments) type=order
CP local reschedule (重调度): type=order level=2 explicit affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=3 level2_neighbors=58 bom_expanded_roots=70 hot_roots=157 frozen_roots=2 frozen_nodes=3 (non-hot confirmed for this solve)
CP preflight soft (local reschedule): baseline seed not feasible; continuing search
CP local outcome: type=order applied=86 named=1 incomplete=0 named_late=0 window_late=0 ok
```

## ga pass=True (36.1s)
- http=202 final=`Done` qty_ok=True scope_empty=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261103091517.log`
- outcomes:
```
CP local reschedule (重调度): type=order level=1 auto affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=17 ok
CP local reschedule (重调度): type=order level=1 auto affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=71 hot_roots=72 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
Plan constraints applied (MRP/GA): plantype=1 bits=52 capa=1 fence=0 mfg_lt=1 po_lt=1
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=1 ok
```
