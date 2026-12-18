#!/usr/bin/env python3
"""物料供应变动重调度试跑 (type=material, L1/L2/L3).

统一表达 (对照资源的 容量×时段):
  外购 buffer 常为 infinite → 先改 default + onhand=0 才进物料约束。
  引擎 load 不读 STCK 行（onhand 只会在 current 生成库存）；
  到货/数量用 confirmed PO 表达（会被 load）:
    - 到货 = enddate (及 startdate)
    - 数量 = quantity
  点名: cp.local_changed_materials=<物料名>
  重排: local_reschedule=1, type=material, skip_supply=1

场景:
  A delay_arrival — 到货推迟到窗内某日
  B cut_qty       — 供应数量下调
"""
from __future__ import annotations

import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/c/ccapps")
OUT = ROOT / "fc_data" / "20261016"
SCENARIO = "scenario9"
DB = "ccapps9"
DUMP = Path("/tmp/ccapps8_baseline.dump")
PG = {"host": "127.0.0.1", "user": "ccapps", "password": "ccapps"}

LEVELS = ("1", "2", "3")
# Tight cover: window use=20, STCK=20, first consume 10-16 08:00.
ITEM = "04.09.00289"
STCK_REF = "04.09.00289 @ FC_FACTORY"
PO_REF = "PO_TEST_04.09.00289"
ARRIVE_LATE = "2026-10-18 08:00:00+08"
CUT_QTY = 5
SUPPLY_QTY = 20
WIN_START = "2026-10-16 08:00:00+08"
WIN_END = "2026-10-19 08:00:00+08"


def env_pg() -> dict:
    return {**os.environ, "PGPASSWORD": PG["password"]}


def psql(sql: str, db: str = DB) -> str:
    r = subprocess.run(
        [
            "psql",
            "-h",
            PG["host"],
            "-U",
            PG["user"],
            "-d",
            db,
            "-v",
            "ON_ERROR_STOP=1",
            "-AtF",
            "|",
            "-c",
            sql,
        ],
        check=True,
        env=env_pg(),
        capture_output=True,
        text=True,
    )
    return r.stdout


def set_params(**kwargs) -> None:
    for name, value in kwargs.items():
        safe = str(value).replace("'", "''")
        psql(
            "INSERT INTO common_parameter (name, value, lastmodified) "
            f"VALUES ('{name}', '{safe}', now()) "
            f"ON CONFLICT (name) DO UPDATE SET value='{safe}', lastmodified=now();"
        )


def restore_baseline() -> None:
    subprocess.run(
        ["dropdb", "-h", PG["host"], "-U", PG["user"], "--if-exists", DB],
        check=True,
        env=env_pg(),
    )
    subprocess.run(
        ["createdb", "-h", PG["host"], "-U", PG["user"], "-O", "ccapps", DB],
        check=True,
        env=env_pg(),
    )
    subprocess.run(
        [
            "pg_restore",
            "-h",
            PG["host"],
            "-U",
            PG["user"],
            "-d",
            DB,
            "--no-owner",
            "--role=ccapps",
            str(DUMP),
        ],
        check=True,
        env=env_pg(),
    )
    psql(
        "UPDATE common_scenario SET status='In use', "
        "description='material supply-change local tests' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def limit_purchase_buffer(item: str, location: str = "FC_FACTORY") -> str:
    """外购 infinite → default + onhand=0，让供应受数量/到货约束."""
    before = psql(
        "SELECT type||'|onhand='||onhand FROM buffer "
        f"WHERE item_id='{item}' AND location_id='{location}';"
    ).strip()
    psql(
        "UPDATE buffer SET type='default', onhand=0, lastmodified=now() "
        f"WHERE item_id='{item}' AND location_id='{location}';"
    )
    # STCK mirrors onhand; keep DB consistent (engine does not load STCK rows).
    psql(
        "UPDATE operationplan SET quantity=0, lastmodified=now() "
        f"WHERE reference='{item} @ {location}' AND type='STCK';"
    )
    after = psql(
        "SELECT type||'|onhand='||onhand FROM buffer "
        f"WHERE item_id='{item}' AND location_id='{location}';"
    ).strip()
    return f"buffer {before} -> {after}"


def ensure_supplier(item: str, location: str = "FC_FACTORY") -> str:
    """PO load requires supplier (+ itemsupplier route)."""
    supplier = "TEST_SUPPLIER"
    psql(
        f"""
        INSERT INTO supplier (name, description, lastmodified)
        VALUES ('{supplier}', 'material supply test', now())
        ON CONFLICT (name) DO UPDATE SET lastmodified=now();
        """
    )
    exists = psql(
        "SELECT count(*)::text FROM itemsupplier "
        f"WHERE item_id='{item}' AND location_id='{location}' "
        f"AND supplier_id='{supplier}';"
    ).strip()
    if exists == "0":
        psql(
            f"""
            INSERT INTO itemsupplier (
              item_id, supplier_id, location_id, leadtime, priority, lastmodified
            ) VALUES (
              '{item}', '{supplier}', '{location}', interval '0', 1, now()
            );
            """
        )
    return supplier


def set_supply_po(
    item: str,
    *,
    arrival: str,
    quantity: float,
    po_ref: str = PO_REF,
    location: str = "FC_FACTORY",
) -> str:
    """统一表达: confirmed PO 到货(enddate) + 数量(quantity)."""
    supplier = ensure_supplier(item, location)
    psql(
        f"""
        INSERT INTO operationplan (
          reference, type, status, quantity, startdate, enddate,
          item_id, location_id, supplier_id, lastmodified
        ) VALUES (
          '{po_ref}', 'PO', 'confirmed', {quantity},
          '{arrival}', '{arrival}', '{item}', '{location}', '{supplier}', now()
        )
        ON CONFLICT (reference) DO UPDATE SET
          type='PO', status='confirmed', quantity={quantity},
          startdate='{arrival}', enddate='{arrival}',
          item_id='{item}', location_id='{location}',
          supplier_id='{supplier}', lastmodified=now();
        """
    )
    return psql(
        "SELECT reference||'|qty='||quantity||'|arr='||enddate||'|status='||status "
        f"FROM operationplan WHERE reference='{po_ref}';"
    ).strip()


def apply_delay_arrival() -> str:
    buf = limit_purchase_buffer(ITEM)
    po = set_supply_po(ITEM, arrival=ARRIVE_LATE, quantity=SUPPLY_QTY)
    return f"{buf}; {po}"


def apply_cut_qty() -> str:
    buf = limit_purchase_buffer(ITEM)
    # Early arrival but insufficient qty — shortage should force reschedule/drop.
    po = set_supply_po(
        ITEM, arrival=WIN_START, quantity=CUT_QTY
    )
    return f"{buf}; {po}"


def supply_metric() -> str:
    buf = psql(
        "SELECT 'buffer type='||type||' onhand='||onhand "
        f"FROM buffer WHERE item_id='{ITEM}' AND location_id='FC_FACTORY';"
    ).strip()
    stck = psql(
        "SELECT 'STCK qty='||coalesce(quantity::text,'-')||' arr='||"
        "coalesce(enddate::text,'-')||' status='||coalesce(status,'-') "
        f"FROM operationplan WHERE reference='{STCK_REF}';"
    ).strip() or "STCK missing"
    po = psql(
        "SELECT 'PO qty='||quantity||' arr='||enddate||' status='||status "
        f"FROM operationplan WHERE reference='{PO_REF}';"
    ).strip() or "PO missing"
    cons = psql(
        f"""
        SELECT count(*)::text||' consumers first='||
               coalesce(min(op.startdate)::text,'none')||
               ' last='||coalesce(max(op.enddate)::text,'none')||
               ' use='||coalesce(sum(-opm.quantity)::numeric(12,2)::text,'0')
        FROM operationplanmaterial opm
        JOIN operationplan op ON op.reference=opm.operationplan_id
        WHERE opm.item_id='{ITEM}' AND opm.quantity < 0
          AND op.status IN ('proposed','approved')
          AND op.startdate < '{WIN_END}' AND op.enddate > '{WIN_START}';
        """
    ).strip()
    early = psql(
        f"""
        SELECT count(*)::text
        FROM operationplanmaterial opm
        JOIN operationplan op ON op.reference=opm.operationplan_id
        WHERE opm.item_id='{ITEM}' AND opm.quantity < 0
          AND op.status IN ('proposed','approved')
          AND op.startdate < '{ARRIVE_LATE}';
        """
    ).strip()
    return f"{buf}\n{stck}\n{po}\n{cons}\nbefore_arrival_consumers={early}"


def run_plan(label: str, log_path: Path) -> int:
    env = {
        **os.environ,
        "POSTGRES_HOST": PG["host"],
        "POSTGRES_USER": PG["user"],
        "POSTGRES_PASSWORD": PG["password"],
        "CCAPPS_WEBSERVICE": "false",
        "supply_plan_end": "2026-10-30T00:00:00",
        "LD_LIBRARY_PATH": f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin:"
        + os.environ.get("LD_LIBRARY_PATH", ""),
    }
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"=== {label} {datetime.now():%F %T} ===\n")
        log.flush()
        proc = subprocess.run(
            [
                str(ROOT / "venv/bin/python"),
                str(ROOT / "ccAPPSctl.py"),
                "runplan",
                f"--database={SCENARIO}",
                "--constraint=capa,mfg_lt,po_lt",
                "--plantype=1",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        log.write(f"\nEXIT:{proc.returncode}\n")
    return proc.returncode


def extract(log_path: Path) -> list[str]:
    keys = (
        "CP soft preflight",
        "CP local",
        "CP result validation",
        "material-change",
        "EXIT:",
    )
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            out.append(line)
    return out


def extract_engine() -> list[str]:
    logs = sorted(
        (ROOT / "logs").glob("CCAPPS_scenario9-*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    keys = (
        "CP local material-change",
        "CP local reschedule (",
        "CP local outcome",
        "CP local selected level",
        "CP local level=",
        "shortages_left",
    )
    for path in logs[:8]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:12]
    return []


CASES = (
    {
        "id": "A_delay_arrival",
        "title": f"{ITEM} 到货推迟→{ARRIVE_LATE}",
        "apply": apply_delay_arrival,
        # After repair, no consumer should start before the new arrival.
        "ok": lambda: int(
            psql(
                f"""
                SELECT count(*)::text
                FROM operationplanmaterial opm
                JOIN operationplan op ON op.reference=opm.operationplan_id
                WHERE opm.item_id='{ITEM}' AND opm.quantity < 0
                  AND op.status IN ('proposed','approved')
                  AND op.startdate < '{ARRIVE_LATE}';
                """
            ).strip()
            or "0"
        )
        == 0,
    },
    {
        "id": "B_cut_qty",
        "title": f"{ITEM} 供应数量→{CUT_QTY}",
        "apply": apply_cut_qty,
        # lot_split=0: short supply must clear shortage (drop lot or shrink).
        # Remaining window consumption must not exceed PO qty.
        "ok": lambda: float(
            psql(
                f"""
                SELECT coalesce(sum(-opm.quantity),0)::text
                FROM operationplanmaterial opm
                JOIN operationplan op ON op.reference=opm.operationplan_id
                WHERE opm.item_id='{ITEM}' AND opm.quantity < 0
                  AND op.status IN ('proposed','approved')
                  AND op.startdate < '{WIN_END}' AND op.enddate > '{WIN_START}';
                """
            ).strip()
            or "0"
        )
        <= CUT_QTY + 1e-6,
    },
)


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_material_supply_{stamp}.md"
    blocks = [
        f"# scenario9 material supply-change @ {stamp}\n",
        "- 口径: 外购 infinite→default+onhand=0; confirmed **PO 到货/数量** "
        "+ 点名 `cp.local_changed_materials` + `type=material`\n",
    ]
    for case in CASES:
        for level in LEVELS:
            label = f"{case['id']}_L{level}"
            print(f"\n===== {label} =====", flush=True)
            restore_baseline()
            info = case["apply"]()
            before = supply_metric()
            print(f"  apply: {info}", flush=True)
            print(f"  before:\n{before}", flush=True)
            set_params(
                **{
                    "cp.baseline": "fas",
                    "cp.lot_split": "0",
                    "cp.planning_mode": "throughput",
                    "cp.window_select": "1",
                    "cp.horizon_days": "3",
                    "cp.objective_method": "lexicographic",
                    "cp.early_personnel_resource": "all",
                    "cp.local_reschedule": "1",
                    "cp.local_reschedule_type": "material",
                    "cp.local_reschedule_level": level,
                    "cp.local_skip_supply": "1",
                    "cp.local_changed_materials": ITEM,
                    "cp.local_changed_resources": "",
                    "cp.local_new_demands": "",
                    "cp.local_deleted_demands": "",
                    "cp.local_insert_candidates": "0",
                    "cp.local_pass_seed": "1",
                    "cp.local_free_delivery_material": "1",
                    "cp.local_skip_frozen_material": "1",
                    "cp.local_change_rate": "0",
                    "plan.lot_split": "0",
                }
            )
            log_path = OUT / f"local_mat_{case['id']}_L{level}_{stamp}.log"
            t0 = time.time()
            rc = run_plan(label, log_path)
            elapsed = time.time() - t0
            after = supply_metric()
            passed = case["ok"]()
            hits = extract(log_path)
            eng = extract_engine()
            print(f"exit={rc} {elapsed:.1f}s pass={passed}", flush=True)
            print(f"  after:\n{after}", flush=True)
            for h in eng[:8]:
                print(" ", h[:220], flush=True)
            blocks.append(
                f"\n## {case['title']} / L{level} "
                f"(exit={rc}, {elapsed:.1f}s, pass={passed})\n"
            )
            blocks.append(f"- log: `{log_path.name}`\n")
            blocks.append(f"- apply: `{info}`\n")
            blocks.append(f"- before:\n```\n{before}\n```\n")
            blocks.append(f"- after:\n```\n{after}\n```\n")
            blocks.append("```\n" + "\n".join(hits) + "\n```\n")
            if eng:
                blocks.append("engine:\n```\n" + "\n".join(eng) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
