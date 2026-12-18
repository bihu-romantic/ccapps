# ccbot 统一镜像：ccAPPS 应用 + WorkBuddy MCP 运行环境
#
# 构建（在仓库根目录执行）：
#   docker build -f deploy/ccbot-stack/Dockerfile -t ccapps-ccbot:latest .
#
# 基础镜像 BASE_IMAGE 为已有的 ccAPPS 运行镜像（含预编译引擎，无法在本仓从零构建）。

ARG BASE_IMAGE=ccapps-aidt:app
FROM ${BASE_IMAGE}

ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

# MCP 使用独立虚拟环境 /opt/mcp-venv，与 Django 依赖互不影响。
# 版本由 constraints.txt 固定，与线上已验证的 MCP 版本一致。
COPY deploy/workbuddy/requirements.txt deploy/workbuddy/constraints.txt /tmp/mcp-build/
RUN python -m venv /opt/mcp-venv \
 && /opt/mcp-venv/bin/pip install --no-cache-dir \
      -i "${PIP_INDEX_URL}" \
      -c /tmp/mcp-build/constraints.txt \
      -r /tmp/mcp-build/requirements.txt \
 && /opt/mcp-venv/bin/python -c "import fastmcp, httpx, uvicorn; print('mcp deps ok')" \
 && rm -rf /tmp/mcp-build
