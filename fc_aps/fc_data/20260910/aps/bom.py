# -*- coding: utf-8 -*-
"""BOM 多层展开

功能：
1. explode(parent, qty) —— 按单耗递归展开整棵 BOM 树，返回各子件总需求（按层级分组）；
2. direct_children(parent) —— 父件的一级子件清单（齐套校验、前置约束用）；
3. 计算物料低位码（低阶码），保证排产时子件任务排在父件任务之前；
4. 环保护：BOM 中若出现循环引用，按已访问集合截断并告警。
"""
from collections import defaultdict

import config


class BomExplorer:
    def __init__(self, data: dict):
        self.bom = data["bom"]                 # 父 -> [(子, 单耗)]
        self.attr = data.get("material_attr", {})
        self.mfg_mats = data.get("mfg_mats", set())
        self.name = data.get("material_name", {})
        self._low_level = None
        self._cycles = []

    # ---------------------------------------------------------------
    # 低位码：level(mat) = max(level(children)) + 1，只有自制件参与排产
    # ---------------------------------------------------------------
    def low_level(self, material: str) -> int:
        """物料在 BOM 中的最低层级（0 = 最底层），用于子件先排、父件后排"""
        if self._low_level is None:
            self._build_low_level()
        return self._low_level.get(material, 0)

    def _build_low_level(self):
        self._low_level = defaultdict(int)
        self._cycles = []
        self._in_stack = set()

        def visit(mat, depth, path):
            if depth > config.BOM_MAX_LEVEL:
                return
            if mat in self._in_stack:
                self._cycles.append(path + [mat])
                return
            self._in_stack.add(mat)
            for child, _qty in self.bom.get(mat, []):
                lvl = depth + 1
                if lvl > self._low_level[child]:
                    self._low_level[child] = lvl
                visit(child, lvl, path + [mat])
            self._in_stack.discard(mat)

        roots = set(self.bom.keys())
        for root in roots:
            visit(root, 0, [])
        # 无 BOM 子件的物料层码为 0
        for mat in self.attr:
            self._low_level.setdefault(mat, 0)

    # ---------------------------------------------------------------
    # 整树展开
    # ---------------------------------------------------------------
    def explode(self, parent: str, qty: float):
        """展开 parent 的全部下级需求。

        返回:
          levels: list of list，按层级从低到高的自制件层级，
                  每层是 [(子件编码, 需求量), ...]
          purchase: dict 外购/外协子件 -> 需求量（只做齐套校验）
        """
        total = defaultdict(float)   # 物料 -> 总需求（含路径系数）
        self._accumulate(parent, qty, total, set(), 0)

        levels = defaultdict(lambda: defaultdict(float))
        purchase = defaultdict(float)
        for mat, need in total.items():
            if need <= 0:
                continue
            if mat in self.mfg_mats and mat in self.bom:  # 自制且有 BOM 结构
                levels[self.low_level(mat)][mat] += need
            else:
                purchase[mat] += need
        ordered_levels = []
        for lvl in sorted(levels.keys(), reverse=True):  # 低位码大 = 更底层
            ordered_levels.append((lvl, sorted(levels[lvl].items())))
        return ordered_levels, dict(purchase)

    def _accumulate(self, mat, qty, total, visiting, depth):
        if depth > config.BOM_MAX_LEVEL or mat in visiting:
            return
        visiting.add(mat)
        for child, per in self.bom.get(mat, []):
            need = qty * per
            if need <= 0:
                continue
            total[child] += need
            self._accumulate(child, need, total, visiting, depth + 1)
        visiting.discard(mat)

    # ---------------------------------------------------------------
    # 一级子件（齐套校验用）
    # ---------------------------------------------------------------
    def direct_children(self, parent: str):
        """[(子件编码, 单耗), ...] 去重合并同子件"""
        merged = defaultdict(float)
        for child, per in self.bom.get(parent, []):
            merged[child] += per
        return sorted(merged.items())

    def is_mfg(self, material: str) -> bool:
        """是否自制件（需要安排机台加工）"""
        return material in self.mfg_mats

    def cycle_report(self):
        if self._low_level is None:
            self._build_low_level()
        return self._cycles
