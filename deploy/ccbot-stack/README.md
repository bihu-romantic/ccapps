# ccbot 部署

ccbot 是独立的一套 ccAPPS：数据库、网页工作台（8013）、后台（8014）、场景 2～5 的计算 worker，以及 9011～9018 共 8 个 WorkBuddy MCP。

目录：`deploy/ccbot-stack/`；分支：`release`。

## 一、准备

1. 机器上安装 Docker 和 `docker-compose`。
2. 拉取代码并切到 release 分支：
   ```bash
   git clone git@github.com:bihu-romantic/ccapps.git
   cd ccapps && git checkout release
   ```
3. 准备两个镜像：`ccapps-aidt:app`（ccAPPS 应用）和 `ccapps-mcp:latest`（MCP）。
   - 已有的机器上导出：`docker save ccapps-aidt:app ccapps-mcp:latest | gzip > ccbot-images.tar.gz`
   - 新机器上导入：`gunzip -c ccbot-images.tar.gz | docker load`
   - 数据库镜像 `postgis` 会自动从 Docker Hub 拉取。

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
docker-compose --env-file ../.env up -d          # 第一步：数据库、网页、后台、场景 2～5 worker
docker-compose -f docker-compose.mcp.yml up -d   # 第二步：9011～9018 MCP（必须在第一步之后）
```

所有容器都设置了 `restart: unless-stopped`，机器重启后会自动拉起。

## 四、数据

- **全新空库**：`.env` 里 `CCAPPS_BOOTSTRAP=true`，首次启动自动建库和迁移。
- **已有数据**：把 dump 恢复到对应的库（场景 N 对应库 `ccapps<N>`，例如场景 2 → `ccapps2`），然后把 `CCAPPS_BOOTSTRAP` 改为 `false`，再执行一次 `docker-compose --env-file ../.env up -d`。
- 在默认库 `ccapps0` 的 `common_scenario` 表里，把需要使用的场景设为 `In use`。
- `demo_data/` 随代码一起在仓库里，容器通过挂载读取，不需要单独拷贝。

## 五、首次启动后必须做的一步

`/app/config` 是 Docker 卷，首次启动时从镜像复制一份，可能和仓库不一致。请用仓库里的配置覆盖并重启：

```bash
cd deploy/ccbot-stack
docker cp ../../config/djangosettings.py ccbot_ccapps_app:/app/config/djangosettings.py
docker restart ccbot_ccapps_app ccbot_ccapps_admin ccbot_ccapps_worker_scenario2 ccbot_ccapps_worker_scenario3 ccbot_ccapps_worker_scenario4 ccbot_ccapps_worker_scenario5
```

## 六、检查是否正常

```bash
docker ps --filter name=ccbot_                       # 全部为 Up
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8013/   # 302 = 正常（跳转登录）
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:9011/mcp   # 401 = 正常（鉴权生效）
```

## 七、公网访问

- 网页：直接用 `http://IP:8013`、`http://IP:8014`，需要在云安全组放行这两个端口。
- MCP：通过网关反向代理访问 `https://<域名>/ccbot-mcp/<智能体>/mcp`，例如 `overview`、`quote`、`forecast`、`inventory`、`supply`、`schedule`、`full`、`distribution`。175 上的写法见网关配置 `subconf/manual.conf` 中的 `/ccbot-mcp/` 路由。

## 八、常用操作

- 更新代码：`git pull`，然后重新执行第三步的两条命令。
- 查看日志：`docker logs -f ccbot_ccapps_app`
- 停止：`cd compose && docker-compose --env-file ../.env down`（数据卷保留）
