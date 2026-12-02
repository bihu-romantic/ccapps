# -*- coding: utf-8 -*-
"""排产顺序优化器：多起点构造启发式 + 禁忌搜索

背景：
  decode() 是确定性解码，排产结果由「任务优先顺序」唯一决定，所以优化对象
  就是顺序向量。优化目标 = 加权(总延期天数, 完工小时, 换模次数, 负载方差)。

流程：
  1. 多起点：用 4 种构造启发式生成初始顺序，各自解码评估，取最优者；
     - EDD(层级优先) / 交期+模具分组 / 交期+层级+模具 / 模具优先(激进分组)
  2. 禁忌搜索（插入邻域 + 模具归组邻域）：
     - 前插：把延期任务移到更靠前位置，赶在交期前完工；
     - 归组：把任务移到同模具任务旁边，消掉中间的换模；
     - 禁忌表防震荡；每轮取邻域最优移动（允许劣化以跳出局部最优），
       全局最优解单独记录。
  评估次数受 config.MAX_EVALS 限制（每次评估 = 一次完整解码，~0.05s）。
"""
import random

import config


class TabuOptimizer:
    def __init__(self, engine, jobs, log=print):
        self.engine = engine
        self.jobs = jobs
        self.log = log
        self.eval_count = 0
        self.history = []
        # 静态信息缓存
        self.schedulable = [j for j in jobs if engine._job_static(j) is not None]
        self.jid2mold = {j["id"]: (engine._job_static(j)["mold"] or "")
                         for j in self.schedulable}
        self.mold2jids = {}
        for jid, mold in self.jid2mold.items():
            if mold:
                self.mold2jids.setdefault(mold, []).append(jid)

    # ------------------------------------------------------------------
    def optimize(self):
        """返回 (best_order, best_result, 报告 dict)"""
        random.seed(config.RANDOM_SEED)

        # ---- 1. 多起点构造启发式 ----
        starts = {
            "EDD(层级优先)": lambda j: (
                -j.get("level", 0), j["due"], j["material"]),
            "交期+模具分组": lambda j: (
                j["due"], self.jid2mold.get(j["id"], ""), j["material"]),
            "交期+层级+模具": lambda j: (
                j["due"], -j.get("level", 0),
                self.jid2mold.get(j["id"], ""), j["material"]),
            "模具优先(激进)": lambda j: (
                self.jid2mold.get(j["id"], ""), j["due"]),
        }
        evals = 0
        results = {}
        for name, key in starts.items():
            ordered = sorted(self.schedulable, key=key)
            od = [j["id"] for j in ordered]
            res = self.engine.decode(self.jobs, order=od)
            evals += 1
            results[name] = (od, res)
            self.history.append((evals, res.objective()))
            self.log(f"  [起点] {name}: 目标 {res.objective():.0f} "
                     f"(延期{res.metrics['延期任务']}/{res.metrics['总延期天数']}天, "
                     f"换模{res.metrics['换模次数']})")

        base_name = min(results, key=lambda k: results[k][1].objective())
        base_order, base_result = results[base_name]
        base_obj = base_result.objective()

        # ---- 2. 禁忌搜索 ----
        best_order, best_result, best_obj = list(base_order), base_result, base_obj
        cur_order, cur_obj = list(base_order), base_obj
        tabu = []
        cur_tardy = {r["任务id"] for r in base_result.records if r["延期天数"] > 0}

        while evals < config.MAX_EVALS:
            moves = self._gen_moves(cur_order, cur_tardy)
            best_move, best_move_obj, best_move_data = None, None, None
            for (jid, to, kind) in moves:
                if evals >= config.MAX_EVALS:
                    break
                if (jid, to) in tabu:
                    continue
                frm = cur_order.index(jid)
                if frm == to:
                    continue
                new_order = self._apply_move(cur_order, jid, frm, to)
                res = self.engine.decode(self.jobs, order=new_order)
                obj = res.objective()
                evals += 1
                self.history.append((evals, obj))
                if best_move_obj is None or obj < best_move_obj:
                    best_move = (jid, to)
                    best_move_obj = obj
                    best_move_data = (res, new_order)
                if obj < best_obj - 1e-9:
                    best_obj, best_order, best_result = obj, new_order, res
            if best_move is None:
                break
            # 接受本步（含劣化，帮助跳出局部最优）
            jid, to = best_move
            frm = cur_order.index(jid)
            cur_order = best_move_data[1]
            cur_tardy = {r["任务id"] for r in best_move_data[0].records
                         if r["延期天数"] > 0}
            tabu.append((jid, frm))
            if len(tabu) > config.TABU_LEN:
                tabu.pop(0)

        report = {
            "最优起点": base_name,
            "起点目标值": round(base_obj, 1),
            "优化目标值": round(best_obj, 1),
            "目标改善": round(base_obj - best_obj, 1),
            "改善幅度": f"{(base_obj - best_obj) / base_obj * 100:.1f}%",
            "评估次数": evals,
        }
        self.log(f"  [优化] {base_name} {base_obj:.0f} → {best_obj:.0f}"
                 f"（改善 {report['目标改善']}，{report['改善幅度']}，评估 {evals} 次）")
        return best_order, best_result, report

    # ------------------------------------------------------------------
    def _gen_moves(self, order, tardy_ids):
        """生成邻域动作：(任务id, 目标位置, 动作类型)"""
        moves = []
        pos = {jid: i for i, jid in enumerate(order)}
        # 1) 延期任务前插
        cands = [jid for jid in tardy_ids if jid in pos]
        random.shuffle(cands)
        for jid in cands[:config.LS_CANDIDATES]:
            frm = pos[jid]
            for step in (2, 4, 8, 16):
                to = frm - step
                if 0 <= to < len(order):
                    moves.append((jid, to, "早排"))
        # 2) 模具归组：同模具任务移到一起（消换模）
        for jid in cands[:10]:
            mold = self.jid2mold.get(jid)
            if not mold:
                continue
            siblings = self.mold2jids.get(mold, [])
            if len(siblings) < 2:
                continue
            other = random.choice(siblings)
            if other in pos and other != jid:
                moves.append((jid, pos[other] + 1, "归组"))
        # 3) 随机多样性移动
        for _ in range(5):
            jid = random.choice(order)
            if pos[jid] < 2:
                continue
            lo = max(0, pos[jid] - 60)
            to = random.randrange(lo, pos[jid])
            moves.append((jid, to, "扰动"))
        return moves[:80]

    @staticmethod
    def _apply_move(order, jid, frm, to):
        new_order = list(order)
        new_order.pop(frm)
        if to > frm:
            to -= 1
        new_order.insert(max(0, to), jid)
        return new_order
