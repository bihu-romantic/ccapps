#!/usr/bin/env bash
# 把 demo_data 里的一套样例导入指定场景。
# 用法：demo_data/import.sh <套件> <场景>
# 例：  demo_data/import.sh manufacturing_demo scenario10
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JSON_FILE=""
if [[ $# -eq 2 && -f "$1" && "$1" == *.json ]]; then
  JSON_FILE="$(realpath -- "$1")"
fi
cd "$ROOT"
export POSTGRES_HOST="${POSTGRES_HOST:-127.0.0.1}"
# 本机默认使用 venv；容器内设置 CCAPPS_PYTHON=python
PY="${CCAPPS_PYTHON:-./venv/bin/python}"

DATASETS=(demo manufacturing_demo distribution_demo jobshop flow_line job_schedule fc_factory battery_factory)

usage() {
  cat <<EOF
用法：demo_data/import.sh <套件> <场景>

可导入数据库的套件：
  demo                两个工厂的小例子
  manufacturing_demo  家具厂
  distribution_demo   网球用品分销
  jobshop             机加工车间
  flow_line           流水线
  job_schedule        柔性作业车间
  fc_factory          场景9富城工厂
  battery_factory     电池制造（标准JSON）

也可传入标准JSON文件：
  demo_data/import.sh demo_data/battery_factory/data.json scenario5

家具厂的三份 xml 在 demo_data/furniture/，不是数据库样例，不能用本脚本导入。

导入是追加。目标场景里已有同名主数据时会冲突。所有套件保留源文件日期，fc_factory 保持原始富城日期，同名参数和物料会被这套数据盖掉。

jobshop 套件会在导入后自动补充报价样例（scripts/seed_jobshop_quotes.py），无需单独执行。
EOF
}

if [[ $# -ne 2 ]]; then
  usage
  exit 1
fi

name="$1"
scenario="$2"

if [[ -n "$JSON_FILE" ]]; then
  exec "$PY" ccAPPSctl.py import_standard_dataset "$JSON_FILE" --database "$scenario"
fi

if [[ "$name" == "battery_factory" ]]; then
  exec "$PY" ccAPPSctl.py import_standard_dataset "$ROOT/demo_data/battery_factory/data.json" --database "$scenario"
fi

case "$name" in
  furniture|furniture/*)
    echo "furniture 是计划文件，不是可导入的数据库样例。" >&2
    echo "模型：demo_data/furniture/model.xml" >&2
    echo "排程结果：demo_data/furniture/plan_constrained.xml 、plan_unconstrained.xml" >&2
    exit 1
    ;;
esac

ok=0
for item in "${DATASETS[@]}"; do
  if [[ "$item" == "$name" ]]; then
    ok=1
  fi
done
if [[ "$ok" -ne 1 ]]; then
  echo "未知套件：$name" >&2
  usage >&2
  exit 1
fi

"$PY" ccAPPSctl.py loaddata "$name" --database "$scenario" --keep-dates --ignorenonexistent

# 机加工案例附带报价样例：补齐费率、生成询价单并调用现有 C++ 报价流程。
# 脚本可重复执行（按固定 ID 幂等生成），报价结果按运行时数据计算，不作为固定结果导入。
if [[ "$name" == "jobshop" ]]; then
  echo "导入报价样例（jobshop）..."
  "$PY" scripts/seed_jobshop_quotes.py --database "$scenario"
fi
