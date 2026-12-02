# preflight hard/soft smoke 20261030_144058

H01 window capacity → 0; skip-supply CP on loaded baseline.

- apply: `H01|cal=CAL_H01_CAP_TEST`

## A hard (seed continue, local=0)
- exit=0 elapsed=5.4s
- hard_block=True conflict_lines=True
- log=`preflight_hard_A_20261030_144058.log`

```
engine=CCAPPS_scenario9-20261030144102.log
CP preflight model check: status=3 wall=0.00602145s seed_feasible=0 conflicts=1
CP preflight solver conflicts: status=3 wall=0.00602145s num_conflicts=0 num_branches=0 num_binary_propagations=0
CP preflight hard blocked: baseline seed is not a feasible CP solution; do not start CP-SAT search
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 8} (advisory; hard gate is model preflight)
INFO CP result validation: applied=0 local_ok=False stage=preflight_blocked schedule_problems={'material shortage': 2, 'overload': 8}
ERROR CP preflight hard blocked; conflicts: status=3 wall=0.00602145s num_conflicts=0 num_branches=0 num_binary_propagations=0
EXIT:0
```

## B soft (local reschedule=1)
- exit=0 elapsed=4.2s
- soft_ok=True hard_blocked=False
- log=`preflight_soft_B_20261030_144058.log`

```
engine=CCAPPS_scenario9-20261030144108.log
CP local reschedule (局部重调度): type=resource level=1 explicit affected=1 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=22 level2_neighbors=39 bom_expanded_roots=88 hot_roots=110 frozen_roots=47 frozen_nodes=83 (non-hot confirmed for this solve)
CP preflight model check: status=1 wall=0.0012558s seed_feasible=0 conflicts=0
CP preflight solver conflicts: status=1 wall=0.0012558s num_conflicts=0 num_branches=0 num_binary_propagations=0 solution_info='Possible integer overflow in objective: vars: 483
CP preflight inconclusive (status=1); continuing with advisory seed
CP local outcome: fail (no exported assignments) type=resource
WARNING CP soft preflight: engine problems before CP: {'material shortage': 2, 'overload': 8} (advisory; hard gate is model preflight)
INFO CP result validation: applied=0 local_ok=False stage=solver_no_solution schedule_problems={'material shortage': 2, 'overload': 8}
EXIT:0
```

**PASS**=True
