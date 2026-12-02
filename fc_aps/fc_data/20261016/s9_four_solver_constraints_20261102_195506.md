# scenario9 four-solver constraint smoke @ 20261102_195506

**0/4 solvers passed**
- constraint=`capa,mfg_lt,po_lt` plantype=1 (API default)
- case: order change-qty auto → `FC_ALARM_QYJG_01.04.00094B_20261016_R00212` qty=40

## mrp pass=False (9.2s)
- http=202 final=`Done` qty_ok=False constraint_seen=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261102195512.log`
- outcomes:
```
(none)
```

## fas pass=False (6.1s)
- http=202 final=`Done` qty_ok=False constraint_seen=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261102195524.log`
- outcomes:
```
(none)
```

## cp pass=False (6.1s)
- http=202 final=`Failed` qty_ok=False constraint_seen=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261102195534.log`
- outcomes:
```
CP local outcome: fail (no exported assignments) type=order
```

## ga pass=False (6.1s)
- http=202 final=`Done` qty_ok=False constraint_seen=False
- dem=`FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=0|due=2026-10-16`
- engine=`/home/c/ccapps/logs/CCAPPS_scenario9-20261102195544.log`
- outcomes:
```
(none)
```
