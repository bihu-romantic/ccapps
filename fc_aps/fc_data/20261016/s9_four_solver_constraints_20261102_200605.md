# scenario9 four-solver constraint smoke @ 20261102_200605

**1/1 solvers passed**
- constraint=`capa,mfg_lt,po_lt` plantype=1 (API default)
- case: order change-qty auto → `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` qty=40

## mrp pass=True (6.2s)
- http=202 final=`Done` qty_ok=True scope_empty=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261102200611.log`
- outcomes:
```
CP local reschedule (重调度): type=order level=1 auto affected_materials=0 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=1 level2_neighbors=58 bom_expanded_roots=70 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=17 ok
```
