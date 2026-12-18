# 智能体 × MCP 工具拆分

每个 WorkBuddy 智能体只绑定**一个**业务 MCP 实例（通过 `MCP_AGENT_PROFILE` 过滤工具），生产计划/排产如需引擎级工具再另绑 `mrp_ccapps`。

## 1. 汇总

| 智能体 | `MCP_AGENT_PROFILE` | 允许的主要工具范围 | 提交？ |
|---|---|---|---|
| 总览 | `overview` | 跨业务查询、进度和导航 | 否 |
| 综合业务 | `full` | 五类业务全部工具及跨业务查询、导航 | 是（需确认） |
| 智能报价 | `quote` | 见 §2.1 | 是（batch/confirm） |
| 需求预测 | `forecast` | 见 §2.2 | 是（`submit_forecast`） |
| 库存管理 | `inventory` | 见 §2.3 | 是（`submit_inventory`） |
| 生产计划 | `supply` | 见 §2.3 | 是（`submit_supply`） |
| 排产调度 | `schedule` | 见 §2.3 | 是（`submit_schedule`） |

稳定业务 MCP：WorkBuddy `ccapps`（本目录 `server.py`）。  
引擎级 MCP（可选）：`mrp_ccapps` → 生产计划 / 排产。

看板地址统一为（聚焦入口，工具栏只保留该智能体及其页面）：

`http://127.0.0.1:8011/scenario2/assistant/workspace/?workspace=overview`

| 智能体 | `workspace` / 默认 `page` |
|---|---|
| 需求预测 | `forecast` / `forecast` |
| 库存管理 | `inventory` / `inventory` |
| 生产计划 | `supply` / `supply` |
| 排产调度 | `schedule` / `schedule` |
| 智能报价 | `quote` / `quotation` |
| 总览 | `overview` / `home` |

总览（`overview`）只返回和打开业务总览：`list_business_operations`、`get_operation_*` 不含各业务看板地址，`open_business_dashboard` 只接受 `operation="overview"`；各业务工作区由对应智能体的 `open_*_workspace` 打开。综合业务（`full`）的 `open_business_dashboard` 仍可按 operation 打开相应工作区。六个导航工具默认使用 `MCP_DASHBOARD_SCENARIO`（缺省为 `scenario2`），可传 scenario 覆盖。只有非默认子页面才附加 page 参数。查询和执行使用 `DEFAULT_SCENARIO`，需要与看板一致时请显式传入同一场景。

---

## 2. 业务 MCP 工具清单（按智能体）

9017 包含下表全部工具。9011 只提供总览列的五个通用工具。

业务智能体同构命名：`open_{op}_workspace` / `{op}_agent` / `get_{op}_inputs` / `get_{op}` / `submit_{op}` / `get_{op}_task`（报价因领域差异单独命名）。

| 工具 | 总览 | 报价 | 预测 | 库存 | 生产计划 | 排产 |
|---|---|---|---|---|---|---|
| `list_business_operations` | ✓ | | | | | |
| `open_business_dashboard` | ✓ | | | | | |
| `get_operation_inputs` / `get_operation_results` / `get_business_task` | ✓ | | | | | |
| `forecast_agent` | | | ✓ | | | |
| `inventory_agent` | | | | ✓ | | |
| `supply_agent` | | | | | ✓ | |
| `schedule_agent` | | | | | | ✓ |
| `quotation_agent` | | ✓ | | | | |
| `open_forecast_workspace` / `get_forecast_inputs` / `get_forecast` / `submit_forecast` / `get_forecast_task` | | | ✓ | | | |
| `open_inventory_workspace` / `get_inventory_inputs` / `get_inventory` / `submit_inventory` / `get_inventory_task` | | | | ✓ | | |
| `open_supply_workspace` / `get_supply_inputs` / `get_supply` / `submit_supply` / `get_supply_task` | | | | | ✓ | |
| `open_schedule_workspace` / `get_schedule_inputs` / `get_schedule` / `submit_schedule` / `get_schedule_task` | | | | | | ✓ |
| `open_quote_workspace` / `list_quote_orders` / `get_quote` / `batch_quote` / `confirm_quote` / `get_quote_task` | | ✓ | | | | |

业务智能体**不再**暴露 `open_business_dashboard` / `get_operation_*` / `submit_business_operation`；跨业务地址与通用查询由总览和综合业务提供。

### 2.1 智能报价工具流

| 层 | 工具 | 作用 |
|---|---|---|
| 导航 | `open_quote_workspace` | 打开报价工作区 |
| 概览 | `quotation_agent` | 职责说明 + 推荐下一步 |
| 查询 | `list_quote_orders` / `get_quote` | 询价列表 / 单笔成本明细 |
| 执行 | `batch_quote` / `confirm_quote` | 批量计价 / 确认报价（需 `confirmed=true`） |
| 进度 | `get_quote_task` | 查询相关后台任务 |

### 2.2 需求预测工具流

| 层 | 工具 | 作用 |
|---|---|---|
| 导航 | `open_forecast_workspace` | 打开预测工作区 |
| 概览 | `forecast_agent` | 职责说明 + 推荐下一步 |
| 查询 | `get_forecast_inputs` / `get_forecast` | 输入 / 当前结果 |
| 执行 | `submit_forecast` | 提交预测（需 `confirmed=true`） |
| 进度 | `get_forecast_task` | 查询相关后台任务 |

### 2.3 库存 / 生产计划 / 排产工具流

与预测同构（`op` = `inventory` / `supply` / `schedule`）：

| 层 | 工具 | 作用 |
|---|---|---|
| 导航 | `open_{op}_workspace` | 打开本业务工作区 |
| 概览 | `{op}_agent`（排产为 `schedule_agent`） | 职责说明 + 推荐下一步 |
| 查询 | `get_{op}_inputs` / `get_{op}` | 输入 / 当前结果 |
| 执行 | `submit_{op}` | 提交计算（需 `confirmed=true`） |
| 进度 | `get_{op}_task` | 查询任务状态 |

推荐顺序：打开工作区 → 读输入/结果 →（用户同意）提交 → 查进度。

---

## 3. 可选：引擎 MCP（`mrp_ccapps`）

仅给**生产计划**、**排产调度**按需加绑（与业务 MCP 分开）：

| 工具 | 生产计划 | 排产调度 |
|---|---|---|
| `list_scenarios` | ✓ | ✓ |
| `run_mrp` | ✓ | |
| `run_fas` | | ✓ |
| `get_materials` / `get_operationplans` | ✓ | ✓ |
| `get_problems` / `get_constraints` / `get_delays` | ✓ | ✓ |
| `get_resources` | | ✓ |
| `task_status` / `get_task_log` | ✓ | ✓ |
| `cleanup_db_resources` | 运维时 | 运维时 |

---

## 4. 服务端如何拆开（推荐：一 profile 一进程）

同一套代码，用环境变量拆成 7 个 MCP 入口，例如端口 `9011–9017`：

```bash
MCP_AGENT_PROFILE=overview MCP_PORT=9011 MCP_TRANSPORT=http deploy/workbuddy/run.sh
MCP_AGENT_PROFILE=quote    MCP_PORT=9012 ...
MCP_AGENT_PROFILE=forecast MCP_PORT=9013 ...
MCP_AGENT_PROFILE=inventory MCP_PORT=9014 ...
MCP_AGENT_PROFILE=supply   MCP_PORT=9015 ...
MCP_AGENT_PROFILE=schedule MCP_PORT=9016 ...
MCP_AGENT_PROFILE=full MCP_PORT=9017 ...
```

WorkBuddy 里为每个智能体配置**不同的** `url`（对应端口）和同一 `Authorization` Bearer。

run.sh 在 HTTP 模式下固定 9011 为 overview，9017 为 full。管理员全局工具开关仍生效。

---

## 5. WorkBuddy 智能体提示词要点

共用规则：只分析/打开时不 `submit`；打开看板用返回链接；提交后只回报 `task_id`。

| 智能体 | 提示词锁定 |
|---|---|
| 总览 | 仅查询和导航，不能执行业务操作 |
| 综合业务 | 跨业务导航用 `open_business_dashboard`。执行前须明确同意，确认报价须客户确认后再传 `confirmed=true` |
| 智能报价 | 只用 §2.1；计价/确认前须用户明确同意 |
| 需求预测 | 只用 §2.2；提交前须用户明确同意 |
| 库存管理 | 只用 §2.3（`inventory`）；提交前须用户明确同意 |
| 生产计划 | 只用 §2.3（`supply`）；引擎重算用 `mrp_ccapps.run_mrp` |
| 排产调度 | 只用 §2.3（`schedule`）；有限产能用 `mrp_ccapps.run_fas` |
