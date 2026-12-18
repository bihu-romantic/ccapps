# -*- coding: utf-8 -*-
"""车间排产系统（fc_aps）主程序

完整流程：
  1. 加载基础数据（14 个 Excel：需求/库存/BOM/工时/机台/模具/人数/对照表…）
  2. 净需求计算（报警表+备库需求 − 库存 − 在产）+ BOM 多层展开
     （自制子件生成排产任务、外购子件做齐套校验、大任务拆分）
  3. 约束排产解码（机台串行/模具份数/换模/班次日历/人员硬约束/前置关系）
  4. 禁忌搜索优化任务顺序（最小化 延期+完工时间+换模+负载方差）
  5. 执行仿真（机台故障/急单插入/模具损坏 × 右移重排/全量重排 策略对比）
  6. 输出：排产结果.xlsx（9 个页签）+ 排产甘特图.html（可交互）

用法：
  python main.py                # 全流程
  python main.py --no-opt       # 跳过优化
  python main.py --no-sim       # 跳过仿真
  python main.py --evals 50     # 限制优化评估次数
"""
import argparse
import os
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

import config
import data_loader
import demand
import gantt
import optimizer
import report
import simulator
from scheduler import ScheduleEngine


def main():
    t_all = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-opt", action="store_true", help="跳过禁忌搜索优化")
    ap.add_argument("--no-sim", action="store_true", help="跳过执行仿真")
    ap.add_argument("--evals", type=int, default=None, help="优化评估次数上限")
    args = ap.parse_args()
    if args.evals:
        config.MAX_EVALS = args.evals

    # ---------------- 1. 数据 ----------------
    print("[1/6] 加载基础数据 ...")
    data = data_loader.load_all()
    print(f"  需求行: {len(data['demand'])}  机台: {len(data['machine_section'])}  "
          f"工段: {len(data['calendar'])}  BOM父项: {len(data['bom'])}")

    # ---------------- 2. 净需求 + BOM 展开 ----------------
    print("[2/6] 净需求计算 + BOM 多层展开 + 任务拆分 ...")
    jobs, assembly_tasks, shortage_rows, unissued_risk, jobs_stats = demand.build_jobs(data)
    for k, v in jobs_stats.items():
        print(f"  {k}: {v}")

    # ---------------- 3. 基线排产 ----------------
    print("[3/6] 约束排产（换模/模具/日历/人员/前置）...")
    t0 = time.time()
    engine = ScheduleEngine(data)
    baseline = engine.decode(jobs)
    m = baseline.metrics
    print(f"  排产 {len(baseline.records)} 个任务（{time.time()-t0:.1f}s）  "
          f"延期 {m['延期任务']} 个 / 共 {m['总延期天数']} 天  换模 {m['换模次数']} 次  "
          f"完工 {baseline.makespan_end:%m-%d %H:%M}" if baseline.makespan_end
          else f"  排产 {len(baseline.records)} 个任务")

    # ---------------- 4. 优化 ----------------
    opt_report, opt_result, best_order = None, None, None
    if not args.no_opt and config.OPTIMIZE:
        print("[4/6] 多起点启发式 + 禁忌搜索优化 ...")
        t0 = time.time()
        opt = optimizer.TabuOptimizer(engine, jobs)
        best_order, opt_result, opt_report = opt.optimize()
        om = opt_result.metrics
        print(f"  用时 {time.time()-t0:.1f}s  延期 {om['延期任务']} 个 / "
              f"{om['总延期天数']} 天  换模 {om['换模次数']} 次  负载方差 {om['负载方差']}")
        if opt_result.objective() >= baseline.objective():
            print("  （优化未优于基线，最终采用基线方案）")
            opt_result, best_order = None, None
    else:
        print("[4/6] 优化已跳过")
    final_result = opt_result or baseline

    # ---------------- 5. 仿真 ----------------
    sim_scenarios = []
    if not args.no_sim and config.SIMULATE:
        print("[5/6] 执行仿真（故障/急单/模具损坏 × 右移/全量重排）...")
        sim = simulator.Simulator(data, engine, jobs, final_result)
        sim_scenarios = sim.run(order=best_order)
        for sc in sim_scenarios:
            print(f"  「{sc['name']}」最优策略: {sc['best']}（见 Excel 仿真对比页签）")
    else:
        print("[5/6] 仿真已跳过")

    # ---------------- 6. 输出 ----------------
    print("[6/6] 生成输出文件 ...")
    excel_path = os.path.join(config.OUTPUT_DIR, config.EXCEL_NAME)
    report.write_excel(
        excel_path, result=final_result, engine=engine, jobs_stats=jobs_stats,
        shortage_rows=shortage_rows, unissued_risk=unissued_risk,
        opt_report=opt_report, opt_result=opt_result,
        sim_scenarios=sim_scenarios)

    datasets = {"基线方案": {"result": final_result, "engine": engine,
                           "label": "基线方案" + ("（优化后）" if opt_result else "")}}
    for i, sc in enumerate(sim_scenarios):
        datasets[f"场景{i+1} {sc['name']}"] = {
            "result": sc["best_result"], "engine": engine,
            "label": f"场景{i+1} {sc['name']}（{sc['best']}）"}
    gantt_path = gantt.build_gantt_html(
        datasets, os.path.join(config.OUTPUT_DIR, config.GANTT_NAME))

    print(f"\n完成，总用时 {time.time()-t_all:.1f}s")
    print(f"  Excel: {excel_path}")
    print(f"  甘特图: {gantt_path}")


if __name__ == "__main__":
    main()
