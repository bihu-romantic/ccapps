# WorkBuddy 跨机器接入部署

## 目标架构

WorkBuddy（任意电脑）→ HTTPS MCP `/mcp` → ccAPPS HTTP 业务服务 → 后台任务队列 → C++ 引擎。

WorkBuddy 不需要项目代码、Python 或 WSL。ccAPPS 和 MCP 可在同一服务器，也可分别部署。
9011 是 MCP 内部端口；8011 是当前 ccAPPS 实验服务端口。正式环境应改为正式应用监听地址。
本目录只提供部署与适配，不复制预测、库存、MRP/FAS、分销、CP/GA 计算算法。

## 1. 服务器安装

在项目根目录执行：

```bash
venv/bin/python -m pip install -r deploy/workbuddy/requirements.txt
cp deploy/workbuddy/remote.env.example deploy/workbuddy/remote.env
chmod 600 deploy/workbuddy/remote.env
venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

最后一条命令生成 MCP 访问令牌，将其填写在 remote.env 的 MCP_TOKEN 中。
使用编辑器填写文件，不把真实凭据写入仓库或聊天记录。

|配置项|含义|
|---|---|
|CCAPPS_BASE_URL|MCP 服务访问 ccAPPS 的内部地址，例如 http://127.0.0.1:8011|
|CCAPPS_PUBLIC_URL|用户浏览器可访问的 ccAPPS 根地址，例如 https://aps.example.com|
|CCAPPS_API_TOKEN|从 ccAPPS 系统管理的 API 密钥页面为专用账号创建的密钥|
|MCP_TOKEN|WorkBuddy 访问 MCP 的独立随机令牌，至少32字符|
|MCP_HOST / MCP_PORT|默认127.0.0.1:9011，供本机代理访问|
|DEFAULT_SCENARIO|部署检查默认场景，建议 scenario2；工具调用可显式指定场景|
|MCP_PYTHON|可选，指定安装了 requirements.txt 的 Python 绝对路径|

两个令牌用途不同：MCP_TOKEN 放在 WorkBuddy 连接器；CCAPPS_API_TOKEN 只留服务器。
专用账号按场景赋予所需查询权限；执行计算另需生成计划权限，更新库存还需 buffer 编辑权限。
当前一个 MCP 服务使用一个后台身份；不同权限的团队应部署独立实例和账号，不冒充用户身份。

## 2. 启动及本机检查

```bash
deploy/workbuddy/run.sh
```

保持运行，另开终端执行：

```bash
deploy/workbuddy/run.sh check
```

检查会执行 HTTP 握手、工具列表和真实业务功能列表查询，不提交任何计算。
远程 `/health` 同样要求 Bearer 令牌，未经认证返回401。

## 3. 长期运行

编辑 ccapps-mcp.service 中的 User、WorkingDirectory、配置文件路径和 ExecStart，匹配实际安装路径。
示例路径是 /home/c/ccapps；复制前务必确认。

```bash
sudo cp deploy/workbuddy/ccapps-mcp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ccapps-mcp
sudo systemctl status ccapps-mcp
sudo journalctl -u ccapps-mcp -n 80 --no-pager
```

此步骤只安装 MCP。ccAPPS Web 服务和后台任务的原有部署需正常可用。
WSL 测试可使用前台启动；长期跨机器服务建议部署在持续在线的 Linux 服务器。

## 4. HTTPS 入口

为实际域名配置 DNS 和有效 TLS 证书。将 nginx.conf.example 中的 location 段放进现有 HTTPS server 块。
示例域名 aps.example.com 必须换成实际域名。代理保持 Authorization、MCP 会话头和流式响应，不缓存、不缓冲。
不要把浏览器登录重定向或额外 HTML 登录页加在 `/mcp` 前。

```bash
sudo nginx -t
sudo systemctl reload nginx
```

客户端访问443即可；内部9011端口不必直接暴露。HTTPS证书配置取决于现有域名和证书提供方式，不在示例中伪造。
如 MCP 在另一服务器，调整 proxy_pass；同时确保它能访问 CCAPPS_BASE_URL。

## 5. WorkBuddy 配置

选择“远程 MCP / Streamable HTTP”，导入 workbuddy.remote.json.example，替换 URL 和令牌：

```json
{
  "mcpServers": {
    "ccapps": {
      "url": "https://aps.example.com/mcp",
      "headers": {"Authorization": "Bearer 实际的MCP_TOKEN"}
    }
  }
}
```

不同客户端版本可能使用不同字段名；通过界面添加时填写远程 URL 与 Authorization 请求头即可。
不用 command、args、wsl.exe；也不要把 ccAPPS 看板 URL 填成 MCP URL。

如需从服务器验证公网入口，可在 remote.env 增加 `MCP_REMOTE_URL=https://实际域名/mcp`，再执行 `run.sh check`。

## 6. 五个专家的共用能力

|专家|operation|执行步骤|默认结果|
|---|---|---|---|
|需求预测|forecast|fcst|预测管理|
|库存管理|inventory|inventorypolicy|库存管理|
|生产计划|supply|supply，读取 plan.solver|生产/调拨建议|
|排产调度|schedule|schedule-only，读取 plan.scheduler|排产看板|
|智能报价|quote|quote|订单与报价|

共用 HTTP 服务位于 `ccAPPSdb/assistant/operations.py`，不依赖实验工作台开关。
场景前缀 `/<scenario>/assistant/operations/`，default 使用 `/assistant/operations/`：

- GET 根路径：功能、依赖与看板。
- GET `<operation>/inputs/`：当前输入和可访问的上游结果。
- POST `<operation>/submit/`：单独提交，返回202与 task_id。
- GET `tasks/<task_id>/`：状态、消息和执行参数。
- GET `<operation>/results/`：当前结果样本、全量条数、看板链接。

MCP提供同样的5类工具。专家先读输入，再分析；用户要求生成时才提交。
同一场景已有等待或运行任务时拒绝重复提交。提交后先返回任务ID，用户要求进度时再查询。
预测→库存→供应→排产→报价是数据依赖，不强制每次重跑上游；实际订单也可独立拉动供应计划。

## 7. 故障定位

|现象|优先核对|
|---|---|
|Connection closed|客户端是否选了远程HTTP，服务是否退出，systemd日志|
|401|MCP_TOKEN、Bearer空格、代理是否转发Authorization|
|握手成功但工具403|ccAPPS专用账号的场景与功能权限|
|工具返回登录页|后台API密钥无效/过期、CCAPPS_BASE_URL指向错误服务|
|404|/mcp代理路径、ccAPPS新业务接口是否部署并重启|
|一直等待|代理缓冲/超时、服务日志和数据库可用性|
|看板打开127.0.0.1|CCAPPS_PUBLIC_URL尚未填写为客户端可访问域名|
|计算拒绝提交|检查是否有等待或运行任务，或算法参数无效|

## 验证与边界

自动验收报告：artifacts/workbuddy_remote/report.json（运行验证后产生）。
HTTP MCP在独立临时端口验证握手、5个工具、真实场景查询、令牌拒绝与公网看板地址转换；未提交真实计算。
结果目前是当前有效业务表、最多30条样本，不是按任务归档的历史版本。
报价结果当前为订单入口，完整报价明细接口仍待扩展。真正公网域名、TLS和WorkBuddy客户端导入需在目标环境验收。
