# ccbot 部署

ccbot 是独立的一套 ccAPPS：数据库、网页（8013，智能体工作台和原生后台是同一个服务）、场景 2～5 的计算 worker，以及 9011～9018 共 8 个 WorkBuddy MCP。

目录：`deploy/ccbot-stack/`；分支：`release`。

## 一、准备

1. 机器上安装 Docker 和 `docker-compose`。
2. 拉取代码并切到 release 分支：
   ```bash
   git clone git@github.com:bihu-romantic/ccapps.git
   cd ccapps && git checkout release
   ```
3. 准备统一镜像 `ccapps-ccbot:latest`（任选一种方式，数据库镜像 `postgis` 会自动拉取）：
   - **方式 A：直接从代码仓库构建**（在仓库根目录执行，不依赖其他服务器）
     ```bash
     docker build -f deploy/docker/Dockerfile.slim -t ccapps-base:latest .
     docker build -f deploy/ccbot-stack/Dockerfile --build-arg BASE_IMAGE=ccapps-base:latest -t ccapps-ccbot:latest .
     ```
   - **方式 B：从已有服务器导入**
     ```bash
     # 已有机器上导出
     docker save ccapps-ccbot:latest | gzip > ccapps-ccbot.tar.gz
     # 新机器上导入
     gunzip -c ccapps-ccbot.tar.gz | docker load
     ```

## 二、配置（只需两个文件）

```bash
cd deploy/ccbot-stack
cp .env.example .env              # 改：数据库密码、DJANGO_SECRET_KEY、访问地址、CCBOT_PGDATA
cp mcp.env.example mcp.env        # 改：MCP_TOKEN、CCAPPS_API_TOKEN、CCAPPS_PUBLIC_URL
chmod 600 mcp.env
```

`.env` 和 `mcp.env` 含密钥，已加入 `.gitignore`，不要提交。

## 三、启动

```bash
cd compose
docker-compose --env-file ../.env up -d          # 第一步：数据库、网页、场景 2～5 worker
docker-compose -f docker-compose.mcp.yml up -d   # 第二步：9011～9018 MCP（必须在第一步之后）
```

所有容器都设置了 `restart: unless-stopped`，机器重启后会自动拉起。

## 四、数据

- **方式 A：全新初始化（不迁移旧库）**
  - `.env` 保持 `CCAPPS_BOOTSTRAP=true`，首次启动自动建库（`ccapps0`～`ccapps10`）和迁移。
  - `demo_data/` 随仓库挂进容器，按需给场景导入案例数据（统一用 `import.sh`，机加工 `jobshop` 会自动补充报价样例）：
    ```bash
    docker exec -e CCAPPS_PYTHON=python ccbot_ccapps_app bash /app/demo_data/import.sh distribution_demo scenario2
    docker exec -e CCAPPS_PYTHON=python ccbot_ccapps_app bash /app/demo_data/import.sh jobshop scenario3
    ```
    （可用数据集：`demo`、`manufacturing_demo`、`distribution_demo`、`jobshop`、`job_schedule`、`flow_line`、`fc_factory`、`battery_factory`；也可留空由业务人员直接录入。）
- **方式 B：从已有服务器迁移数据**
  - 在源服务器导出 `ccapps0`、`ccapps2`～`ccapps5`：
    ```bash
    mkdir -p /tmp/ccbot-data
    for db in ccapps0 ccapps2 ccapps3 ccapps4 ccapps5; do
      docker exec ccbot_ccapps_db pg_dump -U ccapps -Fc --no-owner --no-privileges -d $db > /tmp/ccbot-data/$db.dump
    done
    ```
  - 在新服务器先只启 `db`，逐库 `pg_restore` 后，把 `CCAPPS_BOOTSTRAP` 改为 `false` 再拉起全部服务（`ccapps0` 里的账号和 API 密钥会一并迁过去）。
- **启用场景**：在默认库 `ccapps0` 的 `common_scenario` 表把需要使用的场景设为 `In use`（或在网页 `8013` 的场景管理里启用）。

## 五、首次启动后必须做的一步

`/app/config` 是 Docker 卷，首次启动时从镜像复制一份，可能和仓库不一致。请用仓库里的配置覆盖并重启：

```bash
cd deploy/ccbot-stack
docker cp ../../config/djangosettings.py ccbot_ccapps_app:/app/config/djangosettings.py
docker restart ccbot_ccapps_app ccbot_ccapps_worker_scenario2 ccbot_ccapps_worker_scenario3 ccbot_ccapps_worker_scenario4 ccbot_ccapps_worker_scenario5
```

## 六、检查是否正常

```bash
docker ps --filter name=ccbot_                       # 全部为 Up
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8013/   # 302 = 正常（跳转登录）
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:9011/mcp   # 401 = 正常（鉴权生效）
```

## 七、公网访问

- 网页：通过网关反向代理访问 `https://<域名>/ccbot/`（智能体工作台：`/ccbot/<场景>/assistant/workspace/`）；或直接用 `http://IP:8013`，需要在云安全组放行该端口。175 上的写法见网关配置 `subconf/manual.conf` 中的 `/ccbot/` 路由（旧的 `/ccbot-admin/` 会跳转到 `/ccbot/`）。
- MCP：通过网关反向代理访问 `https://<域名>/ccbot-mcp/<智能体>/mcp`，例如 `overview`、`quote`、`forecast`、`inventory`、`supply`、`schedule`、`full`、`distribution`。175 上的写法见网关配置 `subconf/manual.conf` 中的 `/ccbot-mcp/` 路由。

## 八、常用操作

- 更新代码：`git pull`，然后重新执行第三步的两条命令。
- 查看日志：`docker logs -f ccbot_ccapps_app`
- 停止：`cd compose && docker-compose --env-file ../.env down`（数据卷保留）
