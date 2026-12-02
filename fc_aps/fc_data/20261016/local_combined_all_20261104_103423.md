# category=all combined smoke @ 20261104_103423

## order + resource
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; resource H01 window capacity=0
- exit=1 elapsed=66.1s ok=False
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_resource_20261104_103423.log`

```
engine=CCAPPS_scenario9-20261104103427.log
CP local resource-change set: H01
CP local reschedule (重调度): type=all level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=24 level2_neighbors=38 bom_expanded_roots=87 hot_roots=111 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=3 wall=0.00198945s seed_feasible=0 conflicts=1
CP preflight solver conflicts: status=3 wall=0.00198945s num_conflicts=0 num_branches=0 num_binary_propagations=0
CP preflight soft (local reschedule): baseline seed not feasible; continuing search
CP local outcome: type=all applied=34 order_incomplete=0 material_shortages=0 capacity_overloads=0 loads_on_changed=0 named_late=1 window_late=8 ok
```

## material + resource
- apply: material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20; resource H01 window capacity=0
- exit=0 elapsed=66.7s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_material_resource_20261104_103423.log`

```
engine=CCAPPS_scenario9-20261104103537.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local resource-change set: H01
CP local reschedule (重调度): type=all level=1 explicit affected_materials=1 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=23 level2_neighbors=38 bom_expanded_roots=88 hot_roots=111 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=3 wall=0.00606821s seed_feasible=0 conflicts=1
CP preflight solver conflicts: status=3 wall=0.00606821s num_conflicts=0 num_branches=0 num_binary_propagations=0
CP preflight soft (local reschedule): baseline seed not feasible; continuing search
CP local outcome: type=all applied=34 order_incomplete=0 material_shortages=0 capacity_overloads=0 loads_on_changed=0 named_late=0 window_late=8 ok
```

## order + material
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20
- exit=1 elapsed=4.5s ok=False
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_material_20261104_103423.log`

```
engine=CCAPPS_scenario9-20261104103647.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (重调度): type=all level=1 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=58 bom_expanded_roots=70 hot_roots=72 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: fail (no exported assignments) type=all
```

## order + material + resource
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20; resource H01 window capacity=0
- exit=0 elapsed=4.5s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_material_resource_20261104_103423.log`

```
engine=CCAPPS_scenario9-20261104103655.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local resource-change set: H01
CP local reschedule (重调度): type=all level=1 explicit affected_materials=1 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=24 level2_neighbors=38 bom_expanded_roots=88 hot_roots=112 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=3 wall=0.00210881s seed_feasible=0 conflicts=1
CP preflight solver conflicts: status=3 wall=0.00210881s num_conflicts=0 num_branches=0 num_binary_propagations=0
CP preflight soft (local reschedule): baseline seed not feasible; continuing search
CP local outcome: fail (no exported assignments) type=all
```

**PASS**=False
