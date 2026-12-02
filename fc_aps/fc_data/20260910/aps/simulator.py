# -*- coding: utf-8 -*-
"""执行仿真与重排

场景（见 config）：
  S1 机台故障：负载最高的机台在开工后 6h 故障 8h；
  S2 急单插入：计划开工第 2 天插入一张高优急单；
  S3 模具损坏：使用最频繁的模具在开工后 4h 损坏 12h。

重排策略：
  A 右移重排 —— 尽量不动原计划：受影响机台上的任务按原顺序向后顺延
                （急单场景=原计划全冻结，急单见缝插针排最早空档）；
  B 全量重排 —— 故障时刻前已开工的任务冻结，其余任务连同停机约束
                重新解码（换模/模具/人员/前置约束全部重新满足）。

输出每个场景下两种策略的对比指标与最优方案（供甘特图展示）。
"""
from collections import defaultdict
from datetime import timedelta

import config


class Simulator:
    def __init__(self, data, engine, jobs, baseline, log=print):
        self.data = data
        self.engine = engine
        self.jobs = jobs
        self.jobs_by_id = {j["id"]: j for j in jobs}
        self.baseline = baseline
        self.log = log
        self.plan_start = engine.plan_start

    # ------------------------------------------------------------------
    def run(self, order=None):
        """运行全部场景，返回场景结果列表"""
        scenarios = []
        for build in (self._scenario_machine_fault,
                      self._scenario_rush_order,
                      self._scenario_mold_broken):
            sc = build(order)
            if sc:
                scenarios.append(sc)
        return scenarios

    # ------------------------------------------------------------------
    # 场景构造
    # ------------------------------------------------------------------
    def _busiest_machine(self):
        load = defaultdict(float)
        for r in self.baseline.records:
            load[r["机台"]] += r["加工时长(h)"]
        return max(load, key=load.get) if load else None

    def _busiest_mold(self):
        use = defaultdict(int)
        for r in self.baseline.records:
            if r.get("模具"):
                use[r["模具"]] += 1
        return max(use, key=use.get) if use else None

    def _scenario_machine_fault(self, order):
        m = self._busiest_machine()
        if not m:
            return None
        t1 = self.plan_start + timedelta(hours=config.SIM_FAULT_AFTER_H)
        t2 = t1 + timedelta(hours=config.SIM_FAULT_LAST_H)
        return self._make_scenario(
            name="机台故障", machine=m,
            desc=f"机台 {m}（负载最高）在 {t1:%m-%d %H:%M} 故障，"
                 f"停机 {config.SIM_FAULT_LAST_H} 小时",
            machine_downtime={m: [(t1, t2)]},
            rush=None, order=order)

    def _scenario_rush_order(self, order):
        """构造急单：挑交期最紧、需求量大的成品物料"""
        cand = sorted(self.baseline.records, key=lambda r: (r["交期"], -r["排产数量"]))
        mat = next((r["物料编码"] for r in cand if not r.get("任务类型") == "子件"), None)
        if mat is None:
            return None
        due = self.plan_start + timedelta(days=config.SIM_RUSH_DAY_OFFSET)
        rush = [{
            "id": "RUSH-1", "material": mat,
            "name": self.data["material_name"].get(mat, ""),
            "org": "QY", "due": due, "qty": 500.0, "level": 0,
            "parent_id": None, "source": "急单(仿真)", "is_component": False,
            "prereq_ids": [], "split_idx": 0, "split_total": 1,
        }]
        return self._make_scenario(
            name="急单插入", machine=None,
            desc=f"急单：{mat} 500 件，交期 {due:%m-%d}，优先级最高",
            machine_downtime={}, rush=rush, order=order)

    def _scenario_mold_broken(self, order):
        mold = self._busiest_mold()
        if not mold:
            return None
        t1 = self.plan_start + timedelta(hours=config.SIM_MOLD_AFTER_H)
        t2 = t1 + timedelta(hours=config.SIM_MOLD_BROKEN_H)
        return self._make_scenario(
            name="模具损坏", machine=None,
            desc=f"模具 {mold}（使用最多）在 {t1:%m-%d %H:%M} 损坏，"
                 f"{config.SIM_MOLD_BROKEN_H} 小时内不可用",
            machine_downtime={}, mold_downtime={mold: [(t1, t2)]},
            rush=None, order=order)

    # ------------------------------------------------------------------
    # 场景执行：两种重排策略 + 对比
    # ------------------------------------------------------------------
    def _make_scenario(self, name, machine, desc, machine_downtime=None,
                       mold_downtime=None, rush=None, order=None):
        self.log(f"  [仿真] 场景「{name}」：{desc}")
        strats = {}

        if rush is not None:
            # ---- A 右移/冻结策略：原计划全冻结，急单插最早空档 ----
            strats["A 冻结插单"] = self.engine.decode(
                [], frozen=self.baseline.records, extra_jobs=rush)
            strats["A 冻结插单"].records = (self.baseline.records
                                            + [r for r in strats["A 冻结插单"].records
                                               if str(r.get("任务id", "")).startswith("RUSH")])
            frozen_ids = set()
        else:
            # ---- A 右移重排：受影响机台任务顺延，其他任务不动 ----
            t_cut = (machine_downtime or {}).get(machine, [(None, None)])[0][0]
            if mold_downtime:
                # 模具损坏：受影响 = 使用该模具且在损坏窗之后的任务
                mold = list(mold_downtime.keys())[0]
                t_cut = list(mold_downtime.values())[0][0][0]
                affected = [r for r in self.baseline.records
                            if r.get("模具") == mold and r["计划结束"] > t_cut
                            and r["计划开始"] < list(mold_downtime.values())[0][0][1]]
                machine_scope = sorted({r["机台"] for r in affected})
            else:
                affected = [r for r in self.baseline.records
                            if r["机台"] == machine and r["计划结束"] > t_cut]
                machine_scope = [machine]
            res_a = self._right_shift(affected, machine_downtime or {},
                                      mold_downtime or {})
            strats["A 右移重排"] = res_a
            frozen_ids = {r["任务id"] for r in self.baseline.records
                          if r not in affected}

        # ---- B 全量重排：故障时刻前开工的冻结，其余重新解码 ----
        if rush is not None:
            t_cut = rush[0]["due"]
        else:
            windows = ([wins[0] for wins in (machine_downtime or {}).values()]
                       + [wins[0] for wins in (mold_downtime or {}).values()])
            t_cut = min([w[0] for w in windows] + [self.plan_start])
        frozen_recs = [r for r in self.baseline.records
                       if r["计划开始"] < t_cut and not str(r.get("任务id", "")).startswith("RUSH")]
        frozen_ids_b = {r["任务id"] for r in frozen_recs}
        remain_jobs = [j for j in self.jobs if j["id"] not in frozen_ids_b]
        res_b = self.engine.decode(
            remain_jobs, order=order, frozen=frozen_recs,
            machine_downtime=machine_downtime or {},
            mold_downtime=mold_downtime or {},
            extra_jobs=rush)
        strats["B 全量重排"] = res_b

        # ---- 对比表 ----
        rows = []
        for sname, res in strats.items():
            m = res.metrics
            rows.append({
                "场景": name, "策略": sname,
                "排产任务数": len(res.records),
                "延期任务数": m["延期任务"],
                "总延期天数": m["总延期天数"],
                "平均延期(天)": round(m["平均延期"], 1),
                "完工时间": res.makespan_end.strftime("%m-%d %H:%M") if res.makespan_end else "-",
                "换模次数": m["换模次数"],
                "目标值": round(res.objective(), 1),
            })
        base_m = self.baseline.metrics
        base_row = {
            "场景": name, "策略": "基线(无扰动)",
            "排产任务数": len(self.baseline.records),
            "延期任务数": base_m["延期任务"],
            "总延期天数": base_m["总延期天数"],
            "平均延期(天)": round(base_m["平均延期"], 1),
            "完工时间": (self.baseline.makespan_end.strftime("%m-%d %H:%M")
                       if self.baseline.makespan_end else "-"),
            "换模次数": base_m["换模次数"],
            "目标值": round(self.baseline.objective(), 1),
        }
        rows.insert(0, base_row)

        best_name = min(
            (k for k in strats),
            key=lambda k: strats[k].objective())
        return {
            "name": name, "desc": desc, "rows": rows,
            "best": best_name, "best_result": strats[best_name],
            "strategies": strats,
        }

    # ------------------------------------------------------------------
    # 右移重排：受影响任务在原机台上按原顺序向后顺延
    # ------------------------------------------------------------------
    def _right_shift(self, affected, machine_downtime, mold_downtime):
        """受影响任务保持原机台、原顺序，从故障时刻起重新放置；其余任务不动。

        实现：以基线记录初始化全部资源状态（机台/模具/人员），
        然后把受影响任务逐个用引擎的放置算法重新放回原机台。
        """
        eng = self.engine
        affected_ids = {r["任务id"] for r in affected}
        keep = [r for r in self.baseline.records if r["任务id"] not in affected_ids]

        # 初始化资源状态
        mach_free = defaultdict(lambda: eng.plan_start)
        mold_free = defaultdict(lambda: [eng.plan_start])
        mach_last_mold = {}
        hc_used = defaultdict(float)
        for r in sorted(keep, key=lambda x: x["计划结束"]):
            m = r["机台"]
            mach_free[m] = max(mach_free[m], r["计划结束"])
            mach_last_mold[m] = r.get("模具") or None
            if r.get("模具"):
                copies = eng.molds_qty.get(r["模具"], 1)
                slots = mold_free[r["模具"]]
                while len(slots) < copies:
                    slots.append(eng.plan_start)
                ci = min(range(len(slots)), key=lambda i: slots[i])
                slots[ci] = max(slots[ci], r["计划结束"])
            for s, e in r.get("segments", []):
                hc_used[eng._hc_key(r["工段"], s)] += r.get("人员", 0)

        new_records = list(keep)
        # 受影响任务按原开始顺序重新放置（保持原机台）
        t_down_end = None
        for _m, wins in machine_downtime.items():
            t_down_end = max(w[1] for w in wins)
        for md, wins in mold_downtime.items():
            t_down_end = max([t_down_end] + [w[1] for w in wins] if t_down_end
                             else [w[1] for w in wins])

        for rec in sorted(affected, key=lambda x: x["计划开始"]):
            jid = rec["任务id"]
            job = self.jobs_by_id.get(jid)
            if job is None:
                new_records.append(rec)  # 拆分件等找不到原任务时保持原样
                continue
            st = eng._job_static(job)
            m = rec["机台"]
            sec = eng.mach_sec[m]
            earliest = max(mach_free[m],
                           t_down_end or eng.plan_start,
                           eng.plan_start)
            setup = config.CHANGEOVER_HOURS if (
                st["mold"] and mach_last_mold.get(m) != st["mold"]) else 0.0
            plan = eng._place_on_machine(
                m, sec, earliest, st["hours"] + setup, st["persons"],
                st["mold"], machine_downtime, mold_downtime,
                mach_free, mold_free, hc_used)
            if plan is None:
                new_records.append(rec)
                continue
            mach_free[m] = plan["end"]
            mach_last_mold[m] = st["mold"]
            if st["mold"]:
                slots = mold_free[st["mold"]]
                slots[plan["copy"]] = plan["end"]
            for s, e in plan["segments"]:
                hc_used[eng._hc_key(sec, s)] += st["persons"]
            late_days = (plan["end"].date() - job["due"].date()).days
            nr = dict(rec)
            nr.update({
                "计划开始": plan["start"], "计划结束": plan["end"],
                "segments": plan["segments"],
                "延期天数": late_days,
                "是否按期": "是" if late_days <= 0 else "否",
                "换模时长(h)": round(setup, 2),
            })
            new_records.append(nr)

        res = type(self.baseline)()   # ScheduleResult
        res.records = new_records
        eng._compute_metrics(res)
        return res
