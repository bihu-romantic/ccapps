# category=all combined smoke @ 20261030_153037

## order + resource
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; resource H01 window capacity=0
- exit=0 elapsed=4.8s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_resource_20261030_153037.log`

```
engine=CCAPPS_scenario9-20261030153041.log
CP local resource-change set: H01
CP local reschedule (局部重调度): type=all level=1 explicit affected_materials=0 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=24 level2_neighbors=38 bom_expanded_roots=87 hot_roots=111 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=1 wall=0.00704641s seed_feasible=0 conflicts=0
CP preflight solver conflicts: status=1 wall=0.00704641s num_conflicts=0 num_branches=0 num_binary_propagations=0 solution_info='Possible integer overflow in objective: vars: 492
CP preflight inconclusive (status=1); continuing for local/advisory repair
CP local outcome: fail (no exported assignments) type=all
```

## material + resource
- apply: material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20; resource H01 window capacity=0
- exit=0 elapsed=4.2s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_material_resource_20261030_153037.log`

```
engine=CCAPPS_scenario9-20261030153048.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local resource-change set: H01
CP local reschedule (局部重调度): type=all level=1 explicit affected_materials=1 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=23 level2_neighbors=38 bom_expanded_roots=88 hot_roots=111 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=1 wall=0.00110751s seed_feasible=0 conflicts=0
CP preflight solver conflicts: status=1 wall=0.00110751s num_conflicts=0 num_branches=0 num_binary_propagations=0 solution_info='Possible integer overflow in objective: vars: 492
CP preflight inconclusive (status=1); continuing for local/advisory repair
CP local outcome: fail (no exported assignments) type=all
```

## order + material
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20
- exit=0 elapsed=4.2s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_material_20261030_153037.log`

```
engine=CCAPPS_scenario9-20261030153056.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local reschedule (局部重调度): type=all level=1 explicit affected_materials=1 affected_resources=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=58 bom_expanded_roots=70 hot_roots=72 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local outcome: fail (no exported assignments) type=all
```

## order + material + resource
- apply: order FC_ALARM_QYJG_01.04.00094B_20261016_R00212 qty 20->40; material 04.09.00289 PO arrive 2026-10-18 08:00:00+08 qty=20; resource H01 window capacity=0
- exit=0 elapsed=4.3s ok=True
- type_all=True entered=True hard_blocked=False
- log=`local_all_order_material_resource_20261030_153037.log`

```
engine=CCAPPS_scenario9-20261030153103.log
CP local material-change set: 04.09.00289 @ FC_FACTORY
CP local resource-change set: H01
CP local reschedule (局部重调度): type=all level=1 explicit affected_materials=1 affected_resources=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=24 level2_neighbors=38 bom_expanded_roots=88 hot_roots=112 frozen_roots=46 frozen_nodes=81 (non-hot confirmed for this solve)
CP preflight model check: status=1 wall=0.00123684s seed_feasible=0 conflicts=0
CP preflight solver conflicts: status=1 wall=0.00123684s num_conflicts=0 num_branches=0 num_binary_propagations=0 solution_info='Possible integer overflow in objective: vars: 492
CP preflight inconclusive (status=1); continuing for local/advisory repair
CP local outcome: fail (no exported assignments) type=all
```

**PASS**=True
