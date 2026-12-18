# 自带案例

案例数据文件实体存放在本目录；`ccAPPSdb/*/fixtures/` 中的同名文件是指向这里的软链接，`loaddata`、测试等原有导入入口照常可用。部署时需要把 `demo_data/` 与代码一起发布（容器内放在 `/app/demo_data`），否则软链接会失效。`battery_factory/data.json` 是可直接导入的业务输入 JSON。

```bash
demo_data/import.sh manufacturing_demo scenario10
```

导入会写入指定场景，同名记录更新；不会自动清空。导入时保留源日期，不再次平移。

## 场景1～5与源文件

已按当前数据库同步以下案例的主数据、订单、日历、供货路径、库存规则和业务参数。计划起点固定为本次快照日期；场景1数据库的 `today` 在源文件中保存为当日的具体日期。

| 场景 | 案例目录 | 内容 | 源计划起点 |
| --- | --- | --- | --- |
| 1 | manufacturing_demo | 家具厂 | 2026-11-26 |
| 2 | distribution_demo | 网球用品分销 | 2026-11-23 |
| 3 | jobshop | 机加工 | 2026-11-28 |
| 4 | job_schedule | 柔性作业车间 | 2026-11-23 |
| 5 | battery_factory | CCPL电池制造 | 2026-11-26 09:00 |

数据范围：

- 现有已批准、已确认的供应和在制单作为计划输入保留。
- 预测模型配置保留，预测数值、建议计划和执行结果在导入后重新生成。
- 报价、报价历史、用户偏好和执行日志保留在原数据库，不作为本次案例输入导出。
- 历史需求保持历史跨度，未把历史销量全部挤到当前日期。分销历史为每日模拟销量，已明确标记来源。

源文件同步工具只读取数据库，不修改场景：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/sync_demo_inputs_from_scenarios.py --report /tmp/case-input-preview.json
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/sync_demo_inputs_from_scenarios.py --apply --report /tmp/case-input-sync.json
```

## 其他案例

| 目录 | 内容 | 源计划起点 |
| --- | --- | --- |
| demo | 双工厂基础案例 | 2026-11-25 |
| flow_line | 流水线 | 2026-11-27 |
| fc_factory | 富城工厂，含当时的计划 | 原始日期2026-10-16，未修改 |

`furniture/` 是家具厂引擎模型和配套结果文件，不是额外的数据库案例，也不通过此脚本导入。

`shift_demo_dates.py` 只处理剩余的 demo 和 flow_line 两套案例，按整周调整源日期，不导入数据库：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/shift_demo_dates.py --reference 2026-11-26 --report /tmp/demo-dates-preview.json
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/shift_demo_dates.py --reference 2026-11-26 --apply --report /tmp/demo-dates-applied.json
```

## 电池案例的直接 JSON 导入

`battery_factory/data.json` 使用带模型名的 JSON 输入快照，以完整保留当前场景5的物料、层级、资源、日历及供货路径。以下入口均支持：

```bash
demo_data/import.sh battery_factory scenario5
demo_data/import.sh demo_data/battery_factory/data.json scenario5
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py import_standard_dataset demo_data/battery_factory/data.json --database scenario5
```

导入器同时兼容原有 `parameters`＋`data` 格式。原始接口快照 `battary_factory_standard_fixed.json` 保持不变；它与当前场景5并非同一版电池案例，应使用上述 demo_data 文件复现场景5。

库存计划按日展示，参数 `inventoryplanning.plan_horizon_days`（库存计划展望天数）默认30，支持1～365的整数，如7、15、30、60、90。曲线、日余额表和计划事务使用同一显示范围；库存状态仍按补货保护期判断。
