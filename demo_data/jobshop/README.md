# 华辰精密机械零部件厂

华辰是一家虚构的按单生产车间。工业客户通过框架合同分批叫料，自动化客户按项目节点验收，液压客户做滚动补货，维保客户按维修需求少量订购。销售单保留独立交付行，子分类里的 `HJ-客户-物料` 是框架或项目参考号，可按它找回同一客户和产品的全部交付批次。

| 现场环节 | 看什么 |
|---|---|
| 销售交付 | 传动轴、齿轮毛坯、安装支架、轴承座、法兰盘、精密轴套、定位销和液压阀块 8 类成品，6 家模拟客户 |
| 原料采购 | 8 种采购原料。钢材有主供和应急备供，阀块封堵件按整包采购 |
| 工序流转 | 32 道工序和 24 种工序中间件。车削、铣削、钻攻、磨削、热处理、清洗和终检共用车间设备 |
| 设备与班次 | 19 条设备和设备组记录。数控车床02、加工中心03有独立检修日历 |
| 计划起点 | 2026-11-30。1,441 条待交明细和 4,194 条已完成历史明细。起点前未交订单作为积压保留 |

可以沿着同一张订单查看报价、采购、生产和交付：

- **传动轴分批订单**。在销售订单中查找 `SO-JG-L-201-20261231`，从产品路径看钢棒、车削、键槽铣削、磨削和终检，再核对已下达的轴车削工单 `MO-JG-ZZ-001`。在临时场景中可用该订单验证增量、减量和改交期。
- **液压阀块的采购风险**。每件阀块的封堵工序需要 4 个螺纹堵头。采购单 `PO-JG-ZT-003` 已确认在途，可在临时场景延后到货并对比生产计划。
- **设备停机和计划保护**。可在临时场景测试加工中心01停机。当前 FAS 候选方案仍可能因物料校验被拒绝，这是已知回归用例。已确认的生产单需核对锁定保护。

当前案例业务字段由 `scripts/refine_jobshop_case.py` 组织。脚本默认预览，使用 `--apply` 同步场景3与案例源文件。它调整业务分类、描述、负责人和单据备注。订单编号、数量、交期、历史销量和工艺用量沿用原数据。

主数据、工艺和订单使用本目录的 `input.json`（**中文名 + 日粒度需求**）；`forecast.json` 为日度预测模型；报价示例见 `quote_*.json`。设备费率与辅料费仅为演示值。

## 种子约定（防止下次丢中文 / 变回月粒度）

| 文件 | 内容 |
|---|---|
| `input.json` | 中文主数据；`forecast.calendar=day`；需求已按工作日拆分 |
| `forecast.json` | 预测模型名形如 `传动轴 @ 工厂 @ 客户-A` |
| `quote_examples.json` / `quote_history_examples.json` | 中文物料与客户 |

从场景3库**回写种子**（只读库，不改库）：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/sync_demo_inputs_from_scenarios.py \
  --apply --scenario scenario3 --report /tmp/sync_jobshop.json
```

若库里仍是英文名或月订单，先改库再同步：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/localize_jobshop_zh.py --database scenario3
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/jobshop_forecast_to_daily.py --database scenario3
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/sync_demo_inputs_from_scenarios.py \
  --apply --scenario scenario3 --report /tmp/sync_jobshop.json
```

报价示例输入位于 quote_examples.json，包含传动轴、齿轮、安装支架和轴承座共8条询价，不同数量及交期可用于单条报价、联合询期和汇总报价。

导入主案例后，可补充报价示例：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/seed_jobshop_quotes.py --database scenario3
```

脚本仅补充缺失费率，保留已经编辑的同名示例；调用现有 C++ 流程生成金额和联合询期结果，不创建正式销售订单或保存试算供应计划。报价结果按运行时数据计算，不作为固定结果导入。

场景3查看入口：

http://127.0.0.1:8011/scenario3/assistant/workspace/?workspace=quote&page=quotation

## 扩充案例（已应用到 scenario3）

目标规模：`8` 成品、`8` 采购原料、`32` 工序、`19` 设备／设备组，并新增约 `1,400` 条历史与未来订单。

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/expand_jobshop_case.py --apply --quotes
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/prepare_jobshop_agents.py
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py runplan --database=scenario3 --env=fcst --plantype=1 --constraint=capa,mfg_lt,po_lt,fence
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py runplan --database=scenario3 --env=inventorypolicy --plantype=1 --constraint=capa,mfg_lt,po_lt,fence
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py runplan --database=scenario3 --env=supply --plantype=1 --constraint=capa,mfg_lt,po_lt,fence
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py runplan --database=scenario3 --env=supply --solver=ga --schedule-only
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/sync_demo_inputs_from_scenarios.py --apply --scenario scenario3 --report /tmp/sync_jobshop.json
```

配置见 `business_case.json`。半成品起点库存需足够，否则 GA `schedule-only` 的 precheck 可能因工序流水报缺料。

## 五个智能体的衔接

- 需求预测：历史销量按工作日拆成日订单，`forecast.calendar=day`，对物料/地点/客户组合做日度预测。预测模型保留参与计划资格，由库存管理中的订单覆盖策略决定每次执行是否使用净预测。若库中仍是月订单，执行 `scripts/jobshop_forecast_to_daily.py`。
- 库存管理：为场景中的 8 种采购原料生成库存目标，工序中间件按工艺流转管理。
- 生产计划：实际待交订单始终保留。订单充足的物料仅由实际订单驱动，订单不足的物料追加冲抵后净预测；结合库存边界、现有库存、供货路径和物料清单生成采购与制造任务。
- 排产调度：使用原生遗传算法调整已有制造任务的时间和资源，保留供应数量和状态，并检查真实到货日期、资源容量及中间件库存。
- 智能报价：使用8条演示询价单，支持单条报价、联合询期及汇总报价。

补齐空场景中的模块表和输入配置：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python ccAPPSctl.py migrate --database=scenario3 --noinput
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/prepare_jobshop_agents.py
```

按“生成预测 → 生成目标库存 → 生成供应计划 → 生成排产调度”执行。报价从订单报价页面操作。

## 订单与预测选择

在库存管理参数的“订单与预测选择”分类配置：

| 参数 | 场景3默认值 | 含义 |
|---|---|---|
| `inventoryplanning.demand_mode` | 1 | 0沿用原计划口径；1自动判断；2仅实际订单；3实际订单加净预测 |
| `inventoryplanning.order_coverage_days` | 90 | 订单需要连续达标的未来天数 |
| `inventoryplanning.order_check_days` | 30 | 每个订单检查区间的天数 |
| `inventoryplanning.order_volume_ratio` | 80 | 每个区间的订单量至少达到历史日均需求折算量的百分之八十 |

历史基准取 `inventoryplanning.history_days` 内已完成的订单量除以该窗口天数，无需求日计零。按物料和地点分别判断，所有区间均达标才仅用订单；单张远期大单不能掩盖中间断档，无历史基准时采用订单加净预测。实际订单从不被预测替换，预测必须冲抵后使用。

判断和物料清单展开均由原生引擎执行。显式需求模式重新估算原料日需求，不复用旧的建议制造单，避免修改参数后仍沿用旧需求来源；已批准或确认的制造供应仍按现有规则计入。估算不代替有限产能排程，准确领料日期以生产计划为准。原料需求页可展开查看每个成品的选择依据。

修改订单或策略后，先生成预测以更新冲抵结果，再生成目标库存和供应计划。模式不会永久取消预测记录的参与计划资格，因此订单减少时下一次运行可以自动恢复使用净预测。其他场景默认模式为0，保留原有行为。

原生判断边界回归（临时数据库执行后自动清理）：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/test_inventory_demand_selection.py
```

在临时数据库副本中验证完整流程、报价确认转单及库存与资源约束：

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/validate_jobshop_agents.py
```

验证结束自动移除副本，不修改正式场景。预测数值、建议供应计划和排程结果不写入案例源文件，导入后重新执行生成。

## 已确认报价与历史修正

quote_history_examples.json 提供四类产品各3条、共12条独立报价输入。每条通过原生报价引擎计算并确认金额，操作人为 admin。样本报价使用不同商业加成；生成过程中临时读取对应加成，结束后恢复场景原有参数。

```bash
POSTGRES_HOST=127.0.0.1 venv/bin/python scripts/seed_jobshop_quote_history.py
```

增加 `--apply-example` 会把相似订单修正应用到“机加工询价-001-传动轴小批”。修正结果保留未确认状态，可在报价明细中查看金额变化、样本和权重，再决定是否确认。其他询价可点击“历史修正”预览。

脚本验证未确认样本被排除、重复应用不会叠加金额，并核对正式订单和供应计划保持原样。报价与修正结果在执行时生成，不作为固定金额导入。
