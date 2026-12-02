# API e2e change-qty local-reschedule @ 20261030_104923
- demand: `FC_ALARM_QYJG_01.04.00094B_20261016_R00212`
- quantity: 20 → 40
- level: 1
- prep: `old_qty=20 after=FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|ops=0`
- HTTP accept: `{'status': 'accepted', 'taskid': 605, 'scenario': 'scenario9', 'trigger': {'category': 'order', 'level': '1', 'new_orders': ['FC_ALARM_QYJG_01.04.00094B_20261016_R00212'], 'deleted_orders': ['FC_ALARM_QYJG_01.04.00094B_20261016_R00212'], 'materials': [], 'resources': []}, 'status_url': '/scenario9/execute/api/status/?id=605', 'log_url': '/scenario9/execute/api/log/?id=605'}`
- final: `{'status': 'Done', 'message': '', 'logfile': 'CCAPPS_scenario9-20261030104928.log', 'submitted': '2026-10-30 10:49:27.041083', 'started': '2026-10-30 10:49:28.010234', 'finished': '2026-10-30 10:49:33.372566'}`
- elapsed: 10.0s
- pass: **True** (task Done + local_ok/qty)
- demand after:
```
FC_ALARM_QYJG_01.04.00094B_20261016_R00212|qty=40|planned=40|due=2026-10-16|delay=13 days 00:00:01
```
- ops:
```
DLVR|qty=40|2026-10-30 00:00:00+08->2026-10-30 00:00:00+08|status=proposed
```
hits:
```
CP local cascade snapshot: 2631 operationplans
CP local L1: unlocked 69 root(s) outside window 2026-10-16T08:00:00..2026-10-19T08:00:00
CP local auto metrics: L3 roots=157 tasks=87 loads=257 est_vars=1293; L2 roots=155 tasks=85 loads=251 est_vars=1263; L1 roots=71 tasks=1 loads=3 est_vars=15; caps roots=1500 tasks=2500 vars=60000
CP local hot-root list (level=1 n=71): {182 Ship 01.04.00110B @ FC_FACTORY qty=5} {183 Ship 01.04.00111B @ FC_FACTORY qty=18} {184 Ship 01.04.00115B @ FC_FACTORY qty=18} {185 Ship 01.04.00368 @ FC_FACTORY qty=53} {186 Ship 01.04.00368 @ FC_FACTORY qty=37} {187 Ship 01.04.00534 @ FC_FACTORY qty=10} {188 Ship 01.04.00599 @ FC_FACTORY qty=2} {189 Ship 01.04.00605 @ FC_FACTORY qty=30} {190 Ship 01.04.00605 @ FC_FACTORY qty=90} {191 Ship 01.04.00605 @ FC_FACTORY qty=30} {192 Ship 01.04.00605 @ FC_FACTORY qty=30} {193 Ship 01.04.00605 @ FC_FACTORY qty=60} {194 Ship 01.04.00607 @ FC_FACTORY qty=30} {195 Ship 01.04.00607 @ FC_FACTORY qty=30} {196 Ship 01.04.00607 @ FC_FACTORY qty=60} {197 Ship 01.04.00608 @ FC_FACTORY qty=76} {198 Ship 01.04.00644 @ FC_FACTORY qty=15} {199 Ship 01.04.00644 @ FC_FACTORY qty=390} {200 Ship 01.04.00644 @ FC_FACTORY qty=470} {201 Ship 01.04.00644 @ FC_FACTORY qty=390} {202 Ship 01.04.00646 @ FC_FACTORY qty=425} {203 Ship 01.04.00646 @ FC_FACTORY qty=390} {204 Ship 01.04.00647 @ FC_FACTORY qty=530} {205 Ship 01.04.00647 @ FC_FACTORY qty=320} {206 Ship 01.04.00648 @ FC_FACTORY qty=5} {207 Ship 01.04.00648 @ FC_FACTORY qty=390} {208 Ship 01.04.00648 @ FC_FACTORY qty=460} {209 Ship 01.04.00652 @ FC_FACTORY qty=18} {210 Ship 01.04.00652 @ FC_FACTORY qty=90} {211 Ship 01.04.00652 @ FC_FACTORY qty=30} {212 Ship 01.04.00652 @ FC_FACTORY qty=30} {213 Ship 01.04.00652 @ FC_FACTORY qty=60} {214 Ship 01.04.00658 @ FC_FACTORY qty=670} {215 Ship 01.04.00658 @ FC_FACTORY qty=396} {216 Ship 01.04.00659 @ FC_FACTORY qty=412} {217 Ship 01.04.00697 @ FC_FACTORY qty=43} {218 Ship 01.04.00697 @ FC_FACTORY qty=540} {219 Ship 01.04.00697 @ FC_FACTORY qty=540} {220 Ship 01.04.00697 @ FC_FACTORY qty=611} {221 Ship 01.04.00713 @ FC_FACTORY qty=60} {222 Ship 01.04.00774 @ FC_FACTORY qty=11} {223 Ship 01.04.00775 @ FC_FACTORY qty=174} {224 Ship 01.04.00775 @ FC_FACTORY qty=510} {225 Ship 01.04.00775 @ FC_FACTORY qty=522} {226 Ship 01.04.00775 @ FC_FACTORY qty=510} {227 Ship 01.04.00779B @ FC_FACTORY qty=14} {228 Ship 01.04.00789 @ FC_FACTORY qty=52} {229 Ship 01.04.00789 @ FC_FACTORY qty=7} {230 Ship 01.04.00789 @ FC_FACTORY qty=7} {231 Ship 01.04.00789 @ FC_FACTORY qty=7} {232 Ship 01.04.00789 @ FC_FACTORY qty=7} {233 Ship 01.04.00790 @ FC_FACTORY qty=500} {234 Ship 01.04.00790 @ FC_FACTORY qty=515} {235 Ship 01.04.00790 @ FC_FACTORY qty=500} {236 Ship 01.04.00791 @ FC_FACTORY qty=480} {237 Ship 01.04.00791 @ FC_FACTORY qty=510} {238 Ship 01.04.00791 @ FC_FACTORY qty=510} {239 Ship 01.04.00792 @ FC_FACTORY qty=467} {240 Ship 01.04.00797 @ FC_FACTORY qty=184} {241 Ship 01.04.00797 @ FC_FACTORY qty=8} {242 Ship 01.04.00799 @ FC_FACTORY qty=290} {243 Ship 01.04.00799 @ FC_FACTORY qty=356} {244 Ship 01.04.00800 @ FC_FACTORY qty=200} {245 Ship 01.04.00800 @ FC_FACTORY qty=505} {246 Ship 01.04.00954 @ FC_FACTORY qty=24} {247 Ship 01.04.00955 @ FC_FACTORY qty=24} {248 Ship 01.04.00956 @ FC_FACTORY qty=24} {249 Ship 01.04.00957 @ FC_FACTORY qty=24} {250 Ship 01.04.00978 @ FC_FACTORY qty=326} {251 FC_OP_SYNC_G_FCM-QY-003_11 qty=40 INSERT} {253 Ship 01.04.00094B @ FC_FACTORY qty=40}
CP local reschedule (局部重调度): type=order level=1 explicit affected=0 range=2026-10-16T08:00:00..2026-10-19T08:00:00 direct_roots=2 level2_neighbors=58 bom_expanded_roots=69 hot_roots=71 frozen_roots=86 frozen_nodes=155 (non-hot confirmed for this solve)
CP local reschedule: baseline preflight is diagnostic only; continuing to repair
CP local insert: extend horizon 259200s -> 349243s (latest_frozen=259123s sum_dur=3720s slack=86400s)
CP local outcome: type=order applied=1 named=1 incomplete=0 named_late=1 window_late=1 unresolved
CP local cascade restored: 2631 operationplans, neutralized_extras=0 warnings=0
```
