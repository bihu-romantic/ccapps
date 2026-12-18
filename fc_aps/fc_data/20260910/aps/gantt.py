# -*- coding: utf-8 -*-
"""排产甘特图（Web 可视化）

生成一个自包含 HTML：无外部依赖（不引 CDN），内嵌排产数据 + 原生 JS 渲染。

功能：
  - 多数据集切换：基线方案 / 各仿真场景最优方案；
  - 按工段筛选、只看延期任务、机台折叠展开；
  - SVG 甘特：跨班次的任务分段绘制，机台行 + 时间轴 + 当日分隔线；
  - 悬浮提示：物料、数量、机台、模具、开始/结束、是否按期；
  - 机台负荷条形图 + 汇总指标卡片。
"""
import json
import os
from datetime import datetime

import config


def _record_view(r):
    """把排产记录转成前端需要的精简字段"""
    return {
        "id": str(r.get("任务id", "")),
        "mat": r.get("物料编码", ""),
        "name": r.get("物料名称", ""),
        "qty": float(r.get("排产数量", 0)),
        "machine": r.get("机台", ""),
        "section": r.get("工段", ""),
        "mold": r.get("模具", ""),
        "start": r.get("计划开始").strftime("%Y-%m-%d %H:%M:%S"),
        "end": r.get("计划结束").strftime("%Y-%m-%d %H:%M:%S"),
        "segs": [[s.strftime("%Y-%m-%d %H:%M:%S"), e.strftime("%Y-%m-%d %H:%M:%S")]
                 for s, e in (r.get("segments") or [])],
        "late": int(r.get("延期天数", 0) or 0) > 0,
        "lateDays": int(r.get("延期天数", 0) or 0),
        "type": r.get("任务类型", "成品"),
        "hours": float(r.get("加工时长(h)", 0) or 0),
    }


def build_gantt_html(datasets: dict, out_path: str):
    """datasets: {名称: {"result": ScheduleResult, "engine": engine, "label": 描述}}"""
    payload = {}
    for name, ds in datasets.items():
        res = ds["result"]
        eng = ds["engine"]
        recs = [_record_view(r) for r in res.records]
        load = eng.machine_load(res)
        payload[name] = {
            "label": ds.get("label", name),
            "records": recs,
            "load": load,
            "summary": {
                "任务数": len(recs),
                "延期任务": res.metrics.get("延期任务", 0),
                "总延期天数": res.metrics.get("总延期天数", 0),
                "换模次数": res.metrics.get("换模次数", 0),
                "完工时间": res.makespan_end.strftime("%m-%d %H:%M")
                            if res.makespan_end else "-",
            },
        }

    html = _HTML_TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path


# ------------------------------------------------------------------
# HTML / JS / CSS 模板
# ------------------------------------------------------------------
_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<title>车间排产甘特图 · fc_aps</title>
<style>
  :root {
    --bg:#f5f7fa; --card:#ffffff; --border:#e3e8ee; --text:#1f2733;
    --muted:#66788a; --accent:#2f6fed; --late:#e5484d; --ok:#3b82f6;
    --comp:#8b5cf6; --rush:#f59e0b; --hover:#eef4ff;
  }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { font-family:"Microsoft YaHei","PingFang SC",sans-serif; background:var(--bg);
         color:var(--text); padding:16px; }
  h1 { font-size:18px; margin-bottom:4px; }
  .sub { color:var(--muted); font-size:12px; margin-bottom:12px; }
  .toolbar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-bottom:12px; }
  .tabs { display:flex; gap:6px; flex-wrap:wrap; }
  .tab { padding:6px 14px; border:1px solid var(--border); border-radius:18px;
         background:var(--card); cursor:pointer; font-size:13px; }
  .tab.active { background:var(--accent); color:#fff; border-color:var(--accent); }
  select, input[type=checkbox] { font-size:13px; padding:5px 8px; border:1px solid var(--border);
         border-radius:6px; background:var(--card); color:var(--text); }
  label.chk { font-size:13px; color:var(--muted); display:flex; align-items:center; gap:4px; }
  .cards { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px;
          padding:10px 16px; min-width:130px; }
  .card .v { font-size:20px; font-weight:700; }
  .card .k { font-size:12px; color:var(--muted); }
  .card.warn .v { color:var(--late); }
  #gantt { background:var(--card); border:1px solid var(--border); border-radius:10px;
           overflow-x:auto; padding:8px; }
  #tooltip { position:fixed; display:none; background:#1f2733; color:#fff; font-size:12px;
             padding:8px 10px; border-radius:6px; pointer-events:none; z-index:10;
             line-height:1.7; white-space:nowrap; box-shadow:0 4px 12px rgba(0,0,0,.2); }
  .legend { display:flex; gap:14px; margin:10px 2px; font-size:12px; color:var(--muted);
            flex-wrap:wrap; }
  .legend i { display:inline-block; width:10px; height:10px; border-radius:2px;
              margin-right:4px; vertical-align:middle; }
  .loadwrap { margin-top:16px; background:var(--card); border:1px solid var(--border);
             border-radius:10px; padding:12px; }
  .loadwrap h3 { font-size:14px; margin-bottom:8px; }
  .loadrow { display:flex; align-items:center; gap:8px; font-size:12px; margin:3px 0; }
  .loadrow .m { width:60px; font-weight:600; }
  .loadrow .barwrap { flex:1; background:#eef1f5; border-radius:4px; height:12px; overflow:hidden; }
  .loadrow .bar { height:100%; background:var(--ok); border-radius:4px; }
  .loadrow .pct { width:52px; text-align:right; color:var(--muted); }
</style>
</head>
<body>
<h1>车间排产甘特图</h1>
<div class="sub">fc_aps 排产引擎 · 数据生成时间：__GEN__</div>

<div class="toolbar">
  <div class="tabs" id="tabs"></div>
  <select id="secFilter"></select>
  <label class="chk"><input type="checkbox" id="lateOnly"> 只看延期</label>
  <select id="zoom">
    <option value="4">时间轴 4px/h</option>
    <option value="8" selected>8px/h</option>
    <option value="16">16px/h</option>
    <option value="32">32px/h</option>
  </select>
</div>

<div class="cards" id="cards"></div>
<div class="legend">
  <span><i style="background:var(--ok)"></i>成品·按期</span>
  <span><i style="background:var(--comp)"></i>自制子件</span>
  <span><i style="background:var(--late)"></i>延期任务</span>
  <span><i style="background:var(--rush)"></i>急单</span>
</div>

<div id="gantt"><svg id="svg" xmlns="http://www.w3.org/2000/svg"></svg></div>

<div class="loadwrap"><h3>机台负荷（排产工时 / 日历工时）</h3><div id="load"></div></div>
<div id="tooltip"></div>

<script>
const DATA = __DATA__;
const DAY = 24 * 3600 * 1000;
let curKey = Object.keys(DATA)[0];
let svgNS = "http://www.w3.org/2000/svg";
const $ = id => document.getElementById(id);

function fmtT(s){ return s.slice(5,16); }

// ---------- tabs ----------
function buildTabs(){
  const tabs = $("tabs"); tabs.innerHTML = "";
  Object.entries(DATA).forEach(([key, ds]) => {
    const b = document.createElement("button");
    b.className = "tab" + (key === curKey ? " active" : "");
    b.textContent = ds.label;
    b.onclick = () => { curKey = key; render(); };
    tabs.appendChild(b);
  });
}

// ---------- section filter ----------
function buildSecFilter(records){
  const sel = $("secFilter"); sel.innerHTML = "";
  const secs = ["全部工段", ...new Set(records.map(r => r.section))];
  secs.forEach((s, i) => {
    const o = document.createElement("option");
    o.value = i === 0 ? "" : s; o.textContent = s;
    sel.appendChild(o);
  });
}

// ---------- summary cards ----------
function buildCards(summary){
  const items = [
    ["任务数", summary["任务数"], ""],
    ["延期任务", summary["延期任务"], "warn"],
    ["总延期天数", summary["总延期天数"], "warn"],
    ["换模次数", summary["换模次数"], ""],
    ["完工时间", summary["完工时间"], ""],
  ];
  $("cards").innerHTML = items.map(([k, v, cls]) =>
    `<div class="card ${cls}"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");
}

// ---------- gantt ----------
function render(){
  const ds = DATA[curKey];
  const records = ds.records;
  buildTabs();
  buildSecFilter(records);
  buildCards(ds.summary);
  drawGantt(records);
  drawLoad(ds.load);
  $("lateOnly").onchange = render;
  $("zoom").onchange = render;
  $("secFilter").onchange = render;
}

function drawGantt(allRecs){
  const secF = $("secFilter").value;
  const lateOnly = $("lateOnly").checked;
  const pxPerH = parseFloat($("zoom").value);
  let recs = allRecs.filter(r => (!secF || r.section === secF));
  if (lateOnly) recs = recs.filter(r => r.late);
  if (!recs.length){ $("svg").innerHTML = "<text x='20' y='30' fill='#888'>无任务</text>"; return; }

  // 机台行（按工段分组）
  const sections = {};
  recs.forEach(r => {
    (sections[r.section] = sections[r.section] || new Set()).add(r.machine);
  });
  const rows = [];
  Object.keys(sections).sort().forEach(sec => {
    [...sections[sec]].sort().forEach(m => rows.push({sec, m}));
  });

  const t0 = Math.min(...recs.flatMap(r => r.segs.map(s => +new Date(s[0]))));
  const t1 = Math.max(...recs.flatMap(r => r.segs.map(s => +new Date(s[1]))));
  const rowH = 26, labelW = 130, topPad = 46, leftGutter = 10;
  const width = Math.max(1200, (t1 - t0) / 3600000 * pxPerH) + labelW + 40;
  const height = topPad + rows.length * rowH + 20;
  const x = t => labelW + (+new Date(t) - t0) / 3600000 * pxPerH;

  const svg = $("svg");
  svg.setAttribute("width", width); svg.setAttribute("height", height);
  svg.innerHTML = "";

  // 时间轴：按天（注意用本地时间，不能用 toISOString 的 UTC）
  const pad = n => (n < 10 ? "0" : "") + n;
  let day = new Date(t0); day.setHours(0,0,0,0);
  while (+day < t1) {
    const dstr = `${day.getFullYear()}-${pad(day.getMonth()+1)}-${pad(day.getDate())} 00:00:00`;
    const gx = x(dstr);
    appendEl(svg, "line", {x1:gx, y1:36, x2:gx, y2:height-10,
             stroke:"#dfe6ee", "stroke-width":1});
    appendEl(svg, "text", {x:gx+4, y:30, "font-size":11, fill:"#8896a6"})
      .textContent = `${day.getMonth()+1}/${day.getDate()}`;
    day = new Date(+day + DAY);
  }

  // 行
  rows.forEach((row, i) => {
    const y = topPad + i * rowH;
    if (row.m === [...sections[row.sec]][0]) {  // 工段分隔标注
      appendEl(svg, "text", {x:4, y:y-4, "font-size":11, fill:"#8896a6"})
        .textContent = "▸ " + row.sec;
    }
    appendEl(svg, "line", {x1:0, y1:y+rowH-4, x2:width, y2:y+rowH-4,
             stroke:"#eef1f5", "stroke-width":1});
    const t = appendEl(svg, "text", {x:6, y:y+13, "font-size":12,
                  fill:"#1f2733", "font-weight":600});
    t.textContent = row.m;
    // 该机台的任务段
    recs.filter(r => r.machine === row.m).forEach(r => {
      const color = r.late ? "#e5484d" : (r.type === "子件" ? "#8b5cf6"
                     : (r.id.startsWith("RUSH") ? "#f59e0b" : "#3b82f6"));
      (r.segs.length ? r.segs : [[r.start, r.end]]).forEach(sg => {
        const bx = x(sg[0]), bw = Math.max(2, x(sg[1]) - x(sg[0]));
        const rect = appendEl(svg, "rect", {
          x: bx, y: y + 3, width: bw, height: rowH - 10, rx: 3,
          fill: color, opacity: 0.85, stroke: "none", cursor: "pointer" });
        rect.addEventListener("mousemove", ev => showTip(ev, r));
        rect.addEventListener("mouseleave", () => $("tooltip").style.display = "none");
      });
    });
  });
}

function appendEl(svg, tag, attrs){
  const el = document.createElementNS(svgNS, tag);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  svg.appendChild(el);
  return el;
}

function showTip(ev, r){
  const tip = $("tooltip");
  tip.innerHTML = `<b>${r.mat}</b> ${r.name || ""}<br>
    数量 ${r.qty.toLocaleString()} 件 · 工时 ${r.hours}h<br>
    机台 ${r.machine} · 模具 ${r.mold || "-"}<br>
    ${fmtT(r.start)} → ${fmtT(r.end)}<br>
    ${r.type}${r.late ? ` · <span style="color:#ffb4b6">延期 ${r.lateDays} 天</span>` : " · 按期"}`;
  tip.style.display = "block";
  tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 260) + "px";
  tip.style.top = (ev.clientY + 14) + "px";
}

// ---------- 机台负荷 ----------
function drawLoad(load){
  const box = $("load"); box.innerHTML = "";
  const maxCal = Math.max(...load.map(l => +String(l["日历工时(h)"]).replace("-","0") || 0), 1);
  load.forEach(l => {
    const cal = +String(l["日历工时(h)"]).replace("-","0") || 0;
    const pct = cal > 0 ? Math.min(100, l["排产工时(h)"] / cal * 100) : 0;
    const row = document.createElement("div");
    row.className = "loadrow";
    row.innerHTML = `<span class="m">${l["机台"]}</span>
      <div class="barwrap"><div class="bar" style="width:${pct}%;
        background:${pct>90 ? "var(--late)" : pct>60 ? "var(--ok)" : "#9cc3f7"}"></div></div>
      <span class="pct">${l["利用率"]}</span>
      <span style="color:#8896a6">${l["工段"]} · ${l["排产任务数"]}个任务${
        l["延期任务数"] ? ` · 延期${l["延期任务数"]}` : ""}</span>`;
    box.appendChild(row);
  });
}

render();
</script>
</body>
</html>"""

if __name__ == "__main__":
    print("本模块由 main.py 调用，不单独运行。")
