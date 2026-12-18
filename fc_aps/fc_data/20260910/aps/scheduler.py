# -*- coding: utf-8 -*-
"""约束排产引擎（生产级约束版）

支持的约束：
  C1 机台串行      —— 同一机台同一时刻只干一个活；
  C2 模具份数      —— 同一副模具串行使用，模具数量 > 1 可多机并行；
  C3 换模时间      —— 机台前后任务模具不同时，插入换模工时（占用机台与模具）；
  C4 班次日历      —— 只在机台所属工段的班次窗口内加工，非上班时间自动顺延；
  C5 人员硬约束    —— 工段同一班次内，并发任务的配置人数之和不得超过出勤人数，
                      超员时任务顺延到下一个班次窗口（可关闭，见 config）；
  C6 前置关系      —— 父件（总成）开工不得早于其全部自制子件（BOM 展开）完工；
  C7 机台/模具停机 —— 仿真场景下给定不可用时间窗，任务绕开。

decode() 是纯函数式的完整解码：给定任务集合与优先顺序，输出唯一可行排产方案。
优化器（optimizer.py）与仿真器（simulator.py）都复用这个解码器。
"""
import bisect
import heapq
from collections import defaultdict
from datetime import datetime, timedelta

import config


class ScheduleResult:
    """一次解码的完整结果"""

    def __init__(self):
        self.records = []        # 已排产记录（dict 列表）
        self.unscheduled = []    # 无法排产的任务（含原因）
        self.makespan_end = None
        self.metrics = {}

    def objective(self):
        """优化目标：加权 延期 + 完工时间 + 换模 + 负载方差"""
        m = self.metrics
        return (config.W_TARDINESS * m["总延期天数"]
                + config.W_MAKESPAN * m["完工小时"]
                + config.W_CHANGEOVER * m["换模次数"]
                + config.W_UTILIZATION * m["负载方差"])


class ScheduleEngine:
    def __init__(self, data: dict):
        self.data = data
        self.plan_start = datetime.strptime(config.PLAN_START, "%Y-%m-%d %H:%M:%S")
        self.mach_sec = data["machine_section"]
        self.interval_hc = data["interval_headcount"]   # (工段, s, e) -> 出勤
        self.molds_qty = data["mold_qty"]
        # 各工段班次窗口（已含顺延部分），及其结束时间数组（用于二分加速）
        self.intervals = data["calendar"]
        self._interval_ends = {sec: [e for _s, e in v]
                               for sec, v in self.intervals.items()}
        self._static_cache = {}

    # ------------------------------------------------------------------
    # 对外主入口：完整解码
    # ------------------------------------------------------------------
    def decode(self, jobs, order=None, *, machine_downtime=None,
               mold_downtime=None, frozen=None, extra_jobs=None):
        """按优先顺序对任务集合作完整排产。

        参数：
          jobs            任务列表（demand.build_jobs 输出）
          order           任务 id 的优先顺序；None = 默认（层级深→交期早）
          machine_downtime {机台: [(开始,结束)]}  停机窗口（仿真用）
          mold_downtime   {模具: [(开始,结束)]}   损坏窗口（仿真用）
          frozen          已排产并冻结的记录列表（仿真冻结段），占用资源
          extra_jobs      追加任务（如急单），优先级按 due 提前
        返回 ScheduleResult
        """
        all_jobs = list(jobs) + list(extra_jobs or [])
        jobs_by_id = {j["id"]: j for j in all_jobs}

        # ---- 1. 任务静态属性（缓存） ----
        static, unschedulable = {}, []
        for j in all_jobs:
            st = self._job_static(j)
            if st is None:
                why = "缺标准工时" if j["material"] not in self.data["std_hours"] \
                      else "无机台对照/机台无日历"
                unschedulable.append({**j, "原因": why})
            else:
                static[j["id"]] = st

        # ---- 2. 优先顺序 ----
        if order is None:
            schedulable = [j for j in all_jobs if j["id"] in static]
            schedulable.sort(key=lambda j: (static[j["id"]]["rank_key"], j["id"]))
            order = [j["id"] for j in schedulable]
        else:
            seen = set()
            fixed = []
            for jid in order:
                if jid in static and jid not in seen:
                    seen.add(jid)
                    fixed.append(jid)
            for jid, st in static.items():
                if jid not in seen:
                    fixed.append(jid)
            order = fixed

        # ---- 3. 前置计数 + 就绪堆（按 order 位置取最小） ----
        pos_of = {jid: i for i, jid in enumerate(order)}
        remain_deps, dependents = {}, defaultdict(list)
        for jid, st in static.items():
            prereqs = [p for p in st["prereq_ids"] if p in static]
            remain_deps[jid] = len(prereqs)
            for p in prereqs:
                dependents[p].append(jid)
        ready = [(pos_of[jid], jid) for jid, n in remain_deps.items() if n == 0]
        heapq.heapify(ready)
        # 急单插队：extra_jobs 视为最优先
        if extra_jobs:
            boost = min(pos_of.values(), default=0) - len(extra_jobs)
            boost_map = {j["id"]: boost - i for i, j in enumerate(extra_jobs)}
            ready = [(boost_map.get(jid, p), jid) for p, jid in ready]
            heapq.heapify(ready)

        # ---- 4. 资源状态 ----
        mach_free = defaultdict(lambda: self.plan_start)     # 机台 -> 空闲时刻
        mach_last_mold = {}                                  # 机台 -> 上次模具
        mold_free = defaultdict(lambda: [self.plan_start])    # 模具 -> 各副本空闲时刻
        hc_used = defaultdict(float)                          # (工段,s,e) -> 已用人数
        done_end = {}                                        # 任务id -> 完工时刻
        result = ScheduleResult()

        # 冻结记录：先占资源
        for rec in (frozen or []):
            m = rec["机台"]
            mach_free[m] = max(mach_free[m], rec["计划结束"])
            mach_last_mold[m] = rec.get("模具") or None
            if rec.get("模具"):
                copies = self.molds_qty.get(rec["模具"], 1)
                slots = mold_free[rec["模具"]]
                while len(slots) < copies:
                    slots.append(self.plan_start)
                ci = min(range(copies), key=lambda i: slots[i])
                slots[ci] = max(slots[ci], rec["计划结束"])
            for s, e in rec.get("segments", []):
                hc_used[self._hc_key(rec["工段"], s)] += rec.get("人员", 0)
            result.records.append(rec)

        # ---- 5. 逐任务派工 ----
        while ready:
            _, jid = heapq.heappop(ready)
            st = static[jid]
            job = jobs_by_id[jid]

            prereq_end = self.plan_start
            for p in st["prereq_ids"]:
                if p in done_end:
                    prereq_end = max(prereq_end, done_end[p])

            best = None
            for rank, m in enumerate(st["machines"]):
                sec = self.mach_sec[m]
                earliest = max(mach_free[m], prereq_end, self.plan_start)
                setup = (config.CHANGEOVER_HOURS
                         if mach_last_mold.get(m) not in (None, st["mold"])
                         and st["mold"] else 0.0)
                total = st["hours"] + setup
                plan = self._place_on_machine(
                    m, sec, earliest, total, st["persons"], st["mold"],
                    machine_downtime or {}, mold_downtime or {},
                    mach_free, mold_free, hc_used)
                if plan is None:
                    continue
                cand = {"end": plan["end"], "rank": rank, "machine": m,
                        "setup": setup, **plan}
                if best is None or (cand["end"], cand["rank"]) < (best["end"], best["rank"]):
                    best = cand

            if best is None:
                result.unscheduled.append({**job, "原因": "班次日历不足或人员长期不足"})
                self._release_dependents(jid, dependents, remain_deps, ready, pos_of, boost_map=None)
                continue

            # 提交资源
            m = best["machine"]
            mach_free[m] = best["end"]
            mach_last_mold[m] = st["mold"]
            if st["mold"]:
                slots = mold_free[st["mold"]]
                while len(slots) < best["copies"]:
                    slots.append(self.plan_start)
                slots[best["copy"]] = best["end"]
            for s, e in best["segments"]:
                hc_used[self._hc_key(self.mach_sec[m], s)] += st["persons"]
            done_end[jid] = best["end"]

            due = job["due"]
            late_days = (best["end"].date() - due.date()).days
            result.records.append({
                "任务id": jid,
                "物料编码": job["material"],
                "物料名称": job["name"] or self.data["material_name"].get(job["material"], ""),
                "组织编码": job.get("org", ""),
                "交期": due,
                "排产数量": job["qty"],
                "加工时长(h)": round(st["hours"], 2),
                "换模时长(h)": round(best["setup"], 2),
                "机台": m,
                "工段": self.mach_sec[m],
                "模具": st["mold"] or "",
                "人员": st["persons"],
                "计划开始": best["start"],
                "计划结束": best["end"],
                "segments": best["segments"],
                "延期天数": late_days,
                "是否按期": "是" if late_days <= 0 else "否",
                "任务类型": "子件" if job.get("is_component") else "成品",
                "拆分序号": job.get("split_idx", 0),
                "拆分总数": job.get("split_total", 1),
                "层级": job.get("level", 0),
                "需求来源": job.get("source", ""),
            })
            self._release_dependents(jid, dependents, remain_deps, ready, pos_of)

        result.unscheduled.extend(unschedulable)
        # 兜底：前置成环等导致永远无法就绪的任务，忽略前置强行排入未排产清单
        skipped_ids = {u["id"] for u in result.unscheduled}
        for jid, st in static.items():
            if jid not in done_end and jid not in skipped_ids:
                result.unscheduled.append({**jobs_by_id[jid], "原因": "前置任务未完成(疑似BOM环)"})
        self._compute_metrics(result)
        return result

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------
    def _release_dependents(self, jid, dependents, remain_deps, ready, pos_of, boost_map=None):
        for d in dependents.get(jid, []):
            remain_deps[d] -= 1
            if remain_deps[d] == 0:
                prio = pos_of.get(d, 10 ** 9)
                if boost_map and d in boost_map:
                    prio = boost_map[d]
                heapq.heappush(ready, (prio, d))

    def _hc_key(self, sec, seg_start):
        """段落 -> (工段, 班次窗口) 的归一 key（段落必落在某个班次窗口内）"""
        ends = self._interval_ends.get(sec, [])
        i = bisect.bisect_right(ends, seg_start)
        if i >= len(self.intervals[sec]):
            i = len(self.intervals[sec]) - 1
        return (sec, self.intervals[sec][i][0], self.intervals[sec][i][1])

    def _job_static(self, job):
        """任务静态属性缓存：工时/人员/机台/模具/排序键/前置"""
        jid = job["id"]
        if jid in self._static_cache:
            return self._static_cache[jid]
        mat = job["material"]
        std = self.data["std_hours"].get(mat)
        if not std or std["小时产量"] <= 0:
            return None
        machines = [m for m in self.data["material_machines"].get(mat, [])
                    if m in self.mach_sec and self.mach_sec[m] in self.intervals]
        if not machines:
            return None
        mold = self.data["material_mold"].get(mat)
        copies = self.molds_qty.get(mold, 1) if mold else 1
        st = {
            "hours": job["qty"] / std["小时产量"],
            "persons": std["配置人数"],
            "machines": machines,
            "mold": mold,
            "copies": copies,
            "prereq_ids": list(job.get("prereq_ids") or []),
            "rank_key": (-job.get("level", 0), job["due"], mat),
        }
        self._static_cache[jid] = st
        return st

    def _place_on_machine(self, machine, sec, earliest, hours, persons, mold,
                          mach_down, mold_down, mach_free, mold_free, hc_used):
        """在指定机台上安排 hours 小时加工（含换模），返回占用方案或 None。

        规则：
          - 只在班次窗口内累计工时，遇停机窗口自动跳过；
          - 人员约束：窗口内已用人数 + 本任务人数 <= 出勤人数，超员则跳过该窗口；
          - 模具副本取空闲最早的一副；若加工区间与模具停机窗冲突则顺延重试。
        """
        intervals = self.intervals.get(sec, [])
        ends = self._interval_ends.get(sec, [])
        downs = sorted(mach_down.get(machine, []))

        # 模具副本：选空闲最早的
        if mold:
            copies = self.molds_qty.get(mold, 1)
            slots = mold_free[mold]
            while len(slots) < copies:
                slots.append(self.plan_start)
            copy = min(range(len(slots)), key=lambda i: slots[i])
            t_ready = max(earliest, slots[copy])
        else:
            copy, t_ready = None, earliest

        for _retry in range(config.HEADCOUNT_MAX_RETRY):
            segments, remain = [], hours
            start = None
            i = bisect.bisect_left(ends, t_ready) - 1
            i = max(i, 0)
            while i < len(intervals) and remain > 0:
                s, e = intervals[i]
                t = max(s, t_ready)
                if e <= t:
                    i += 1
                    continue
                # 机台停机窗口
                for ds, de in downs:
                    if ds <= t < de:
                        t = de
                    if s < ds < t and de > t:
                        # 停机窗口把班次切断，跳到停机结束
                        t = max(t, de)
                if e <= t:
                    i += 1
                    continue
                # 人员约束（按班次窗口整体校验，保守但可行）
                key = (sec, s, e)
                if config.HEADCOUNT_CONSTRAINT:
                    if hc_used[key] + persons > self.interval_hc.get(key, 1e9):
                        i += 1
                        continue
                if start is None:
                    start = t
                take = min(remain, (e - t).total_seconds() / 3600.0)
                end = t + timedelta(hours=take)
                segments.append((t, end))
                remain -= take
                i += 1
            if remain > 0 or start is None:
                return None  # 日历用尽
            end = segments[-1][1]
            # 模具停机冲突检查：加工区间与模具损坏窗重叠则顺延重试
            if mold:
                conflict = None
                for ds, de in mold_down.get(mold, []):
                    for gs, ge in segments:
                        if gs < de and ge > ds:
                            conflict = de
                            break
                    if conflict:
                        break
                if conflict is not None:
                    t_ready = max(t_ready, conflict)
                    continue
            return {"start": start, "end": end, "segments": segments,
                    "copy": copy, "copies": copies if mold else 1}
        return None

    # ------------------------------------------------------------------
    # 指标
    # ------------------------------------------------------------------
    def _compute_metrics(self, result: ScheduleResult):
        recs = [r for r in result.records]
        if not recs:
            result.metrics = {k: 0 for k in
                              ("按期任务", "延期任务", "总延期天数", "平均延期",
                               "换模次数", "完工小时", "负载方差", "排产总量")}
            result.makespan_end = None
            return
        ends = [r["计划结束"] for r in recs]
        starts = [r["计划开始"] for r in recs]
        makespan_start = min(starts)
        makespan_end = max(ends)
        late = [r for r in recs if r["延期天数"] > 0]
        load = defaultdict(float)
        for r in recs:
            load[r["机台"]] += r["加工时长(h)"] + r["换模时长(h)"]
        vals = list(load.values())
        mean = sum(vals) / len(vals) if vals else 0
        var = sum((v - mean) ** 2 for v in vals) / len(vals) if vals else 0
        result.makespan_end = makespan_end
        result.metrics = {
            "按期任务": len(recs) - len(late),
            "延期任务": len(late),
            "总延期天数": sum(r["延期天数"] for r in late),
            "平均延期": (sum(r["延期天数"] for r in late) / len(late)) if late else 0,
            "换模次数": sum(1 for r in recs if r["换模时长(h)"] > 0),
            "完工小时": (makespan_end - makespan_start).total_seconds() / 3600.0,
            "负载方差": round(var, 2),
            "排产总量": sum(r["排产数量"] for r in recs),
        }

    def machine_load(self, result: ScheduleResult):
        """机台负荷表"""
        load = {}
        for r in result.records:
            d = load.setdefault(r["机台"], {
                "工段": r["工段"], "排产任务数": 0, "排产工时(h)": 0.0,
                "换模工时(h)": 0.0, "首次开始": r["计划开始"],
                "最后结束": r["计划结束"], "延期任务数": 0})
            d["排产任务数"] += 1
            d["排产工时(h)"] += r["加工时长(h)"]
            d["换模工时(h)"] += r["换模时长(h)"]
            d["首次开始"] = min(d["首次开始"], r["计划开始"])
            d["最后结束"] = max(d["最后结束"], r["计划结束"])
            if r["延期天数"] > 0:
                d["延期任务数"] += 1
        rows = []
        for m, d in load.items():
            cal_hours = 0.0
            for s, e in self.intervals.get(d["工段"], []):
                s2, e2 = max(s, self.plan_start), min(e, d["最后结束"])
                if e2 > s2:
                    cal_hours += (e2 - s2).total_seconds() / 3600.0
            rows.append({
                "机台": m, "工段": d["工段"],
                "排产任务数": d["排产任务数"],
                "排产工时(h)": round(d["排产工时(h)"], 1),
                "换模工时(h)": round(d["换模工时(h)"], 1),
                "日历工时(h)": round(cal_hours, 1),
                "利用率": f"{(d['排产工时(h)'] / cal_hours * 100):.0f}%" if cal_hours > 0 else "-",
                "延期任务数": d["延期任务数"],
            })
        rows.sort(key=lambda r: (r["工段"], r["机台"]))
        return rows
