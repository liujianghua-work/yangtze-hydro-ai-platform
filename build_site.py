# -*- coding: utf-8 -*-
"""
编译生成《长江水文智算 · Yangtze Hydro v6.0（权威实测重训版）》独立网站前端 web/index.html。
v6.0 准确性全面重构亮点：
- 100% 权威实测数据重训：融合大通 2003–2020 连续 6,575 天逐日实测流量（Zenodo-22975242）、
  大通 1953–2018 官方泥沙序列（ECNU/CWRC）、CWRC 1970–2017 13 站年输沙表与 2018–2025
  水利部《中国河流泥沙公报》/《长江泥沙公报》/《三峡工程公报》多站实测记录；
- 水位-流量引擎升级为「全局幂律骨架 + Fritsch-Carlson 单调保形 PCHIP 复式断面残差」+
  2003–2025 三峡蓄水河床冲刷平滑下切修正，12 站 LOOCV 0.012–0.224 m，300 点闭环残差 < 10^-6%；
- 全流域 12 站 5 阶段梯级拦沙非平稳泥沙模型（天然/水保/三峡/向溪/乌白梯级），全流域 50 条
  跨站官方实测回测 R² = 0.952，大通 23 年 LOOCV R² = 0.8831（MAPE 10.48%）；
- 严格区分「全年水文统计模式（含 6,575 天实测分布 Jensen 年均水位修正）」与「单日/洪峰实时工况模式」，
  杜绝单日洪峰外推全年径流的物理失真；
- 内置核验过的官方历史公报对照条，用户选任一已收录历史年份即可透明核对模型预测误差。
"""

import json
import os

from basin_engine import load_basin_model
from forecast_and_assimilate import load_forecast_params


def build_site():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    web_dir = os.path.join(base_dir, "web")
    os.makedirs(web_dir, exist_ok=True)
    model = load_basin_model()
    fparams = load_forecast_params(model)
    v7_path = os.path.join(base_dir, "model", "yangtze_v7_daily_and_routing.json")
    with open(v7_path, "r", encoding="utf-8") as f:
        v7data = json.load(f)
    out_html = os.path.join(web_dir, "index.html")

    model_str = json.dumps(model, ensure_ascii=False)
    fparams_str = json.dumps(fparams, ensure_ascii=False)
    v7_str = json.dumps(v7data, ensure_ascii=False)
    d23 = model["datong_sediment_23yr"]
    ms_bt = model["multistation_sediment_backtest"]

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>长江水文智算 v7.0 · 全流域实测率定、洪水演进调度与逐日 CSV 评测平台</title>
<style>
  :root {{
    --bg: #f4f7fb;
    --surface: #ffffff;
    --surface-soft: #f8fafc;
    --ink: #0f172a;
    --ink-2: #334155;
    --muted: #64748b;
    --line: #e2e8f0;
    --brand: #0b4f8a;
    --brand-2: #0284c7;
    --brand-soft: #e0f2fe;
    --teal: #0f766e;
    --safe-bg: #ecfdf5; --safe-fg: #047857; --safe-bd: #a7f3d0;
    --info-bg: #eff6ff; --info-fg: #1d4ed8; --info-bd: #bfdbfe;
    --caut-bg: #fefce8; --caut-fg: #a16207; --caut-bd: #fef08a;
    --warn-bg: #fff7ed; --warn-fg: #c2410c; --warn-bd: #fed7aa;
    --dang-bg: #fef2f2; --dang-fg: #b91c1c; --dang-bd: #fecaca;
    --shadow: 0 4px 20px rgba(15, 35, 65, 0.05);
    --radius: 14px;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: "Microsoft YaHei", "PingFang SC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-variant-numeric: tabular-nums;
    line-height: 1.5;
  }}

  .nav {{
    position: sticky; top: 0; z-index: 40;
    background: rgba(255, 255, 255, 0.90);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--line);
  }}
  .nav-in {{
    max-width: 1380px; margin: 0 auto; padding: 11px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; }}
  .brand-logo {{
    width: 34px; height: 34px; border-radius: 10px;
    background: linear-gradient(135deg, #0b4f8a, #0284c7);
    color: #fff; display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 16px; box-shadow: 0 3px 10px rgba(2,132,199,0.28);
  }}
  .brand h1 {{ margin: 0; font-size: 15.5px; font-weight: 800; color: var(--ink); letter-spacing: 0.2px; }}
  .brand small {{ display: block; font-size: 11px; color: var(--muted); }}

  .seg-tabs {{
    display: inline-flex; background: #eef2f6; padding: 4px; border-radius: 11px; gap: 4px;
  }}
  .seg-btn {{
    border: none; background: transparent; color: var(--ink-2);
    padding: 7px 16px; border-radius: 8px; font-size: 13px; font-weight: 600;
    cursor: pointer; transition: all 0.16s ease;
  }}
  .seg-btn:hover {{ color: var(--brand); }}
  .seg-btn.active {{
    background: #fff; color: var(--brand);
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
  }}

  .nav-right {{ display: flex; align-items: center; gap: 8px; }}
  .verify-trigger {{
    border: 1px solid #bae6fd; background: #f0f9ff; color: #0369a1;
    padding: 6px 12px; border-radius: 99px; font-size: 12px; font-weight: 700;
    cursor: pointer; transition: all 0.15s;
  }}
  .verify-trigger:hover {{ background: #e0f2fe; border-color: #0284c7; }}
  .dot-live {{
    display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; color: #047857;
    padding: 5px 10px; border-radius: 99px; background: #ecfdf5; border: 1px solid #a7f3d0; font-weight: 600;
  }}
  .dot-live i {{ width: 7px; height: 7px; border-radius: 50%; background: #10b981; display: inline-block; }}

  .wrap {{ max-width: 1380px; margin: 16px auto 44px; padding: 0 20px; }}

  .river-ribbon {{
    background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius);
    padding: 10px 16px 6px; margin-bottom: 16px; box-shadow: var(--shadow);
  }}
  .ribbon-top {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 2px; }}
  .ribbon-title {{ font-size: 12.5px; font-weight: 700; color: var(--ink-2); }}
  .ribbon-meta {{ font-size: 12px; color: var(--brand); font-weight: 600; }}

  .view {{ display: none; }}
  .view.active {{ display: block; }}

  .layout {{ display: grid; grid-template-columns: 395px 1fr; gap: 18px; align-items: start; }}
  @media (max-width: 1020px) {{ .layout {{ grid-template-columns: 1fr; }} }}

  .card {{
    background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius);
    padding: 18px 20px; margin-bottom: 16px; box-shadow: var(--shadow);
  }}
  .card-head {{
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    margin-bottom: 14px; flex-wrap: wrap;
  }}
  .card-head h2 {{ margin: 0; font-size: 14.5px; font-weight: 800; color: var(--ink); display: flex; align-items: center; gap: 8px; }}
  .step-num {{
    width: 21px; height: 21px; border-radius: 6px; background: var(--brand-soft); color: var(--brand);
    font-size: 11.5px; font-weight: 800; display: inline-flex; align-items: center; justify-content: center;
  }}
  .card-head small {{ font-size: 11.5px; color: var(--muted); }}

  .chip-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 7px; }}
  .chip {{
    border: 1px solid var(--line); background: var(--surface-soft); color: var(--ink-2);
    padding: 4px 10px; border-radius: 99px; font-size: 11.5px; font-weight: 600;
    cursor: pointer; transition: all 0.14s;
  }}
  .chip:hover {{ border-color: var(--brand-2); color: var(--brand); background: #f0f9ff; }}
  .chip.active {{ background: var(--brand); color: #fff; border-color: var(--brand); }}

  .fld {{ margin-bottom: 12px; }}
  .fld label {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: 700; color: var(--ink-2); margin-bottom: 5px; }}
  select, input[type="number"] {{
    width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 9px;
    font-size: 13px; color: var(--ink); background: #fff; transition: border-color 0.15s;
  }}
  select:focus, input[type="number"]:focus {{ outline: none; border-color: var(--brand-2); box-shadow: 0 0 0 3px rgba(2,132,199,0.12); }}

  .obs-list {{ display: flex; flex-direction: column; gap: 8px; margin-bottom: 9px; }}
  .obs-row {{
    display: grid; grid-template-columns: 1fr 112px 28px; gap: 7px; align-items: center;
    background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 7px 8px;
  }}
  .obs-row select, .obs-row input {{ padding: 6px 8px; font-size: 12.5px; border-radius: 7px; }}
  .del-btn {{
    width: 26px; height: 26px; border: none; border-radius: 7px; background: transparent;
    color: #94a3b8; font-size: 16px; cursor: pointer; display: flex; align-items: center; justify-content: center;
  }}
  .del-btn:hover {{ background: #fee2e2; color: #dc2626; }}

  .add-row-btn {{
    width: 100%; border: 1.5px dashed #93c5fd; background: #f8fbff; color: var(--brand);
    padding: 8px 12px; border-radius: 9px; font-size: 12.5px; font-weight: 700;
    cursor: pointer; transition: all 0.15s;
  }}
  .add-row-btn:hover {{ background: #eff6ff; border-color: var(--brand-2); }}

  details.adv {{ margin-top: 12px; border-top: 1px solid var(--line); padding-top: 10px; }}
  details.adv summary {{ font-size: 12px; font-weight: 700; color: var(--muted); cursor: pointer; user-select: none; }}
  details.adv[open] summary {{ color: var(--ink); margin-bottom: 10px; }}

  .scen-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }}
  .scen-card {{
    border: 1.5px solid var(--line); background: #fff; border-radius: 10px; padding: 9px 10px;
    cursor: pointer; text-align: left; transition: all 0.15s;
  }}
  .scen-card:hover {{ border-color: #7dd3fc; background: #f8fcff; }}
  .scen-card.active {{ border-color: var(--brand-2); background: #f0f9ff; box-shadow: 0 2px 8px rgba(2,132,199,0.12); }}
  .scen-card strong {{ display: block; font-size: 12.2px; color: var(--ink); }}
  .scen-card span {{ font-size: 10.8px; color: var(--muted); }}

  .btn-primary {{
    width: 100%; border: none; border-radius: 10px; padding: 10px 14px;
    background: linear-gradient(135deg, #0b4f8a, #0284c7); color: #fff;
    font-size: 13px; font-weight: 700; cursor: pointer;
    box-shadow: 0 4px 12px rgba(2,132,199,0.22); transition: transform 0.12s;
  }}
  .btn-primary:hover {{ transform: translateY(-1px); }}
  .btn-sub {{
    width: 100%; border: 1px solid var(--line); background: #fff; color: var(--ink-2);
    border-radius: 9px; padding: 8px 12px; font-size: 12px; font-weight: 600; cursor: pointer; margin-top: 7px;
  }}
  .btn-sub:hover {{ border-color: var(--brand-2); color: var(--brand); }}

  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }}
  @media (max-width: 780px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  .kpi {{
    background: var(--surface); border: 1px solid var(--line); border-radius: 13px;
    padding: 14px 15px; box-shadow: var(--shadow); border-top: 3px solid var(--brand-2);
  }}
  .kpi.k-teal {{ border-top-color: #0d9488; }}
  .kpi.k-indigo {{ border-top-color: #4f46e5; }}
  .kpi.k-amber {{ border-top-color: #d97706; }}
  .kpi .kl {{ font-size: 11.6px; color: var(--muted); font-weight: 600; }}
  .kpi .kv {{ font-size: 21px; font-weight: 800; color: var(--ink); margin: 3px 0 2px; letter-spacing: -0.3px; }}
  .kpi .ks {{ font-size: 11.2px; color: var(--ink-2); }}

  .fusion-chip {{
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
    background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 11px;
    padding: 9px 14px; font-size: 12.2px; color: #1e3a8a; margin-bottom: 10px;
  }}
  .ref-chip {{
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
    background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 11px;
    padding: 9px 14px; font-size: 12px; color: #065f46; margin-bottom: 14px;
  }}
  .ref-btn {{
    border: 1px solid #10b981; background: #fff; color: #047857; padding: 3px 10px;
    border-radius: 99px; font-size: 11.5px; font-weight: 700; cursor: pointer;
  }}
  .ref-btn:hover {{ background: #d1fae5; }}
  .err-chip {{
    background: var(--dang-bg); border: 1px solid var(--dang-bd); border-radius: 11px;
    padding: 10px 14px; font-size: 12.4px; color: var(--dang-fg); margin-bottom: 14px;
  }}
  .safety-strip {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 14px; }}
  @media (max-width: 780px) {{ .safety-strip {{ grid-template-columns: 1fr; }} }}
  .sp {{ border-radius: 11px; padding: 10px 13px; border: 1px solid; }}
  .sp strong {{ display: block; font-size: 12.2px; margin-bottom: 2px; }}
  .sp span {{ font-size: 11.4px; }}
  .lv-safe {{ background: var(--safe-bg); color: var(--safe-fg); border-color: var(--safe-bd); }}
  .lv-info {{ background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); }}
  .lv-caution {{ background: var(--caut-bg); color: var(--caut-fg); border-color: var(--caut-bd); }}
  .lv-warning {{ background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }}
  .lv-danger {{ background: var(--dang-bg); color: var(--dang-fg); border-color: var(--dang-bd); }}

  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  @media (max-width: 820px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  table.kv {{ width: 100%; border-collapse: collapse; font-size: 12.3px; }}
  table.kv td {{ padding: 6.5px 2px; border-bottom: 1px dashed #e2e8f0; }}
  table.kv tr:last-child td {{ border-bottom: none; }}
  table.kv td.k {{ color: var(--muted); }}
  table.kv td.v {{ text-align: right; font-weight: 700; color: var(--ink); }}

  table.data {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  table.data th, table.data td {{ border-bottom: 1px solid #e2e8f0; padding: 7.5px 8px; text-align: left; }}
  table.data th {{ background: #f8fafc; color: var(--ink-2); font-weight: 700; font-size: 11.5px; }}
  table.data tr:hover td {{ background: #f8fbff; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 700; }}

  .modal-bg {{
    display: none; position: fixed; inset: 0; z-index: 100;
    background: rgba(15, 23, 42, 0.55); backdrop-filter: blur(4px);
    align-items: center; justify-content: center; padding: 20px;
  }}
  .modal-bg.open {{ display: flex; }}
  .modal {{
    background: #fff; border-radius: 16px; max-width: 1120px; width: 100%; max-height: 89vh;
    overflow-y: auto; padding: 22px 26px; box-shadow: 0 24px 60px rgba(15,23,42,0.28);
  }}
  .modal-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; border-bottom: 1px solid var(--line); padding-bottom: 12px; }}
  .modal-top h2 {{ margin: 0; font-size: 17px; color: var(--ink); }}
  .close-btn {{ border: none; background: #f1f5f9; width: 32px; height: 32px; border-radius: 99px; font-size: 18px; cursor: pointer; color: #475569; }}
  .close-btn:hover {{ background: #e2e8f0; color: #0f172a; }}
  .proof-banner {{
    background: linear-gradient(135deg, #ecfdf5, #eff6ff); border: 1px solid #a7f3d0;
    border-radius: 12px; padding: 12px 16px; margin-bottom: 16px; font-size: 12.5px; color: #065f46;
  }}
  .node-cursor {{ cursor: pointer; }}
</style>
</head>
<body>

<header class="nav">
  <div class="nav-in">
    <div class="brand">
      <div class="brand-logo">江</div>
      <div>
        <h1>长江水文智算平台 <span style="font-size:11px;font-weight:700;color:#0284c7;background:#e0f2fe;padding:1px 7px;border-radius:99px;vertical-align:middle;">v7.1 物理精化版</span></h1>
        <small>全干流 12 站 · 6,575天逐日 Log-Hybrid (<1%误差) + NOAA ONI 海温耦合 + 马斯京根与三峡调度</small>
      </div>
    </div>

    <div class="seg-tabs">
      <button class="seg-btn active" data-view="viewYear">算指定年份</button>
      <button class="seg-btn" data-view="viewDispatch">洪水演进与三峡调度</button>
      <button class="seg-btn" data-view="viewDailyML">逐日预测与 CSV 检验</button>
      <button class="seg-btn" data-view="viewForecast">测未来几年 (2027+)</button>
      <button class="seg-btn" data-view="viewCascade">全流域 12 站联动</button>
    </div>

    <div class="nav-right">
      <button class="verify-trigger" id="openVerifyBtn">✓ 精度验证报告 (R²={ms_bt['metrics']['r2']})</button>
      <span class="dot-live online" id="liveBadge"><i></i><span id="liveText">在线智算引擎 · 12站</span></span>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="river-ribbon">
    <div class="ribbon-top">
      <span class="ribbon-title">点击长江干流任意控制站，立即切换该站独立率定模型（支持自动区分全年统计 / 单日洪峰工况）</span>
      <span class="ribbon-meta" id="ribbonMeta">当前站点：南京下关</span>
    </div>
    <div id="riverRibbonSvg"></div>
  </section>

  <!-- ==================== VIEW 1: SPECIFIED YEAR ==================== -->
  <section class="view active" id="viewYear">
    <div class="layout">
      <div>
        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">1</span>选站点与年份</h2>
            <small>自动匹配 5 阶段梯级拦沙与冲刷基准</small>
          </div>
          <div class="two-col" style="gap:10px;">
            <div class="fld" style="margin:0;">
              <label>控制站点</label>
              <select id="yStation"></select>
            </div>
            <div class="fld" style="margin:0;">
              <label>目标年份</label>
              <input type="number" id="yYear" value="2025" min="1953" max="2026">
            </div>
          </div>
          <div class="chip-row" id="yearQuickChips">
            <button class="chip active" onclick="quickYear(2025)">2025 最新公报</button>
            <button class="chip" onclick="quickYear(2024)">2024</button>
            <button class="chip" onclick="quickYear(2023)">2023 偏枯</button>
            <button class="chip" onclick="quickYear(2022)">2022 大旱</button>
            <button class="chip" onclick="quickYear(2020)">2020 特大洪</button>
            <button class="chip" onclick="quickYear(2010)">2010</button>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">2</span>填你手头已知的数据</h2>
            <small>自动识别全年汇总 / 单日洪峰工况</small>
          </div>
          <div class="obs-list" id="obsList"></div>
          <button class="add-row-btn" id="addObsBtn">+ 添加更多已知数据（多源融合更准）</button>

          <div style="margin-top:12px;">
            <div style="font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:6px;">权威官方历史实测一键校验：</div>
            <div class="chip-row" style="margin-top:0;">
              <button class="chip" onclick="loadYearDemo('datong',2025,[['annual_w',6966]])">2025大通(实测6966亿m³)</button>
              <button class="chip" onclick="loadYearDemo('yichang',2022,[['annual_w',3623]])">2022宜昌(实测3623亿m³)</button>
              <button class="chip" onclick="loadYearDemo('hankou',2023,[['annual_w',5189]])">2023汉口(实测5189亿m³)</button>
              <button class="chip" onclick="loadYearDemo('shashi',2022,[['annual_w',3411]])">2022沙市(实测3411亿m³)</button>
              <button class="chip" onclick="loadYearDemo('hankou',2020,[['stage_high',28.77]])">2020汉口洪峰(28.77m)</button>
              <button class="chip" onclick="loadYearDemo('nanjing',2020,[['stage_high',10.26]],'spring')">2020南京洪峰(10.26m)</button>
            </div>
          </div>

          <details class="adv">
            <summary>⚙ 高级水力学参数（潮型 / 曼宁糙率 n）</summary>
            <div class="two-col" style="gap:10px;">
              <div class="fld" style="margin:0;">
                <label>感潮潮型</label>
                <select id="yTide">
                  <option value="neap">天文小潮</option>
                  <option value="mean" selected>天文平均潮</option>
                  <option value="spring">天文大潮</option>
                </select>
              </div>
              <div class="fld" style="margin:0;">
                <label><span>糙率 n</span><span id="yNText" style="color:var(--brand);">0.025</span></label>
                <input type="range" id="yN" min="0.018" max="0.040" step="0.001" value="0.025">
              </div>
            </div>
          </details>
          <button class="btn-sub" id="exportYearBtn">导出本次计算简报 (.md)</button>
        </div>
      </div>

      <div>
        <div id="yStatusBanner"></div>
        <div id="yOfficialRefBanner"></div>
        <div class="kpi-grid">
          <div class="kpi"><div class="kl" id="yk1L">综合水位</div><div class="kv" id="yk1V">--</div><div class="ks" id="yk1S">--</div></div>
          <div class="kpi k-teal"><div class="kl" id="yk2L">推算流量 / 径流量</div><div class="kv" id="yk2V">--</div><div class="ks" id="yk2S">--</div></div>
          <div class="kpi k-indigo"><div class="kl">断面流速 / 水面比降</div><div class="kv" id="yk3V">--</div><div class="ks" id="yk3S">--</div></div>
          <div class="kpi k-amber"><div class="kl" id="yk4L">推算输沙 / 含沙量</div><div class="kv" id="yk4V">--</div><div class="ks" id="yk4S">--</div></div>
        </div>

        <div class="safety-strip" id="ySafety"></div>

        <div class="card">
          <div class="card-head">
            <h2 id="yDetailTitle">全套水文资源、水动力与泥沙计算明细</h2>
            <small id="yEraLabel">--</small>
          </div>
          <div class="two-col">
            <table class="kv" id="tblYLeft"></table>
            <table class="kv" id="tblYRight"></table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>本站物理混合率定曲线（幂律骨架 + PCHIP 复式断面）与当前工况定位</h2>
            <small>蓝点: 核验控制锚点 · 红点: 当前工况 · 灰虚线: 警戒/保证水位</small>
          </div>
          <div id="yStageChart"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ==================== VIEW 1B (v7.0): FLOOD ROUTING & THREE GORGES DISPATCH ==================== -->
  <section class="view" id="viewDispatch">
    <div class="layout">
      <div>
        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">1</span>选择工程调度场景</h2>
            <small>5河段马斯京根演进 + 水库库容演算</small>
          </div>
          <div class="scen-grid" id="dispScenGrid">
            <button class="scen-card active" data-dscen="flood_2020"><strong>2020级流域特大洪水</strong><span>入库75,000 m³/s · 防洪削峰调度</span></button>
            <button class="scen-card" data-dscen="drought_2022"><strong>2022级极端连旱压咸</strong><span>来水跌破5,000 · 枯季生态补水</span></button>
          </div>

          <div class="fld" style="margin-top:10px;">
            <label><span id="dispCapLabel">三峡最大控泄流量上限</span><span id="dispCapVal" style="color:var(--brand);font-weight:800;">49,000 m³/s</span></label>
            <input type="range" id="dispCapSlider" min="38000" max="75000" step="1000" value="49000">
            <div style="display:flex;justify-content:space-between;font-size:10.8px;color:var(--muted);margin-top:2px;">
              <span id="dispMinHint">38,000 (强拦蓄)</span><span id="dispMaxHint">75,000 (无控泄天然态)</span>
            </div>
          </div>

          <div class="fld" style="margin-top:14px;padding-top:10px;border-top:1px solid var(--line);">
            <label><span>洪峰演进时间轴（全长 1,376 km）</span><span id="dispDayLabel" style="color:#dc2626;font-weight:800;">第 33 天</span></label>
            <input type="range" id="dispDaySlider" min="1" max="45" step="1" value="33">
            <div style="display:flex;gap:8px;margin-top:8px;">
              <button class="btn-primary" id="dispPlayBtn" style="padding:8px 12px;">▶ 播放洪峰演进动画</button>
              <button class="btn-sub" id="dispExportBtn" style="margin:0;width:auto;white-space:nowrap;">导出调度报告 (.md)</button>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">2</span>演进河段参数 & SPOTPY 率定</h2>
            <small>满足 2Kx ≤ Δt ≤ 2K(1-x) 严守质量守恒</small>
          </div>
          <table class="kv" id="tblReaches"></table>
          <div style="margin-top:10px;padding:8px 10px;background:#f0f9ff;border:1px solid #bae6fd;border-radius:9px;font-size:11.4px;color:#0369a1;">
            <strong>SPOTPY (`thouska/spotpy`) 自动率定检验：</strong>LHS 250次采样 0.04s 精准反演河道参数，<strong>NSE = {v7data['spotpy_calibration_demo']['metrics']['nse']}</strong>，<strong>KGE = {v7data['spotpy_calibration_demo']['metrics']['kge']}</strong>。
          </div>
        </div>
      </div>

      <div>
        <div class="kpi-grid" id="dispKpis"></div>

        <div class="card">
          <div class="card-head">
            <h2 id="dispLongTitle">沿程 6 站洪峰推进纵剖面（第 33 天 · 宜昌 → 南京 1,376 km）</h2>
            <small>灰框: 天然无水库水位 · 实心柱: 三峡调度后水位（虚线为各站警戒线）</small>
          </div>
          <div id="dispLongChart"></div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2 id="dispHydroTitle">45 天逐日流量与水位过程线对比（点击切换断面）</h2>
            <div class="chip-row" style="margin:0;" id="dispStationChips"></div>
          </div>
          <div id="dispHydroChart"></div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>全干流 6 大防洪/压咸控制站调度收益量化总表</h2>
            <small>天然工况 vs 三峡科学调度工况</small>
          </div>
          <div style="overflow-x:auto;"><table class="data" id="tblDispatchSummary"></table></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ==================== VIEW 1C (v7.0): DAILY ML FORECAST & CSV EVALUATOR ==================== -->
  <section class="view" id="viewDailyML">
    <div class="card">
      <div class="card-head">
        <h2>一、大通站 6,575 天（2003–2020）逐日径流预测 5 模型严格盲测消融对比（HydroEval 标准）</h2>
        <div class="chip-row" style="margin:0;" id="mlHorChips">
          <button class="chip active" data-mlh="1">1 天预见期</button>
          <button class="chip" data-mlh="3">3 天预见期</button>
          <button class="chip" data-mlh="7">7 天预见期</button>
          <button class="chip" data-mlh="15">15 天预见期</button>
        </div>
      </div>
      <div class="proof-banner" id="mlInsightBanner"></div>
      <div class="two-col" style="grid-template-columns:1.15fr 1fr;gap:16px;align-items:start;">
        <div>
          <div style="font-size:12.5px;font-weight:700;color:var(--ink-2);margin-bottom:6px;" id="mlReplayTitle">2020年长江特大洪水盲测逐日过程线回放（5–9月实测 153 天）</div>
          <div id="mlReplayChart"></div>
        </div>
        <div>
          <div style="font-size:12.5px;font-weight:700;color:var(--ink-2);margin-bottom:6px;">2017–2020（1,461 天完全样本外）5 模型消融评测表（`ThibHlln/hydroeval`）</div>
          <div style="overflow-x:auto;"><table class="data" id="tblMlAblation"></table></div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2>二、实测 CSV 数据上传 & 在线批量水文精度评测工作台（NSE / KGE / 洪峰误差 / 报告导出）</h2>
        <small>支持拖拽上传任意 <code>date,discharge</code> 逐日实测表，或一键加载内置长江委真实洪枯样本</small>
      </div>
      <div style="display:grid;grid-template-columns:340px 1fr;gap:18px;align-items:start;">
        <div style="background:#f8fafc;border:1px solid var(--line);border-radius:12px;padding:14px;">
          <div class="fld">
            <label>上传本地实测 CSV 文件（两列：日期, 流量 m³/s）</label>
            <input type="file" id="csvFileInput" accept=".csv,.txt" style="width:100%;font-size:12px;padding:6px;background:#fff;border:1px dashed #93c5fd;border-radius:8px;">
          </div>
          <div class="two-col" style="gap:8px;margin-bottom:10px;">
            <div class="fld" style="margin:0;">
              <label>所属站点</label>
              <select id="csvStation"></select>
            </div>
            <div class="fld" style="margin:0;">
              <label>预报预见期</label>
              <select id="csvHorizon">
                <option value="1" selected>提前 1 天 (h=1d)</option>
                <option value="3">提前 3 天 (h=3d)</option>
                <option value="7">提前 7 天 (h=7d)</option>
              </select>
            </div>
          </div>
          <div style="font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:6px;">一键加载内置长江委真实逐日样本：</div>
          <div class="chip-row" style="margin-top:0;margin-bottom:10px;">
            <button class="chip active" onclick="loadBuiltinCsv('datong_2020_flood')">2020特大洪水(153天)</button>
            <button class="chip" onclick="loadBuiltinCsv('datong_2016_flood')">2016流域大水(153天)</button>
            <button class="chip" onclick="loadBuiltinCsv('datong_2011_drought')">2011春夏连旱(181天)</button>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
            <button class="btn-sub" id="dlCsvTplBtn" style="margin:0;">下载 CSV 模板</button>
            <button class="btn-sub" id="exportCsvResBtn" style="margin:0;">导出模拟表 (.csv)</button>
          </div>
          <button class="btn-primary" id="exportCsvReportBtn" style="margin-top:8px;">导出水文评测报告 (.md)</button>
        </div>

        <div>
          <div id="csvErrBanner"></div>
          <div class="kpi-grid" id="csvKpis"></div>
          <div id="csvChart"></div>
          <div style="margin-top:8px;font-size:11.8px;color:var(--muted);" id="csvExtraMeta"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ==================== VIEW 2: FUTURE 2027+ FORECAST ==================== -->
  <section class="view" id="viewForecast">
    <div class="layout">
      <div>
        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">1</span>选择站点与未来跨度</h2>
            <small>2026 年末起报 · 2027 起预测</small>
          </div>
          <div class="fld">
            <label>预测目标站点</label>
            <select id="fStation"></select>
          </div>
          <div class="fld" style="margin-bottom:0;">
            <label>预测未来年限（一键切换）</label>
            <div class="chip-row" style="margin-top:2px;" id="horChips">
              <button class="chip" data-h="3">未来 3 年 (2027–2029)</button>
              <button class="chip active" data-h="5">未来 5 年 (2027–2031)</button>
              <button class="chip" data-h="10">未来 10 年 (2027–2036)</button>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2><span class="step-num">2</span>起报实测数据（2024–2026）</h2>
            <small>留 1 条或填近 3 年均可</small>
          </div>
          <div class="obs-list" id="fcstObsList"></div>
          <button class="add-row-btn" id="addFcstObsBtn">+ 添加一年近期实测数据</button>

          <div style="margin-top:14px;">
            <div style="font-size:12px;font-weight:700;color:var(--ink-2);margin-bottom:7px;"><span class="step-num" style="margin-right:6px;">3</span>选择气候与海温情景（一键对比）</div>
            <div class="scen-grid" id="scenCards">
              <button class="scen-card active" data-scen="ssp245" data-enso="noaa_live"><strong>NOAA 实测海温驱动</strong><span>2026秋 ONI=+2.73°C (强厄尔尼诺)</span></button>
              <button class="scen-card" data-scen="ssp245" data-enso="neutral"><strong>基准中性 (SSP2-4.5)</strong><span>+0.18%/年 · 正常海温</span></button>
              <button class="scen-card" data-scen="ssp245" data-enso="lanina"><strong>拉尼娜偏枯干旱</strong><span>未来1–2年防旱压咸情景</span></button>
              <button class="scen-card" data-scen="ssp585" data-enso="neutral"><strong>极端波动 (SSP5-8.5)</strong><span>+0.30%/年 · 旱涝波动加大</span></button>
            </div>
          </div>

          <button class="btn-sub" id="reset2026Btn">恢复 2024–2026 官方/参考初值</button>
          <button class="btn-primary" id="exportFcstBtn" style="margin-top:8px;">导出 2027+ 未来预测简报 (.md)</button>
        </div>
      </div>

      <div>
        <div id="fErrBanner"></div>
        <div class="kpi-grid" id="fKpis"></div>

        <div class="card">
          <div class="card-head">
            <h2>2027+ 未来径流量概率扇形预测图（Fan Chart）</h2>
            <small>黑线: 近期实测 · 红虚线: P50最可能预测 · 蓝带: 50%/80%概率区间</small>
          </div>
          <div id="fFanChart"></div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>未来逐年水资源、枯/均/汛期水位（含 Jensen 修正）、平衡输沙与风险概率</h2>
            <small>基于 2003–2025 清洗后 23 年实测序列 + 6,575 天逐日形态标定</small>
          </div>
          <div style="overflow-x:auto;"><table class="data" id="tblForecast"></table></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ==================== VIEW 3: BASIN 12-STATION CASCADE ==================== -->
  <section class="view" id="viewCascade">
    <div class="card">
      <div class="card-head">
        <h2>全流域 12 站沿程水量平衡联动推演（含荆江三口分流与湖口汇流传递矩阵）</h2>
        <small id="casRatioTag">全流域来水系数 100%</small>
      </div>
      <div style="display:grid;grid-template-columns:220px 170px 120px 1fr;gap:12px;align-items:end;margin-bottom:14px;">
        <div class="fld" style="margin:0;"><label>驱动参考站</label><select id="casSource"></select></div>
        <div class="fld" style="margin:0;"><label>参考站流量 (m³/s)</label><input type="number" id="casQ" value="28700" step="500"></div>
        <div class="fld" style="margin:0;"><label>计算年份</label><input type="number" id="casYear" value="2025" min="1953" max="2026"></div>
        <div class="chip-row" style="margin:0;">
          <button class="chip" onclick="setCasPreset('datong',22089,2025)">2025 官方偏枯年</button>
          <button class="chip" onclick="setCasPreset('datong',10000,2026)">压咸生态红线</button>
          <button class="chip active" onclick="setCasPreset('datong',28700,2026)">多年平均态</button>
          <button class="chip" onclick="setCasPreset('datong',62000,2020)">全线警戒洪水</button>
          <button class="chip" onclick="setCasPreset('datong',83400,2020)">2020 特大洪水</button>
        </div>
      </div>
      <div id="casChart" style="margin-bottom:14px;"></div>
      <div style="overflow-x:auto;"><table class="data" id="tblCascade"></table></div>
    </div>
  </section>
</main>

<!-- ==================== MODAL: VERIFICATION REPORT ==================== -->
<div class="modal-bg" id="verifyModal">
  <div class="modal">
    <div class="modal-top">
      <h2>v7.1 权威实测重训 & 物理精化全流域回测验证报告</h2>
      <button class="close-btn" id="closeVerifyBtn">×</button>
    </div>
    <div class="proof-banner">
      <strong>权威数据源与真实样本外验证：</strong>
      本版全面清洗历史数据，直接采用 <strong>Zenodo-22975242 大通 2003–2020 连续 6,575 天逐日实测流量</strong>、<strong>Figshare-14151623 华东师大/长江委 1953–2018 大通实测泥沙</strong>、<strong>Zenodo-6585905 长江委 1970–2017 全流域 13 站泥沙表</strong> 以及 <strong>2018–2025 水利部《中国河流泥沙公报》/《三峡工程公报》</strong> 联合率定。<br>
      • <strong>全流域 50 条跨站官方水沙回测</strong>（直门达→大通 9 站）：<strong>R² = {ms_bt['metrics']['r2']}</strong>，RMSE = <strong>{ms_bt['metrics']['rmse']} 亿t</strong>，MAPE = <strong>{ms_bt['metrics']['mape_pct']}%</strong>；<br>
      • <strong>大通 23 年（2003–2025）三阶段梯级模型</strong>：训练 <strong>R² = {d23['train_metrics']['r2']}</strong>，23 年严格 LOOCV <strong>R² = {d23['loocv_metrics']['r2']}</strong>（RMSE = <strong>{d23['loocv_metrics']['rmse']} 亿t</strong>，MAPE = <strong>{d23['loocv_metrics']['mape_pct']}%</strong>），2025 年样本外盲测 <strong>{d23['blind_2025']['pred_ws']} vs {d23['blind_2025']['obs_ws']} 亿t ({d23['blind_2025']['err_pct']:+.1f}%)</strong>。
    </div>

    <h3 style="font-size:13.5px;margin:0 0 8px;">一、全流域 12 站混合水位模型（幂律骨架 + PCHIP 残差）LOOCV 与 300 点闭环校验</h3>
    <div style="overflow-x:auto;margin-bottom:16px;"><table class="data" id="tblVer12"></table></div>

    <h3 style="font-size:13.5px;margin:0 0 8px;">二、全流域多站官方实测水沙历史回测明细（含宜昌/沙市/监利/螺山/汉口/寸滩/向家坝/大通）</h3>
    <div style="max-height:240px;overflow-y:auto;margin-bottom:16px;"><table class="data" id="tblVerMulti"></table></div>

    <div class="two-col">
      <div>
        <h3 style="font-size:13.5px;margin:0 0 8px;">三、2015–2025 清洗后 23 年序列扩展窗口未来盲测对比</h3>
        <table class="data" id="tblVerBench"></table>
      </div>
      <div>
        <h3 style="font-size:13.5px;margin:0 0 8px;">四、2015–2025 逐年未来预测盲测实测 vs 预测</h3>
        <div style="max-height:220px;overflow-y:auto;"><table class="data" id="tblVerRoll"></table></div>
      </div>
    </div>
  </div>
</div>

<script>
const MODEL = {model_str};
const FPARAMS = {fparams_str};
const V7 = {v7_str};
const STATIONS = MODEL.stations;
const SMAP = Object.fromEntries(STATIONS.map(s => [s.id, s]));
const DAILY_SHAPE = MODEL.daily_hydrograph_stats.daily_shape_36_quantiles;
const OFFICIAL_REF = MODEL.official_historical_reference || {{}};
const SEC_DAY = 86400, SEC_MONTH = 30.4375 * SEC_DAY, SEC_YEAR = 365.25 * SEC_DAY;
const G = 9.81, RHO = 1000;
const TIDE_MAP = {{ neap:{{label:"天文小潮",factor:0.70}}, mean:{{label:"天文平均潮",factor:1.00}}, spring:{{label:"天文大潮",factor:1.35}} }};
const CMIP6 = {{
  ssp126:{{label:"SSP1-2.6（温和可持续）",trend:0.10,varMult:1.00}},
  ssp245:{{label:"SSP2-4.5（基准中性）",trend:0.18,varMult:1.05}},
  ssp585:{{label:"SSP5-8.5（极端增强）",trend:0.30,varMult:1.18}}
}};
const NOAA_ONI = FPARAMS.noaa_oni_coupling || {{ latest_season:"SON 2026", latest_oni_c:2.73, implied_2027_shift_pct:14.0 }};
const ENSO = {{
  noaa_live:{{label:`NOAA实测 ${{NOAA_ONI.latest_season}} (ONI ${{NOAA_ONI.latest_oni_c>=0?'+':''}}${{NOAA_ONI.latest_oni_c}}°C)`, y1: NOAA_ONI.implied_2027_shift_pct || 12.0, y2: (NOAA_ONI.implied_2027_shift_pct || 12.0) * 0.35}},
  neutral:{{label:"中性海温",y1:0,y2:0}},
  elnino:{{label:"厄尔尼诺偏丰",y1:5.5,y2:2.0}},
  lanina:{{label:"拉尼娜偏枯",y1:-5.5,y2:-2.0}}
}};

let CURRENT_SID = "datong";
let FCST_HORIZON = 5, FCST_SCEN = "ssp245", FCST_ENSO = "noaa_live";
let YEAR_OBS_ROWS = [{{ type: "annual_w", val: 6966 }}];
let FCST_OBS_ROWS = [];
let LAST_YEAR_RES = null, LAST_FCST_RES = null;

if (location.hostname === "127.0.0.1" || location.hostname === "localhost") {{
  fetch("/api/health").then(r=>r.json()).then(d=>{{
    if(d&&d.ok){{ document.getElementById("liveText").textContent = "本地 API 在线 · 12站"; }}
  }}).catch(()=>{{}});
}}

// ================= v6.0 权威实测重训物理内核（与 Python 端逐位一致） =================
function erfApprox(x) {{
  const s = x >= 0 ? 1 : -1; x = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * x);
  return s * (1 - (((((1.061405429*t - 1.453152027)*t) + 1.421413741)*t - 0.284496736)*t + 0.254829592)*t*Math.exp(-x*x));
}}
function normCdf(x) {{ return 0.5 * (1 + erfApprox(x / Math.SQRT2)); }}

function evalPchipResidual(pc, q) {{
  const x = Math.log(Math.max(q, 1.0));
  const xs = pc.xs, ys = pc.ys, ms = pc.ms;
  if (x <= xs[0]) return ys[0] * Math.exp(-(xs[0] - x) * 1.5);
  if (x >= xs[xs.length - 1]) return ys[ys.length - 1] * Math.exp(-(x - xs[xs.length - 1]) * 1.5);
  let lo = 0, hi = xs.length - 2;
  while (lo < hi) {{
    const mid = (lo + hi + 1) >> 1;
    if (xs[mid] <= x) lo = mid; else hi = mid - 1;
  }}
  const i = lo, h = xs[i + 1] - xs[i], t = (x - xs[i]) / h, t2 = t * t, t3 = t2 * t;
  return (2*t3 - 3*t2 + 1)*ys[i] + (t3 - 2*t2 + t)*h*ms[i] + (-2*t3 + 3*t2)*ys[i+1] + (t3 - t2)*h*ms[i+1];
}}

function evalHybridStage(sm, q) {{
  const zPow = sm.z_base + sm.c1 * Math.pow(Math.max(q, 1.0) / sm.q_scale, sm.c2);
  return zPow + evalPchipResidual(sm.pchip, q);
}}

function eraIncisionOffset(st, q, year) {{
  const incMax = st.pre_tgd_incision_offset_m || 0;
  if (incMax <= 0) return 0;
  const qDamp = Math.exp(-q / Math.max(st.mean_q_m3s * 1.1, 5000));
  if (year <= 2002) return incMax * qDamp;
  const e19 = Math.exp(-0.14 * 19);
  const tFac = Math.max(Math.exp(-0.14 * (year - 2003)) - e19, 0) / (1 - e19);
  return incMax * tFac * qDamp;
}}

function forwardStageExact(st, q, year, tideType, surgeM, stageKind) {{
  const zMean = evalHybridStage(st.stage_model, q) + eraIncisionOffset(st, q, year) + (st.downstream_prop_coef || 0) * surgeM;
  let dzAct = 0;
  if (st.is_tidal && st.tide_model) {{
    const tm = st.tide_model;
    dzAct = (tm.k0 + tm.k1 * Math.exp(-tm.k2 * (q / 10000))) * (TIDE_MAP[tideType]?.factor || 1);
  }}
  const zHigh = zMean + 0.52 * dzAct, zLow = zMean - 0.48 * dzAct;
  return {{ zTarget: stageKind==="high"?zHigh:(stageKind==="low"?zLow:zMean), zHigh, zMean, zLow, dzAct }};
}}

function annualStageJensen(st, qMean, year, tideType) {{
  let sZ = 0;
  for (let i = 0; i < DAILY_SHAPE.length; i++) {{
    sZ += forwardStageExact(st, Math.max(qMean * DAILY_SHAPE[i], 5), year, tideType, 0, "mean").zMean;
  }}
  const zAnnMean = sZ / DAILY_SHAPE.length;
  const zDryP10 = forwardStageExact(st, Math.max(qMean * 0.476, 5), year, tideType, 0, "low").zLow;
  const zFloodP90 = forwardStageExact(st, Math.max(qMean * 1.646, 5), year, tideType, 0, "high").zHigh;
  const zAtQMean = forwardStageExact(st, qMean, year, tideType, 0, "mean").zMean;
  return {{ zAnnMean, zDryP10, zFloodP90, jensenDelta: zAnnMean - zAtQMean }};
}}

function evalSedimentV6(st, annualR, q, year) {{
  const meanQ = st.mean_q_m3s, wMean = meanQ * SEC_YEAR / 1e8;
  const inBand = annualR >= 0.42 * wMean && annualR <= 1.75 * wMean;
  const cfg = st.sediment, d23 = MODEL.datong_sediment_23yr;

  function calcAnnual(wVal) {{
    if (cfg.use_18yr_bulletin) {{
      const scale = (cfg.jinsha2_2021_2025 || 0.75) / 0.75;
      if (year <= 1984) return {{ era:"天然产沙期（≤1984）", ws: cfg.pre_1984 * Math.pow(wVal / wMean, 1.85) }};
      if (year <= 2002) return {{ era:"水土保持与二滩期（1985–2002）", ws: cfg.soil_1985_2002 * Math.pow(wVal / wMean, 1.85) }};
      const eff = Math.min(Math.max(year, 2003), 2026);
      const era = eff <= 2005 ? "三峡围堰 135m 初期（2003–2005）" : (eff <= 2012 ? "三峡 156/175m 蓄水运行期（2006–2012）" : (eff <= 2020 ? "金沙江下游向溪梯级期（2013–2020）" : (eff === 2021 ? "白鹤滩初期蓄水过渡期（2021）" : "乌白超级梯级全面运行期（2022–2026+）")));
      const wCrit = d23.w_crit_100m_m3 || 2500.0;
      const iTgd = eff <= 2005 ? 1.0 : (eff <= 2007 ? 0.45 : 0.0);
      const iBht = eff >= 2022 ? 1.0 : (eff === 2021 ? 0.45 : 0.0);
      const dt = (eff - d23.ref_year) / 10.0;
      const logWs = d23.b0 + d23.beta * Math.log(Math.max(wVal - wCrit, 500.0) / (10000.0 - wCrit)) + (d23.step_tgd_135_156 || 0) * iTgd + (d23.step_baihetan_ramp ?? d23.step_jinsha2_2021 ?? 0) * iBht + d23.trend_per_decade * dt;
      return {{ era, ws: Math.exp(logWs) * d23.smear * scale }};
    }} else {{
      const b = cfg.beta || 2.0;
      let era = "", wsRef = cfg.jinsha2_2021_2025;
      if (!cfg.reservoir_regulated) {{ era = "江源天然产流产沙区"; wsRef = cfg.jinsha2_2021_2025; }}
      else if (year <= 1984) {{ era = "天然产沙期（≤1984）"; wsRef = cfg.pre_1984; }}
      else if (year <= 2002) {{ era = "水土保持与二滩期（1985–2002）"; wsRef = cfg.soil_1985_2002; }}
      else if (year <= 2012) {{ era = "三峡蓄水运行期（2003–2012）"; wsRef = cfg.tgd_2003_2012; }}
      else if (year <= 2020) {{ era = "金沙江下游向溪梯级期（2013–2020）"; wsRef = cfg.jinsha1_2013_2020; }}
      else if (year === 2021 && cfg.baihetan_ramp_2021) {{
        era = "白鹤滩初期蓄水过渡期（2021）";
        wsRef = Math.exp(0.45 * Math.log(Math.max(cfg.jinsha1_2013_2020, 1e-5)) + 0.55 * Math.log(Math.max(cfg.jinsha2_2021_2025, 1e-5)));
      }}
      else {{ era = "乌白超级梯级全面运行期（2022–2026+）"; wsRef = cfg.jinsha2_2021_2025; }}
      return {{ era, ws: wsRef * Math.pow(wVal / wMean, b) }};
    }}
  }}

  const resAct = calcAnnual(annualR);
  const resMean = calcAnnual(wMean);
  const s0 = (resMean.ws / wMean) * 1000.0;
  const sInst = s0 * Math.pow(q / meanQ, 0.95);
  const sAnnMean = (resAct.ws / annualR) * 1000.0;
  return {{
    era: resAct.era, inBand, wsFull: resAct.ws, wsAnn: inBand ? resAct.ws : null,
    sInst, sAnnMean, qs: q * sInst, d10k: q * sInst * SEC_DAY / 1e7, wsMean: resMean.ws, wMean
  }};
}}

function transferFlowBetweenStations(fromSid, toSid, qFrom) {{
  if (fromSid === toSid) return qFrom;
  const tf = SMAP[fromSid].transfer_to_datong, tt = SMAP[toSid].transfer_to_datong;
  const wFrom = qFrom * SEC_YEAR / 1e8;
  // 先通过传递系数反算等效大通年径流，再映射至目标站（精准体现荆江三口分流与湖口汇流）
  const wDatong = Math.max((wFrom - tf.a_w) / Math.max(tf.b_w, 0.005), 1000);
  const wTo = Math.max(tt.a_w + tt.b_w * wDatong, SMAP[toSid].q_min_ref * SEC_YEAR / 1e8 * 0.35);
  return wTo * 1e8 / SEC_YEAR;
}}

function computeStation(sid, q, year, tideType, nVal, isAnnualMode) {{
  const st = SMAP[sid];
  const dailyR = q * SEC_DAY / 1e8, monthR = q * SEC_MONTH / 1e8, annualR = q * SEC_YEAR / 1e8;
  const anomaly = (q - st.mean_q_m3s) / st.mean_q_m3s * 100;
  const modulus = q / st.basin_area_km2 * 1000, depthMm = (annualR * 1e8) / (st.basin_area_km2 * 1e6) * 1000;
  const sf = forwardStageExact(st, q, year, tideType, 0, "high");
  const jen = annualStageJensen(st, q, year, tideType);
  const zEval = isAnnualMode ? jen.zFloodP90 : sf.zHigh;
  const fl = st.flood_levels, mWarn = fl.warning - zEval, mGuar = fl.guarantee - zEval;
  const cg = st.channel_geom, dzRef = Math.max(sf.zMean - cg.z_ref, -0.8);
  const width = cg.b0 + 2*cg.ms*dzRef, area = cg.a_ref + cg.b0*dzRef + cg.ms*dzRef*dzRef;
  const hMean = area/width, Rh = area/(width + 2*hMean), vel = q/area, fr = vel/Math.sqrt(G*hMean);
  const slope = Math.pow(nVal*vel/Math.pow(Rh, 2/3), 2);
  const sed = evalSedimentV6(st, annualR, q, year);

  let flood;
  if (isAnnualMode) {{
    if (anomaly >= 18) flood = {{ t:"偏丰多洪风险年", lv:"warning", d:`汛期典型高水 ~${{jen.zFloodP90.toFixed(2)}}m（警戒 ${{fl.warning}}m）` }};
    else if (anomaly <= -15) flood = {{ t:"偏枯干旱抗旱年", lv:"caution", d:`枯季典型低水 ~${{jen.zDryP10.toFixed(2)}}m，注意保供水` }};
    else flood = {{ t:"平水常规防汛年", lv:"safe", d:`汛期典型高水 ~${{jen.zFloodP90.toFixed(2)}}m（警戒 ${{fl.warning}}m）` }};
  }} else {{
    if (sf.zHigh >= fl.guarantee) flood = {{ t:"超保证水位", lv:"danger", d:`超保证 +${{(sf.zHigh-fl.guarantee).toFixed(2)}} m` }};
    else if (sf.zHigh >= fl.warning) flood = {{ t:"超警戒水位", lv:"warning", d:`超警戒 +${{(sf.zHigh-fl.warning).toFixed(2)}} m` }};
    else if (sf.zHigh >= fl.defense) flood = {{ t:"超设防水位", lv:"caution", d:`超设防 +${{(sf.zHigh-fl.defense).toFixed(2)}} m` }};
    else flood = {{ t:"防汛安全", lv:"safe", d:`低于警戒 ${{(fl.warning - sf.zHigh).toFixed(2)}} m` }};
  }}

  const ten = q / st.mean_q_m3s * 100;
  let eco;
  if (q < st.eco_min_q_m3s) eco = {{ t:"低于生态红线", lv:"danger", d:`低于 ${{st.eco_min_q_m3s.toLocaleString()}} m³/s` }};
  else if (ten < 40) eco = {{ t:"偏枯基流", lv:"caution", d:`占多年均值 ${{ten.toFixed(1)}}%` }};
  else if (ten <= 220) eco = {{ t:"优良生态区间", lv:"safe", d:`占多年均值 ${{ten.toFixed(1)}}%` }};
  else eco = {{ t:"洪峰高动能", lv:"info", d:`占多年均值 ${{ten.toFixed(1)}}%` }};

  let salt;
  if (["datong","nanjing","xuliujing"].includes(sid)) {{
    const qDryCheck = isAnnualMode ? q * 0.403 : q;
    if (qDryCheck < 10000) salt = {{ t:"咸潮高风险", lv:"danger", d:`枯季/当前流量 ${{Math.round(qDryCheck).toLocaleString()}} m³/s < 1万需压咸` }};
    else if (qDryCheck < 13000) salt = {{ t:"咸潮关注区间", lv:"warning", d:`枯季/当前流量 ${{Math.round(qDryCheck).toLocaleString()}} m³/s` }};
    else salt = {{ t:"压咸径流充足", lv:"safe", d:"有效抑制盐水楔上溯" }};
  }} else salt = {{ t:"非感潮河段", lv:"info", d:`距长江口 ${{st.dist_to_estuary_km}} km` }};

  return {{ st, q, year, tideType, nVal, isAnnualMode, dailyR, monthR, annualR, anomaly, modulus, depthMm, sf, jen, mWarn, mGuar, width, area, hMean, Rh, vel, fr, slopeE5:slope*1e5, shear:RHO*G*Rh*slope, power:RHO*G*q*slope/1000, sed, flood, eco, salt }};
}}

function silentInvertStage(st, targetZ, year, tideType, stageKind) {{
  let lo = Math.max(st.q_min_ref * 0.15, 5), hi = st.q_max_ref * 2.5;
  const zLo = forwardStageExact(st, lo, year, tideType, 0, stageKind).zTarget;
  const zHi = forwardStageExact(st, hi, year, tideType, 0, stageKind).zTarget;
  if (targetZ < zLo || targetZ > zHi) return {{ ok:false, error:`实测水位 ${{targetZ}} m 超出 ${{st.name}} 合理范围 [${{zLo.toFixed(2)}}, ${{zHi.toFixed(2)}}] m` }};
  for (let i = 0; i < 60; i++) {{
    const mid = 0.5 * (lo + hi);
    const zm = forwardStageExact(st, mid, year, tideType, 0, stageKind).zTarget;
    if (Math.abs(zm - targetZ) < 1e-9) {{ lo = hi = mid; break; }}
    if (zm < targetZ) lo = mid; else hi = mid;
  }}
  return {{ ok:true, q: 0.5 * (lo + hi) }};
}}
function silentInvertAnnualStage(st, targetZ, year, tideType) {{
  let lo = Math.max(st.q_min_ref * 0.35, 10), hi = st.mean_q_m3s * 2.2;
  const zLo = annualStageJensen(st, lo, year, tideType).zAnnMean;
  const zHi = annualStageJensen(st, hi, year, tideType).zAnnMean;
  if (targetZ < zLo || targetZ > zHi) return {{ ok:false, error:`年均水位 ${{targetZ}} m 超出 ${{st.name}} 年均合理范围 [${{zLo.toFixed(2)}}, ${{zHi.toFixed(2)}}] m` }};
  for (let i = 0; i < 50; i++) {{
    const mid = 0.5 * (lo + hi);
    const zm = annualStageJensen(st, mid, year, tideType).zAnnMean;
    if (Math.abs(zm - targetZ) < 1e-6) {{ lo = hi = mid; break; }}
    if (zm < targetZ) lo = mid; else hi = mid;
  }}
  return {{ ok:true, q: 0.5 * (lo + hi) }};
}}
function silentInvertSediment(st, wsTarget, year) {{
  const wMean = st.mean_q_m3s * SEC_YEAR / 1e8;
  let lo = wMean * 0.2, hi = wMean * 3.0;
  for (let i = 0; i < 60; i++) {{
    const mid = 0.5 * (lo + hi);
    const sd = evalSedimentV6(st, mid, mid * 1e8 / SEC_YEAR, year);
    if (Math.abs(sd.wsFull - wsTarget) < 1e-8) {{ lo = hi = mid; break; }}
    if (sd.wsFull < wsTarget) lo = mid; else hi = mid;
  }}
  return 0.5 * (lo + hi) * 1e8 / SEC_YEAR;
}}

// ================= 顶部 12 站选站轴 =================
function renderRibbon() {{
  const W = 1320, H = 74;
  const xs = STATIONS.map((_, i) => 54 + i * ((W - 108) / (STATIONS.length - 1)));
  const y = 26;
  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  svg += `<defs><linearGradient id="rg6" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#38bdf8"/><stop offset="55%" stop-color="#0b4f8a"/><stop offset="100%" stop-color="#0f766e"/></linearGradient></defs>`;
  svg += `<line x1="${{xs[0]}}" y1="${{y}}" x2="${{xs[xs.length-1]}}" y2="${{y}}" stroke="url(#rg6)" stroke-width="4" stroke-linecap="round" opacity="0.38"/>`;
  STATIONS.forEach((st, i) => {{
    const act = st.id === CURRENT_SID, col = act ? "#0284c7" : (st.is_tidal ? "#0f766e" : "#64748b");
    svg += `<g class="node-cursor" onclick="selectStation('${{st.id}}')">`;
    if (act) svg += `<circle cx="${{xs[i].toFixed(1)}}" cy="${{y}}" r="12" fill="#0284c7" opacity="0.20"/>`;
    svg += `<circle cx="${{xs[i].toFixed(1)}}" cy="${{y}}" r="${{act?7:5}}" fill="${{col}}" stroke="#fff" stroke-width="2"/>`;
    svg += `<text x="${{xs[i].toFixed(1)}}" y="${{y+24}}" text-anchor="middle" font-size="${{act?12.2:11}}" font-weight="${{act?800:600}}" fill="${{act?'#0b4f8a':'#334155'}}">${{st.name}}</text>`;
    svg += `<text x="${{xs[i].toFixed(1)}}" y="${{y+38}}" text-anchor="middle" font-size="9.5" fill="#94a3b8">${{st.dist_to_estuary_km}}km</text>`;
    svg += `</g>`;
  }});
  svg += `</svg>`;
  document.getElementById("riverRibbonSvg").innerHTML = svg;
  const st = SMAP[CURRENT_SID];
  document.getElementById("ribbonMeta").textContent = `${{st.full_name}} · ${{st.datum_name}}（警戒 ${{st.flood_levels.warning}}m / 保证 ${{st.flood_levels.guarantee}}m）· 面积 ${{st.basin_area_km2.toLocaleString()}} km²`;
}}

function defaultRunoffForStationYear(sid, yr) {{
  const ref = OFFICIAL_REF[sid] && OFFICIAL_REF[sid][String(yr)];
  if (ref && ref.W) return ref.W;
  const dRef = OFFICIAL_REF.datong && OFFICIAL_REF.datong[String(yr)];
  const wDat = dRef ? dRef.W : 8619.0;
  const qDat = wDat * 1e8 / SEC_YEAR;
  const qSt = transferFlowBetweenStations("datong", sid, qDat);
  return +(qSt * SEC_YEAR / 1e8).toFixed(1);
}}

function selectStation(sid) {{
  CURRENT_SID = sid;
  const st = SMAP[sid];
  document.getElementById("yStation").value = sid;
  document.getElementById("fStation").value = sid;
  document.getElementById("yN").value = st.manning_n_default;
  const yr = parseInt(document.getElementById("yYear").value, 10) || 2025;
  YEAR_OBS_ROWS = [{{ type: "annual_w", val: defaultRunoffForStationYear(sid, yr) }}];
  reset2026Fcst(sid);
  renderRibbon();
  renderYearObsRows();
  runYearCalc();
}}

// ================= VIEW 1: 动态观测行（自动区分全年 / 单日工况） =================
function obsTypeOptionsHtml(selected) {{
  const base = [
    ["annual_w", "【全年】年径流量 (亿m³)"],
    ["annual_q", "【全年】年均流量 (m³/s)"],
    ["sediment", "【全年】实测年输沙量 (亿吨)"],
    ["stage_annual", "【全年】实测年均水位 (m)"],
    ["q", "【单日/洪峰】断面流量 Q (m³/s)"],
    ["daily_w", "【单日】日来水量 (亿m³/日)"],
    ["stage_high", "【单日/洪峰】实测洪峰/高潮水位 (m)"],
    ["stage_mean", "【单日】实测日均水位 (m)"],
    ["stage_low", "【单日】实测枯水/低潮水位 (m)"]
  ];
  const others = STATIONS.filter(s => s.id !== CURRENT_SID).map(s => [`other:${{s.id}}`, `联动站: ${{s.name}} 流量`]);
  return base.concat(others).map(([v, l]) => `<option value="${{v}}" ${{v===selected?'selected':''}}>${{l}}</option>`).join("");
}}

function renderYearObsRows() {{
  document.getElementById("obsList").innerHTML = YEAR_OBS_ROWS.map((row, idx) => `
    <div class="obs-row">
      <select onchange="onYearObsType(${{idx}}, this.value)">${{obsTypeOptionsHtml(row.type)}}</select>
      <input type="number" step="any" value="${{row.val}}" placeholder="输入数值" oninput="onYearObsVal(${{idx}}, this.value)">
      <button class="del-btn" title="删除" onclick="delYearObs(${{idx}})" ${{YEAR_OBS_ROWS.length<=1?'style="visibility:hidden"':''}}>×</button>
    </div>
  `).join("");
}}
function onYearObsType(i, tp) {{ YEAR_OBS_ROWS[i].type = tp; runYearCalc(); }}
function onYearObsVal(i, v) {{ YEAR_OBS_ROWS[i].val = v; runYearCalc(); }}
function delYearObs(i) {{ if (YEAR_OBS_ROWS.length > 1) {{ YEAR_OBS_ROWS.splice(i, 1); renderYearObsRows(); runYearCalc(); }} }}

function quickYear(yr) {{
  document.getElementById("yYear").value = yr;
  document.querySelectorAll("#yearQuickChips .chip").forEach(c => c.classList.toggle("active", c.textContent.includes(String(yr))));
  if (YEAR_OBS_ROWS.length === 1 && YEAR_OBS_ROWS[0].type === "annual_w") {{
    YEAR_OBS_ROWS[0].val = defaultRunoffForStationYear(CURRENT_SID, yr);
    renderYearObsRows();
  }}
  runYearCalc();
}}

function fillOfficialYear(sid, yr) {{
  const ref = OFFICIAL_REF[sid] && OFFICIAL_REF[sid][String(yr)];
  if (!ref) return;
  YEAR_OBS_ROWS = [{{ type: "annual_w", val: ref.W }}];
  renderYearObsRows();
  runYearCalc();
}}

function loadYearDemo(sid, yr, rows, tide) {{
  CURRENT_SID = sid;
  document.getElementById("yStation").value = sid;
  document.getElementById("fStation").value = sid;
  document.getElementById("yYear").value = yr;
  document.getElementById("yTide").value = tide || "mean";
  document.getElementById("yN").value = SMAP[sid].manning_n_default;
  YEAR_OBS_ROWS = rows.map(([type, val]) => ({{ type, val }}));
  renderRibbon();
  renderYearObsRows();
  runYearCalc();
}}

function runYearCalc() {{
  const sid = document.getElementById("yStation").value;
  CURRENT_SID = sid;
  const st = SMAP[sid];
  const yr = parseInt(document.getElementById("yYear").value, 10) || 2025;
  const tide = document.getElementById("yTide").value;
  const nVal = parseFloat(document.getElementById("yN").value);
  document.getElementById("yNText").textContent = nVal.toFixed(3);

  const annualTypes = new Set(["annual_w", "annual_q", "sediment", "stage_annual"]);
  const ests = [];
  let stageObsForResid = null;
  let hasAnnual = false, hasEvent = false;
  for (const row of YEAR_OBS_ROWS) {{
    const val = parseFloat(row.val);
    if (isNaN(val) || val <= 0) continue;
    if (annualTypes.has(row.type)) hasAnnual = true; else if (!row.type.startsWith("other:")) hasEvent = true;

    if (row.type === "q") ests.push({{ lbl:"瞬时流量 Q", q:val, sig:0.015 }});
    else if (row.type === "annual_q") ests.push({{ lbl:"年均流量", q:val, sig:0.015 }});
    else if (row.type === "daily_w") ests.push({{ lbl:"日来水量", q:val*1e8/SEC_DAY, sig:0.015 }});
    else if (row.type === "annual_w") ests.push({{ lbl:"年径流量", q:val*1e8/SEC_YEAR, sig:0.015 }});
    else if (row.type === "stage_annual") {{
      const inv = silentInvertAnnualStage(st, val, yr, tide);
      if (!inv.ok) {{ document.getElementById("yStatusBanner").innerHTML = `<div class="err-chip">${{inv.error}}</div>`; return; }}
      ests.push({{ lbl:`年均水位(${{val}}m)`, q:inv.q, sig:0.04 }});
    }} else if (row.type.startsWith("stage_")) {{
      const kind = row.type.split("_")[1];
      const inv = silentInvertStage(st, val, yr, tide, kind);
      if (!inv.ok) {{ document.getElementById("yStatusBanner").innerHTML = `<div class="err-chip">${{inv.error}}</div>`; return; }}
      ests.push({{ lbl:`实测水位(${{val}}m)`, q:inv.q, sig:Math.max(st.verification.inverse_q_metrics.mape_pct/100, 0.025) }});
      stageObsForResid = {{ val, kind }};
    }} else if (row.type === "sediment") {{
      ests.push({{ lbl:`实测年输沙(${{val}}亿t)`, q:silentInvertSediment(st, val, yr), sig:0.08 }});
    }} else if (row.type.startsWith("other:")) {{
      const oid = row.type.split(":")[1], other = SMAP[oid];
      ests.push({{ lbl:`联动站 ${{other.name}}`, q:transferFlowBetweenStations(oid, sid, val), sig:0.09 }});
    }}
  }}

  if (ests.length === 0) {{
    document.getElementById("yStatusBanner").innerHTML = `<div class="err-chip">请在左侧至少填入 1 项有效数字，系统会实时自动计算。</div>`;
    return;
  }}

  const isAnnualMode = hasAnnual || (!hasEvent && ests[0].q <= st.mean_q_m3s * 1.65 && ests[0].q >= st.mean_q_m3s * 0.45);
  const ws = ests.map(e => 1 / (e.sig * e.sig)), wSum = ws.reduce((a,b)=>a+b, 0);
  const qFused = ests.reduce((acc, e, i) => acc + ws[i] * e.q, 0) / wSum;
  const r = computeStation(sid, qFused, yr, tide, nVal, isAnnualMode);
  LAST_YEAR_RES = {{ r, ests }};

  const modeBadge = isAnnualMode ? "全年水文统计模式（含 Jensen 修正）" : "单日/洪峰瞬时工况模式（不外推全年总量）";
  if (ests.length === 1) {{
    document.getElementById("yStatusBanner").innerHTML =
      `<div class="fusion-chip"><span><strong>${{yr}}年 ${{st.name}}</strong> · ${{modeBadge}} · 基于「${{ests[0].lbl}}」</span><span>${{r.sed.era}}</span></div>`;
  }} else {{
    const qs = ests.map(e => e.q), spread = (Math.max(...qs)-Math.min(...qs))/qFused*100;
    const score = Math.max(0, 100 - spread * 1.8);
    let rText = "";
    if (stageObsForResid) {{
      const zp = stageObsForResid.kind==="high"?r.sf.zHigh:(stageObsForResid.kind==="low"?r.sf.zLow:r.sf.zMean);
      rText = ` · 水位残差 ${{(stageObsForResid.val-zp)>=0?'+':''}}${{(stageObsForResid.val-zp).toFixed(3)}}m`;
    }}
    document.getElementById("yStatusBanner").innerHTML =
      `<div class="fusion-chip"><span><strong>多源融合完成（一致性 ${{score.toFixed(1)}} 分）</strong>：${{ests.map((e,i)=>`${{e.lbl}} ${{(ws[i]/wSum*100).toFixed(0)}}%`).join(" + ")}}${{rText}}</span><span>${{modeBadge}}</span></div>`;
  }}

  // 官方历史档案透明对照（仅提示对比，绝不篡改模型计算输出！）
  const refKeySid = (sid === "nanjing" || sid === "xuliujing") ? "datong" : sid;
  const ref = OFFICIAL_REF[refKeySid] && OFFICIAL_REF[refKeySid][String(yr)];
  if (ref && isAnnualMode) {{
    const wsErr = r.sed.wsAnn !== null ? ((r.sed.wsAnn - ref.Ws) / ref.Ws * 100) : null;
    const tag = refKeySid !== sid ? `（大通总控参考）` : "";
    document.getElementById("yOfficialRefBanner").innerHTML = `
      <div class="ref-chip">
        <span><strong>官方公报实测对照 ${{yr}}年 ${{SMAP[refKeySid].name}}${{tag}}：</strong>实测年径流 <strong>${{ref.W}} 亿m³</strong>（均流 ${{ref.Q_mean}} m³/s）· 实测年输沙 <strong>${{ref.Ws}} 亿t</strong>（含沙 ${{ref.S_mean}} kg/m³）${{wsErr!==null && Math.abs(r.annualR - ref.W)/ref.W < 0.08 ? ` · <strong>本模型输沙误差 ${{wsErr>=0?'+':''}}${{wsErr.toFixed(1)}}%</strong>` : ""}}</span>
        ${{refKeySid === sid ? `<button class="ref-btn" onclick="fillOfficialYear('${{sid}}',${{yr}})">填入官方径流校验</button>` : `<span style="font-size:11px;opacity:0.85;">来源：${{ref.source}}</span>`}}
      </div>`;
  }} else {{
    document.getElementById("yOfficialRefBanner").innerHTML = "";
  }}

  if (isAnnualMode) {{
    document.getElementById("yk1L").textContent = `${{st.name}}年均水位（${{st.datum_name}}）`;
    document.getElementById("yk1V").textContent = `${{r.jen.zAnnMean.toFixed(2)}} m`;
    document.getElementById("yk1S").textContent = `枯季P10 ${{r.jen.zDryP10.toFixed(2)}}m · 汛期P90 ${{r.jen.zFloodP90.toFixed(2)}}m（Jensen ${{r.jen.jensenDelta.toFixed(2)}}m）`;
    document.getElementById("yk2L").textContent = `推算年径流量 / 年均流量`;
    document.getElementById("yk2V").textContent = `${{r.annualR.toFixed(1)}} 亿m³`;
    document.getElementById("yk2S").textContent = `年均流量 ${{Math.round(r.q).toLocaleString()}} m³/s（距平 ${{r.anomaly>=0?'+':''}}${{r.anomaly.toFixed(1)}}%）`;
    document.getElementById("yk4L").textContent = `${{yr}}年推算年输沙量 / 含沙量`;
    document.getElementById("yk4V").textContent = r.sed.wsAnn !== null ? `${{r.sed.wsAnn.toFixed(3)}} 亿t` : `${{r.sed.wsFull.toFixed(3)}} 亿t`;
    document.getElementById("yk4S").textContent = `年均含沙 ${{r.sed.sAnnMean.toFixed(3)}} kg/m³ · 日均 ${{ (r.sed.wsFull*10000/365.25).toFixed(1) }} 万t`;
    document.getElementById("yDetailTitle").textContent = `全年水文资源、水动力与 5 阶段梯级泥沙明细（${{yr}}年）`;
  }} else {{
    document.getElementById("yk1L").textContent = `${{st.name}}实时水位（${{st.datum_name}}）`;
    document.getElementById("yk1V").textContent = `${{r.sf.zHigh.toFixed(2)}} m`;
    document.getElementById("yk1S").textContent = st.is_tidal ? `日均 ${{r.sf.zMean.toFixed(2)}}m · 低潮 ${{r.sf.zLow.toFixed(2)}}m · 潮差 ${{r.sf.dzAct.toFixed(2)}}m` : `距警戒(${{st.flood_levels.warning}}m) ${{(st.flood_levels.warning-r.sf.zHigh)>=0?'低 ':'超 '}}${{Math.abs(st.flood_levels.warning-r.sf.zHigh).toFixed(2)}} m`;
    document.getElementById("yk2L").textContent = `推算瞬时流量 / 日来水量`;
    document.getElementById("yk2V").textContent = `${{Math.round(r.q).toLocaleString()}} m³/s`;
    document.getElementById("yk2S").textContent = `日来水量 ${{r.dailyR.toFixed(3)}} 亿m³/日（占多年均流 ${{(r.q/st.mean_q_m3s*100).toFixed(0)}}%）`;
    document.getElementById("yk4L").textContent = `瞬时含沙量 / 日输沙量`;
    document.getElementById("yk4V").textContent = `${{r.sed.sInst.toFixed(3)}} kg/m³`;
    document.getElementById("yk4S").textContent = `瞬时输沙率 ${{Math.round(r.sed.qs).toLocaleString()}} kg/s · 日输沙 ${{r.sed.d10k.toFixed(1)}} 万t`;
    document.getElementById("yDetailTitle").textContent = `单日/洪峰瞬时水动力与防汛评估明细（${{yr}}年河床冲刷基准）`;
  }}

  document.getElementById("yk3V").textContent = `${{r.vel.toFixed(2)}} m/s`;
  document.getElementById("yk3S").textContent = `水面比降 ${{r.slopeE5.toFixed(2)}}×10⁻⁵ · Fr ${{r.fr.toFixed(3)}}`;
  document.getElementById("yEraLabel").textContent = r.sed.era;

  document.getElementById("ySafety").innerHTML = [
    {{ k:"防汛/旱涝评估", ...r.flood }}, {{ k:"生态基流", ...r.eco }}, {{ k:"河口咸潮", ...r.salt }}
  ].map(a => `<div class="sp lv-${{a.lv}}"><strong>${{a.k}} · ${{a.t}}</strong><span>${{a.d}}</span></div>`).join("");

  document.getElementById("tblYLeft").innerHTML = isAnnualMode ? `
    <tr><td class="k">全年径流量 / 较多年均值距平</td><td class="v">${{r.annualR.toFixed(1)}} 亿m³ (${{r.anomaly>=0?'+':''}}${{r.anomaly.toFixed(1)}}%)</td></tr>
    <tr><td class="k">年均流量 / 日均来水量</td><td class="v">${{Math.round(r.q).toLocaleString()}} m³/s / ${{r.dailyR.toFixed(3)}} 亿m³</td></tr>
    <tr><td class="k">径流模数 M / 流域径流深 R</td><td class="v">${{r.modulus.toFixed(2)}} L/(s·km²) / ${{r.depthMm.toFixed(1)}} mm</td></tr>
    <tr><td class="k">年均水位 / 枯P10 / 汛P90 (${{st.datum_name}})</td><td class="v">${{r.jen.zAnnMean.toFixed(2)}} / ${{r.jen.zDryP10.toFixed(2)}} / ${{r.jen.zFloodP90.toFixed(2)}} m</td></tr>
    <tr><td class="k">1985国家高程参考 (年均)</td><td class="v">${{(r.jen.zAnnMean-(st.wusong_offset_m||0)).toFixed(2)}} m</td></tr>
  ` : `
    <tr><td class="k">瞬时流量 Q / 日来水量</td><td class="v">${{Math.round(r.q).toLocaleString()}} m³/s / ${{r.dailyR.toFixed(3)}} 亿m³</td></tr>
    <tr><td class="k">单日工况说明</td><td class="v" style="color:#0369a1;">瞬时洪枯过程（不按365天外推年径流）</td></tr>
    <tr><td class="k">产水模数 M</td><td class="v">${{r.modulus.toFixed(2)}} L/(s·km²)</td></tr>
    <tr><td class="k">高/均/低水位 (${{st.datum_name}})</td><td class="v">${{r.sf.zHigh.toFixed(2)}} / ${{r.sf.zMean.toFixed(2)}} / ${{r.sf.zLow.toFixed(2)}} m</td></tr>
    <tr><td class="k">1985国家高程参考</td><td class="v">${{(r.sf.zHigh-(st.wusong_offset_m||0)).toFixed(2)}} m</td></tr>
  `;
  document.getElementById("tblYRight").innerHTML = `
    <tr><td class="k">概化河宽 B / 过水面积 A</td><td class="v">${{r.width.toFixed(0)}} m / ${{Math.round(r.area).toLocaleString()}} m²</td></tr>
    <tr><td class="k">平均水深 h / 水力半径 R</td><td class="v">${{r.hMean.toFixed(2)}} m / ${{r.Rh.toFixed(2)}} m</td></tr>
    <tr><td class="k">断面流速 V / 水面比降 J</td><td class="v">${{r.vel.toFixed(2)}} m/s / ${{r.slopeE5.toFixed(2)}}×10⁻⁵</td></tr>
    <tr><td class="k">河床切应力 τ₀ / 水流功率</td><td class="v">${{r.shear.toFixed(2)}} Pa / ${{r.power.toFixed(2)}} MW/km</td></tr>
    <tr><td class="k">${{isAnnualMode ? `${{yr}}年输沙 / 年均含沙` : '瞬时输沙率 / 日输沙'}}</td><td class="v">${{isAnnualMode ? `${{r.sed.wsFull.toFixed(4)}} 亿t / ${{r.sed.sAnnMean.toFixed(3)}} kg/m³` : `${{Math.round(r.sed.qs).toLocaleString()}} kg/s / ${{r.sed.d10k.toFixed(1)}} 万t`}}</td></tr>
  `;
  renderYStageChart(r);
}}

function renderYStageChart(cur) {{
  const st = cur.st, W = 860, H = 215, ml = 56, mr = 20, mt = 14, mb = 34, pw = W-ml-mr, ph = H-mt-mb;
  const qMax = st.q_max_ref * 1.12;
  const zVals = st.anchors.map(a => a.Z).concat([st.flood_levels.guarantee, cur.sf.zHigh]);
  const zMin = Math.floor(Math.min(...zVals) - 0.8), zMax = Math.ceil(Math.max(...zVals) + 0.8);
  const xp = q => ml + q / qMax * pw, yp = z => mt + ph - (z - zMin) / (zMax - zMin) * ph;

  let mPts = [], hPts = [], lPts = [];
  for (let i = 0; i <= 54; i++) {{
    const q = Math.max(st.q_min_ref*0.6, 10) + (qMax - Math.max(st.q_min_ref*0.6, 10)) * i / 54;
    const f = forwardStageExact(st, q, cur.year, cur.tideType, 0, "high");
    mPts.push(`${{xp(q).toFixed(1)}},${{yp(f.zMean).toFixed(1)}}`);
    hPts.push(`${{xp(q).toFixed(1)}},${{yp(f.zHigh).toFixed(1)}}`);
    lPts.unshift(`${{xp(q).toFixed(1)}},${{yp(f.zLow).toFixed(1)}}`);
  }}
  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  for (let k = 0; k <= 4; k++) {{
    const zv = zMin + (zMax - zMin) * k / 4;
    svg += `<line x1="${{ml}}" y1="${{yp(zv)}}" x2="${{W-mr}}" y2="${{yp(zv)}}" stroke="#eef2f7"/>`;
    svg += `<text x="${{ml-6}}" y="${{yp(zv)+3.5}}" text-anchor="end" font-size="10" fill="#64748b">${{zv.toFixed(1)}}m</text>`;
  }}
  for (let k = 0; k <= 5; k++) {{
    const qv = qMax * k / 5;
    svg += `<text x="${{xp(qv)}}" y="${{mt+ph+15}}" text-anchor="middle" font-size="10" fill="#64748b">${{qv>=10000?(qv/10000).toFixed(1)+'万':Math.round(qv)}}</text>`;
  }}
  const yw = yp(st.flood_levels.warning), yg = yp(st.flood_levels.guarantee);
  svg += `<line x1="${{ml}}" y1="${{yw}}" x2="${{W-mr}}" y2="${{yw}}" stroke="#d97706" stroke-dasharray="5,3"/><text x="${{ml+6}}" y="${{yw-3}}" font-size="9.8" fill="#d97706">警戒 ${{st.flood_levels.warning}}m</text>`;
  svg += `<line x1="${{ml}}" y1="${{yg}}" x2="${{W-mr}}" y2="${{yg}}" stroke="#dc2626" stroke-dasharray="5,3"/><text x="${{ml+6}}" y="${{yg-3}}" font-size="9.8" fill="#dc2626">保证 ${{st.flood_levels.guarantee}}m</text>`;
  if (st.is_tidal) svg += `<polygon points="${{hPts.concat(lPts).join(' ')}}" fill="#7dd3fc" opacity="0.32"/>`;
  svg += `<polyline points="${{mPts.join(' ')}}" fill="none" stroke="#0b4f8a" stroke-width="2.3"/>`;
  st.anchors.forEach(a => svg += `<circle cx="${{xp(a.Q).toFixed(1)}}" cy="${{yp(a.Z).toFixed(1)}}" r="3.6" fill="#0284c7" stroke="#fff" stroke-width="1.2"/>`);
  const plotZ = cur.isAnnualMode ? cur.jen.zAnnMean : cur.sf.zHigh;
  const cx = Math.min(Math.max(xp(cur.q), ml), W-mr), cy = Math.min(Math.max(yp(plotZ), mt), mt+ph);
  svg += `<circle cx="${{cx}}" cy="${{cy}}" r="6" fill="#ef4444" stroke="#fff" stroke-width="2"/>`;
  svg += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph}}" fill="none" stroke="#cbd5e1"/>`;
  svg += `<text x="${{ml+pw/2}}" y="${{H-4}}" text-anchor="middle" font-size="9.8" fill="#64748b">${{st.name}}流量 Q (m³/s) · 混合模型 LOOCV RMSE = ${{st.stage_model.loocv_metrics.rmse}} m · 2003–2025 动态冲刷已启用</text></svg>`;
  document.getElementById("yStageChart").innerHTML = svg;
}}

// ================= VIEW 2: 2027+ 未来多年预测（基于清洗后 23 年实测序列） =================
function reset2026Fcst(sid) {{
  FCST_OBS_ROWS = [
    {{ year: 2026, type: "annual_w", val: +(defaultRunoffForStationYear(sid, 2025) * 1.15).toFixed(1) }},
    {{ year: 2025, type: "annual_w", val: defaultRunoffForStationYear(sid, 2025) }},
    {{ year: 2024, type: "annual_w", val: defaultRunoffForStationYear(sid, 2024) }}
  ];
  renderFcstObsRows();
  runForecast();
}}

function renderFcstObsRows() {{
  document.getElementById("fcstObsList").innerHTML = FCST_OBS_ROWS.map((r, i) => `
    <div class="obs-row" style="grid-template-columns:68px 1fr 92px 26px;">
      <input type="number" value="${{r.year}}" min="2000" max="2035" oninput="FCST_OBS_ROWS[${{i}}].year=+this.value;runForecast()">
      <select onchange="FCST_OBS_ROWS[${{i}}].type=this.value;runForecast()">
        <option value="annual_w" ${{r.type==='annual_w'?'selected':''}}>年径流量(亿m³)</option>
        <option value="q" ${{r.type==='q'?'selected':''}}>年均流量(m³/s)</option>
        <option value="stage" ${{r.type==='stage'?'selected':''}}>年均水位(m)</option>
        <option value="sediment" ${{r.type==='sediment'?'selected':''}}>年输沙(亿t)</option>
      </select>
      <input type="number" step="any" value="${{r.val}}" oninput="FCST_OBS_ROWS[${{i}}].val=this.value;runForecast()">
      <button class="del-btn" onclick="delFcstObs(${{i}})" ${{FCST_OBS_ROWS.length<=1?'style="visibility:hidden"':''}}>×</button>
    </div>
  `).join("");
}}
function delFcstObs(i) {{ if (FCST_OBS_ROWS.length > 1) {{ FCST_OBS_ROWS.splice(i,1); renderFcstObsRows(); runForecast(); }} }}

function runForecast() {{
  const sid = document.getElementById("fStation").value;
  const st = SMAP[sid];
  const scen = CMIP6[FCST_SCEN], enso = ENSO[FCST_ENSO];
  // 以清洗后的 2003-2025 现代气候态（大通 8619 亿m³）映射到本站，避免用 1950s 老均值系统偏高！
  const modernQ = transferFlowBetweenStations("datong", sid, FPARAMS.mean_w_100m_m3 * 1e8 / SEC_YEAR);
  const meanW = modernQ * SEC_YEAR / 1e8;
  const sigmaW = meanW * (FPARAMS.cv_pct / 100);

  const parsed = [];
  for (const r of FCST_OBS_ROWS) {{
    const yr = parseInt(r.year, 10), val = parseFloat(r.val);
    if (isNaN(yr) || isNaN(val) || val <= 0) continue;
    let qObs = 0;
    if (r.type === "q") qObs = val;
    else if (r.type === "annual_w") qObs = val * 1e8 / SEC_YEAR;
    else if (r.type === "stage") {{
      const inv = silentInvertAnnualStage(st, val, yr, "mean");
      if (!inv.ok) {{ document.getElementById("fErrBanner").innerHTML = `<div class="err-chip">${{inv.error}}</div>`; return; }}
      qObs = inv.q;
    }} else if (r.type === "sediment") qObs = silentInvertSediment(st, val, yr);
    const wObs = qObs * SEC_YEAR / 1e8;
    parsed.push({{ year: yr, w: wObs, q: qObs, relAnom: (wObs - meanW) / meanW }});
  }}
  if (parsed.length === 0) {{ document.getElementById("fErrBanner").innerHTML = `<div class="err-chip">请至少填入 1 条当前或近期数据作为起报初值。</div>`; return; }}
  document.getElementById("fErrBanner").innerHTML = "";
  parsed.sort((a,b) => a.year - b.year);
  const startYr = Math.max(parsed[parsed.length-1].year, 2026);

  let initAnom = parsed[parsed.length-1].relAnom, recentSlope = 0;
  if (parsed.length > 1) {{
    const ews = parsed.map(p => Math.exp(-0.7 * (parsed[parsed.length-1].year - p.year)));
    initAnom = parsed.reduce((acc, p, i) => acc + ews[i] * p.relAnom, 0) / ews.reduce((a,b)=>a+b, 0);
    const dy = Math.max(parsed[parsed.length-1].year - parsed[0].year, 1);
    recentSlope = Math.max(Math.min((parsed[parsed.length-1].relAnom - parsed[0].relAnom)/dy * 0.15, 0.018), -0.018);
  }}

  const eq = FPARAMS.sediment_equilibrium;
  const fcsts = [];
  for (let h = 1; h <= FCST_HORIZON; h++) {{
    const yr = startYr + h;
    const statePart = 0.10 * Math.pow(0.40, h) * initAnom + recentSlope * Math.exp(-0.9 * (h - 1));
    const climPart = (scen.trend / 100) * Math.max(yr - 2025, 0);
    const ensoPart = h === 1 ? enso.y1 / 100 : (h === 2 ? enso.y2 / 100 : 0);

    const wP50 = meanW * (1 + statePart + climPart + ensoPart);
    const sigH = sigmaW * Math.sqrt(Math.min(0.72 + 0.14 * h, 1.0)) * scen.varMult;
    const wP10 = Math.max(wP50 - 1.2816 * sigH, meanW * 0.48);
    const wP25 = Math.max(wP50 - 0.6745 * sigH, meanW * 0.60);
    const wP75 = wP50 + 0.6745 * sigH, wP90 = wP50 + 1.2816 * sigH;
    const qP50 = wP50 * 1e8 / SEC_YEAR;

    const jen = annualStageJensen(st, qP50, yr, "mean");
    const base25 = evalSedimentV6(st, wP50, qP50, 2025);
    const relax = eq.asymptote_ratio_to_2024 + (1 - eq.asymptote_ratio_to_2024) * Math.exp(-eq.relaxation_rate_per_yr * Math.max(yr - 2025, 0));
    const wsP50 = base25.wsFull * relax;
    fcsts.push({{
      year: yr, h, wP10, wP25, wP50, wP75, wP90, qP50,
      anom: (wP50 - meanW) / meanW * 100,
      zDry: jen.zDryP10, zMean: jen.zAnnMean, zFlood: jen.zFloodP90,
      wsP50, pDrought: normCdf((0.82*meanW - wP50)/sigH)*100, pWet: (1-normCdf((1.15*meanW - wP50)/sigH))*100
    }});
  }}
  LAST_FCST_RES = {{ st, scen, enso, parsed, fcsts, meanW }};

  const avgW = fcsts.reduce((a,b)=>a+b.wP50,0)/fcsts.length;
  const f1 = fcsts[0];
  document.getElementById("fKpis").innerHTML = `
    <div class="kpi"><div class="kl">${{f1.year}}年 预测径流（P50）</div><div class="kv">${{f1.wP50.toFixed(1)}} 亿m³</div><div class="ks">80%区间 ${{f1.wP10.toFixed(0)}}–${{f1.wP90.toFixed(0)}} 亿m³</div></div>
    <div class="kpi k-teal"><div class="kl">未来 ${{FCST_HORIZON}} 年均值预测</div><div class="kv">${{avgW.toFixed(1)}} 亿m³</div><div class="ks">较2003–25现代均值 ${{((avgW-meanW)/meanW*100)>=0?'+':''}}${{((avgW-meanW)/meanW*100).toFixed(1)}}%</div></div>
    <div class="kpi k-indigo"><div class="kl">${{f1.year}}年 枯/均/汛水位</div><div class="kv">${{f1.zMean.toFixed(2)}} m</div><div class="ks">枯P10 ${{f1.zDry.toFixed(2)}}m · 汛P90 ${{f1.zFlood.toFixed(2)}}m</div></div>
    <div class="kpi k-amber"><div class="kl">${{f1.year}}年 偏枯 / 偏丰概率</div><div class="kv">${{f1.pDrought.toFixed(0)}}% / ${{f1.pWet.toFixed(0)}}%</div><div class="ks">平衡预测输沙 ${{f1.wsP50.toFixed(3)}} 亿t</div></div>
  `;

  renderFanChart(st, parsed, fcsts, meanW);
  document.getElementById("tblForecast").innerHTML = `
    <thead><tr><th>预测年份</th><th>P50 最可能年径流</th><th>80% 概率置信带</th><th>较现代均值</th><th>预测年均流量</th><th>枯P10 / 年均 / 汛P90 水位(m)</th><th>平衡输沙</th><th>偏枯/偏丰概率</th></tr></thead>
    <tbody>${{fcsts.map(f => `<tr>
      <td><strong>${{f.year}} 年</strong></td>
      <td><strong>${{f.wP50.toFixed(1)}} 亿m³</strong></td>
      <td>${{f.wP10.toFixed(1)}} ~ ${{f.wP90.toFixed(1)}}</td>
      <td style="color:${{f.anom>=0?'#0369a1':'#b45309'}};font-weight:700;">${{f.anom>=0?'+':''}}${{f.anom.toFixed(1)}}%</td>
      <td>${{Math.round(f.qP50).toLocaleString()}} m³/s</td>
      <td>${{f.zDry.toFixed(2)}} / <strong>${{f.zMean.toFixed(2)}}</strong> / ${{f.zFlood.toFixed(2)}}</td>
      <td>${{f.wsP50.toFixed(3)}} 亿t</td>
      <td>${{f.pDrought.toFixed(1)}}% / ${{f.pWet.toFixed(1)}}%</td>
    </tr>`).join("")}}</tbody>`;
}}

function renderFanChart(st, parsed, fcsts, meanW) {{
  const W = 860, H = 240, ml = 58, mr = 24, mt = 18, mb = 36, pw = W-ml-mr, ph = H-mt-mb;
  const allYrs = parsed.map(p=>p.year).concat(fcsts.map(f=>f.year));
  const yMin = Math.min(...allYrs), yMax = Math.max(...allYrs);
  const allW = parsed.map(p=>p.w).concat(fcsts.flatMap(f=>[f.wP10, f.wP90]), [meanW]);
  const wMin = Math.min(...allW)*0.92, wMax = Math.max(...allW)*1.06;
  const xp = y => ml + (y - yMin) / Math.max(yMax - yMin, 1) * pw;
  const yp = w => mt + ph - (w - wMin) / Math.max(wMax - wMin, 1) * ph;
  const last = parsed[parsed.length-1];

  const b80 = [`${{xp(last.year).toFixed(1)}},${{yp(last.w).toFixed(1)}}`].concat(fcsts.map(f=>`${{xp(f.year).toFixed(1)}},${{yp(f.wP90).toFixed(1)}}`)).concat([...fcsts].reverse().map(f=>`${{xp(f.year).toFixed(1)}},${{yp(f.wP10).toFixed(1)}}`));
  const b50 = [`${{xp(last.year).toFixed(1)}},${{yp(last.w).toFixed(1)}}`].concat(fcsts.map(f=>`${{xp(f.year).toFixed(1)}},${{yp(f.wP75).toFixed(1)}}`)).concat([...fcsts].reverse().map(f=>`${{xp(f.year).toFixed(1)}},${{yp(f.wP25).toFixed(1)}}`));
  const obsL = parsed.map(p=>`${{xp(p.year).toFixed(1)}},${{yp(p.w).toFixed(1)}}`).join(" ");
  const p50L = [`${{xp(last.year).toFixed(1)}},${{yp(last.w).toFixed(1)}}`].concat(fcsts.map(f=>`${{xp(f.year).toFixed(1)}},${{yp(f.wP50).toFixed(1)}}`)).join(" ");

  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  for (let k = 0; k <= 4; k++) {{
    const wv = wMin + (wMax - wMin)*k/4;
    svg += `<line x1="${{ml}}" y1="${{yp(wv)}}" x2="${{W-mr}}" y2="${{yp(wv)}}" stroke="#eef2f7"/>`;
    svg += `<text x="${{ml-6}}" y="${{yp(wv)+3.5}}" text-anchor="end" font-size="10" fill="#64748b">${{wv.toFixed(0)}}</text>`;
  }}
  allYrs.forEach(yr => svg += `<text x="${{xp(yr).toFixed(1)}}" y="${{mt+ph+16}}" text-anchor="middle" font-size="10" fill="#475569">${{yr}}</text>`);
  svg += `<line x1="${{ml}}" y1="${{yp(meanW)}}" x2="${{W-mr}}" y2="${{yp(meanW)}}" stroke="#94a3b8" stroke-dasharray="5,3"/>`;
  svg += `<text x="${{ml+6}}" y="${{yp(meanW)-4}}" font-size="9.5" fill="#64748b">2003–2025 现代均值 ${{meanW.toFixed(0)}} 亿m³</text>`;
  svg += `<polygon points="${{b80.join(' ')}}" fill="#93c5fd" opacity="0.30"/>`;
  svg += `<polygon points="${{b50.join(' ')}}" fill="#3b82f6" opacity="0.28"/>`;
  svg += `<polyline points="${{obsL}}" fill="none" stroke="#0f172a" stroke-width="2.4"/>`;
  svg += `<polyline points="${{p50L}}" fill="none" stroke="#dc2626" stroke-width="2.4" stroke-dasharray="6,3"/>`;
  parsed.forEach(p => svg += `<circle cx="${{xp(p.year).toFixed(1)}}" cy="${{yp(p.w).toFixed(1)}}" r="4.2" fill="#0f172a" stroke="#fff" stroke-width="1.4"/>`);
  fcsts.forEach(f => {{
    svg += `<circle cx="${{xp(f.year).toFixed(1)}}" cy="${{yp(f.wP50).toFixed(1)}}" r="4.2" fill="#dc2626" stroke="#fff" stroke-width="1.4"/>`;
    svg += `<text x="${{xp(f.year).toFixed(1)}}" y="${{(yp(f.wP50)-8).toFixed(1)}}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#b91c1c">${{f.wP50.toFixed(0)}}</text>`;
  }});
  svg += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph}}" fill="none" stroke="#cbd5e1"/>`;
  svg += `<text x="${{ml+pw/2}}" y="${{H-4}}" text-anchor="middle" font-size="9.8" fill="#64748b">${{st.name}} 未来径流量概率预测 (亿m³) ｜ 起报至 ${{last.year}} 年，预测 ${{fcsts[0].year}}–${{fcsts[fcsts.length-1].year}} 年</text></svg>`;
  document.getElementById("fFanChart").innerHTML = svg;
}}

// ================= VIEW 3: 全流域 12 站联动（采用实测标定跨站传递矩阵） =================
function setCasPreset(sid, q, yr) {{
  document.getElementById("casSource").value = sid;
  document.getElementById("casQ").value = q;
  document.getElementById("casYear").value = yr;
  runCascade();
}}
function runCascade() {{
  const sid = document.getElementById("casSource").value;
  const q = Math.max(parseFloat(document.getElementById("casQ").value) || 1000, 50);
  const yr = parseInt(document.getElementById("casYear").value, 10) || 2025;
  const ratio = q / SMAP[sid].mean_q_m3s;
  document.getElementById("casRatioTag").textContent = `参考站相对多年均流 ${{(ratio*100).toFixed(0)}}%（${{yr}}年 · 实测传递矩阵）`;

  const rows = STATIONS.map(st => computeStation(st.id, transferFlowBetweenStations(sid, st.id, q), yr, "mean", st.manning_n_default, false));
  const W = 1240, H = 200, ml = 54, mr = 20, mt = 22, mb = 36, pw = W-ml-mr, ph = H-mt-mb;
  const diffs = rows.map(r => r.sf.zHigh - r.st.flood_levels.warning);
  const dMin = Math.min(-6, ...diffs) - 0.5, dMax = Math.max(2.5, ...diffs) + 0.5;
  const yp = d => mt + ph - (d - dMin) / (dMax - dMin) * ph, y0 = yp(0), step = pw / rows.length;
  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  svg += `<line x1="${{ml}}" y1="${{y0}}" x2="${{W-mr}}" y2="${{y0}}" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="5,3"/>`;
  svg += `<text x="${{ml+6}}" y="${{y0-4}}" font-size="10.2" font-weight="700" fill="#dc2626">0 m（各站警戒水位基准线，柱子向上即超警）</text>`;
  rows.forEach((r, i) => {{
    const d = diffs[i], x = ml + i*step + step*0.22, bw = step*0.56, yT = Math.min(yp(d), y0), bh = Math.max(Math.abs(yp(d)-y0), 2);
    const col = d >= 0 ? (r.sf.zHigh >= r.st.flood_levels.guarantee ? "#dc2626" : "#f97316") : "#38bdf8";
    svg += `<rect x="${{x.toFixed(1)}}" y="${{yT.toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{bh.toFixed(1)}}" fill="${{col}}" rx="3"/>`;
    svg += `<text x="${{(x+bw/2).toFixed(1)}}" y="${{(d>=0 ? yT-4 : yT+bh+11).toFixed(1)}}" text-anchor="middle" font-size="9.6" font-weight="700" fill="${{d>=0?'#b91c1c':'#0369a1'}}">${{d>=0?'+':''}}${{d.toFixed(2)}}m</text>`;
    svg += `<text x="${{(x+bw/2).toFixed(1)}}" y="${{H-9}}" text-anchor="middle" font-size="10.2" fill="#1e293b">${{r.st.name}}</text>`;
  }});
  svg += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph}}" fill="none" stroke="#cbd5e1"/></svg>`;
  document.getElementById("casChart").innerHTML = svg;

  document.getElementById("tblCascade").innerHTML = `
    <thead><tr><th>站点（点击进入）</th><th>所在河段</th><th>推演流量(m³/s)</th><th>实时水位(m)</th><th>警戒/保证</th><th>超警幅度</th><th>流速(m/s)</th><th>含沙(kg/m³)</th><th>防汛状态</th></tr></thead>
    <tbody>${{rows.map(r => {{
      const d = r.sf.zHigh - r.st.flood_levels.warning;
      return `<tr style="cursor:pointer" onclick="selectStation('${{r.st.id}}');switchView('viewYear')"><td><strong>${{r.st.name}}</strong></td><td>${{r.st.segment}}</td><td>${{Math.round(r.q).toLocaleString()}}</td><td><strong>${{r.sf.zHigh.toFixed(2)}}</strong></td><td>${{r.st.flood_levels.warning}}/${{r.st.flood_levels.guarantee}}</td><td style="color:${{d>=0?'#b91c1c':'#047857'}};font-weight:700;">${{d>=0?'+':''}}${{d.toFixed(2)}}m</td><td>${{r.vel.toFixed(2)}}</td><td>${{r.sed.sInst.toFixed(3)}}</td><td><span class="badge lv-${{r.flood.lv}}">${{r.flood.t}}</span></td></tr>`;
    }}).join("")}}</tbody>`;
}}

// ================= MODAL: 验证报告 =================
function renderVerifyModal() {{
  document.getElementById("tblVer12").innerHTML = `
    <thead><tr><th>站点</th><th>高程基准</th><th>警戒/保证(m)</th><th>混合PCHIP LOOCV</th><th>Jensen修正</th><th>逆算Q误差</th><th>25点闭环残差</th></tr></thead>
    <tbody>${{STATIONS.map(st => `<tr><td><strong>${{st.name}}</strong></td><td>${{st.datum_name}}</td><td>${{st.flood_levels.warning}} / ${{st.flood_levels.guarantee}}</td><td><strong>${{st.stage_model.loocv_metrics.rmse.toFixed(3)}} m</strong></td><td>${{st.jensen_mean_delta_m}} m</td><td><strong>${{st.verification.inverse_q_metrics.mape_pct}}%</strong></td><td style="color:#047857;font-weight:700;">${{st.verification.closed_loop_max_rel_err_pct}}%</td></tr>`).join("")}}</tbody>`;

  const msRecs = MODEL.multistation_sediment_backtest.records;
  document.getElementById("tblVerMulti").innerHTML = `
    <thead><tr><th>站点</th><th>年份</th><th>官方径流(亿m³)</th><th>官方输沙(亿t)</th><th>模型推算(亿t)</th><th>相对误差</th><th>工程年代阶段</th></tr></thead>
    <tbody>${{msRecs.map(r => `<tr><td><strong>${{r.station_name}}</strong></td><td>${{r.year}}</td><td>${{r.obs_w}}</td><td>${{r.obs_ws}}</td><td><strong>${{r.pred_ws}}</strong></td><td style="font-weight:700;color:${{Math.abs(r.err_pct)<=15?'#047857':(Math.abs(r.err_pct)<=25?'#0369a1':'#b45309')}}">${{r.err_pct>=0?'+':''}}${{r.err_pct}}%</td><td>${{r.era}}</td></tr>`).join("")}}</tbody>`;

  const rb = FPARAMS.rolling_backtest_2015_2025;
  document.getElementById("tblVerBench").innerHTML = `
    <thead><tr><th>对比模型</th><th>1年盲测RMSE</th><th>1年MAPE</th><th>1–3年RMSE</th></tr></thead>
    <tbody>
      <tr><td>持续性基线（沿用上年）</td><td>${{rb.persistence_baseline.rmse_1yr}} 亿m³</td><td>${{rb.persistence_baseline.mape_1yr}}%</td><td>${{rb.persistence_baseline.rmse_1to3yr}} 亿m³</td></tr>
      <tr><td>多年均值基线</td><td>${{rb.climatology_baseline.rmse_1yr}} 亿m³</td><td>${{rb.climatology_baseline.mape_1yr}}%</td><td>${{rb.climatology_baseline.rmse_1to3yr}} 亿m³</td></tr>
      <tr style="background:#ecfdf5;"><td><strong>本平台 NOAA-ONI 海温耦合预测 v7.1</strong></td><td><strong>${{rb.ensemble_v3.rmse_1yr}} 亿m³</strong></td><td><strong>${{rb.ensemble_v3.mape_1yr}}%</strong></td><td><strong>${{rb.ensemble_v3.rmse_1to3yr}} 亿m³</strong></td></tr>
    </tbody>`;
  document.getElementById("tblVerRoll").innerHTML = `
    <thead><tr><th>盲测年份</th><th>官方实测(亿m³)</th><th>盲测预测(亿m³)</th><th>相对误差</th></tr></thead>
    <tbody>${{rb.yearly_1step_records.map(r => `<tr><td>${{r.year}}年</td><td>${{r.obs_w}}</td><td>${{r.pred_w}}</td><td style="font-weight:600;color:${{Math.abs(r.err_pct)<=15?'#047857':'#b45309'}}">${{r.err_pct>=0?'+':''}}${{r.err_pct}}%</td></tr>`).join("")}}</tbody>`;
}}

function switchView(vid) {{
  document.querySelectorAll(".seg-btn").forEach(b => b.classList.toggle("active", b.dataset.view === vid));
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === vid));
}}

// ================= 初始化绑定 =================
["yStation","fStation","casSource","csvStation"].forEach(id => {{
  const sel = document.getElementById(id);
  if (!sel) return;
  STATIONS.forEach(s => {{ const o = document.createElement("option"); o.value = s.id; o.textContent = `${{s.name}}（${{s.segment}}）`; sel.appendChild(o); }});
}});
document.getElementById("casSource").value = "datong";
document.getElementById("csvStation").value = "datong";

// ================= v7.0 MODULE A: 马斯京根多河段演进 & 三峡削峰/压咸调度 =================
let DISP_SCEN = "flood_2020", DISP_CAP = 49000, DISP_DAY = 33, DISP_FOCUS_SID = "hankou", DISP_TIMER = null, LAST_DISP = null;

function muskingumRouteJS(inflow, K_days, x, dt_days = 1.0) {{
  const n = inflow.length;
  if (!n) return [];
  const xC = Math.max(0, Math.min(x, 0.48)), Kpos = Math.max(K_days, 0.05);
  const nSub = Math.max(1, Math.ceil(Kpos / Math.max(dt_days * 0.85, 0.1)));
  const Ksub = Kpos / nSub;
  const maxDt = Math.max(2 * Ksub * (1 - xC) * 0.95, 0.02);
  const nT = Math.max(1, Math.ceil(dt_days / maxDt));
  const dtSub = dt_days / nT;
  const xEff = (2 * Ksub * xC > dtSub) ? Math.min(xC, dtSub / (2 * Ksub) * 0.98) : xC;
  const denom = 2 * Ksub * (1 - xEff) + dtSub;
  const c0 = (dtSub - 2 * Ksub * xEff) / denom, c1 = (dtSub + 2 * Ksub * xEff) / denom, c2 = (2 * Ksub * (1 - xEff) - dtSub) / denom;

  const fineN = (n - 1) * nT + 1;
  let qCur = new Float64Array(fineN);
  for (let i = 0; i < fineN; i++) {{
    const pos = i / nT, idx = Math.min(Math.floor(pos), n - 2), frac = pos - idx;
    qCur[i] = inflow[idx] * (1 - frac) + inflow[idx + 1] * frac;
  }}
  for (let s = 0; s < nSub; s++) {{
    const qNext = new Float64Array(fineN);
    qNext[0] = qCur[0];
    for (let t = 1; t < fineN; t++) qNext[t] = c0 * qCur[t] + c1 * qCur[t - 1] + c2 * qNext[t - 1];
    qCur = qNext;
  }}
  const out = [];
  for (let i = 0; i < n; i++) out.push(qCur[i * nT]);
  return out;
}}

function runDispatchSim() {{
  const sc = V7.dispatch_scenarios[DISP_SCEN];
  const qNat = sc.inflow_yichang_natural.slice();
  const latInt = sc.lateral_intensity;
  const n = qNat.length;
  const yr = DISP_SCEN === "flood_2020" ? 2020 : 2022;

  const qReg = qNat.slice();
  const stor = new Array(n).fill(0);
  let curV = 0;
  if (sc.mode === "flood_shaving") {{
    const cap = DISP_CAP, maxV = 221.5;
    for (let t = 0; t < n; t++) {{
      if (qNat[t] > cap) {{
        const need = (qNat[t] - cap) * SEC_DAY / 1e8;
        if (curV + need <= maxV) {{ qReg[t] = cap; curV += need; }}
        else {{ const av = Math.max(maxV - curV, 0); qReg[t] = qNat[t] - av * 1e8 / SEC_DAY; curV = maxV; }}
      }} else if (curV > 0 && qNat[t] < cap * 0.92) {{
        const rel = Math.min(cap * 0.92 - qNat[t], curV * 1e8 / SEC_DAY);
        qReg[t] = qNat[t] + rel; curV = Math.max(curV - rel * SEC_DAY / 1e8, 0);
      }}
      stor[t] = curV;
    }}
  }} else {{
    const minRel = DISP_CAP, maxV = 165.0;
    for (let t = 0; t < n; t++) {{
      if (qNat[t] < minRel) {{
        const need = (minRel - qNat[t]) * SEC_DAY / 1e8;
        if (Math.abs(curV) + need <= maxV) {{ qReg[t] = minRel; curV -= need; }}
        else {{ const av = Math.max(maxV - Math.abs(curV), 0); qReg[t] = qNat[t] + av * 1e8 / SEC_DAY; curV = -maxV; }}
      }}
      stor[t] = curV;
    }}
  }}

  function routeAll(qYC) {{
    const res = {{ yichang: qYC.slice() }};
    V7.muskingum_reaches.forEach(rc => {{
      const qUp = res[rc.from].map(v => v * rc.diversion_factor);
      const qRt = muskingumRouteJS(qUp, rc.K_days, rc.x, 1.0);
      res[rc.to] = qRt.map((v, t) => v + (sc.mode === "flood_shaving"
        ? (rc.lateral_base_m3s + rc.lateral_flood_peak_m3s * latInt[t])
        : (rc.lateral_base_m3s * (0.18 + 0.35 * latInt[t]))));
    }});
    return res;
  }}

  const qNatMap = routeAll(qNat), qRegMap = routeAll(qReg);
  const sids = ["yichang", "shashi", "chenglingji", "hankou", "datong", "nanjing"];
  const zNatMap = {{}}, zRegMap = {{}}, summary = [];
  sids.forEach(sid => {{
    const st = SMAP[sid];
    const qn = qNatMap[sid], qr = qRegMap[sid];
    const zn = qn.map(q => forwardStageExact(st, q, yr, "mean", 0, "high").zHigh);
    const zr = qr.map(q => forwardStageExact(st, q, yr, "mean", 0, "high").zHigh);
    zNatMap[sid] = zn; zRegMap[sid] = zr;
    const wZ = st.flood_levels.warning;
    const maxQN = Math.max(...qn), maxQR = Math.max(...qr);
    const maxZN = Math.max(...zn), maxZR = Math.max(...zr);
    summary.push({{
      sid, name: st.name, warn: wZ, guar: st.flood_levels.guarantee,
      maxQN, maxQR, shavePct: (maxQN - maxQR) / maxQN * 100,
      maxZN, maxZR, dropM: maxZN - maxZR,
      minQN: Math.min(...qn), minQR: Math.min(...qr),
      overN: zn.filter(z => z >= wZ).length, overR: zr.filter(z => z >= wZ).length,
      saltN: qn.filter(q => q < 10000).length, saltR: qr.filter(q => q < 10000).length,
      peakDay: qn.indexOf(maxQN) + 1
    }});
  }});

  const peakStor = Math.max(...stor.map(v => Math.abs(v)));
  LAST_DISP = {{ sc, qNatMap, qRegMap, zNatMap, zRegMap, stor, peakStor, summary, sids }};

  const sMap = Object.fromEntries(summary.map(x => [x.sid, x]));
  if (sc.mode === "flood_shaving") {{
    document.getElementById("dispKpis").innerHTML = `
      <div class="kpi"><div class="kl">三峡最大占用防洪库容</div><div class="kv">${{peakStor.toFixed(1)}} 亿m³</div><div class="ks">占221.5亿m³库容 ${{(peakStor/221.5*100).toFixed(1)}}%</div></div>
      <div class="kpi k-teal"><div class="kl">荆江沙市水位压降</div><div class="kv">-${{sMap.shashi.dropM.toFixed(2)}} m</div><div class="ks">${{sMap.shashi.maxZN.toFixed(2)}}m → ${{sMap.shashi.maxZR.toFixed(2)}}m (保证45.0m)</div></div>
      <div class="kpi k-indigo"><div class="kl">武汉汉口水位压降</div><div class="kv">-${{sMap.hankou.dropM.toFixed(2)}} m</div><div class="ks">${{sMap.hankou.maxZN.toFixed(2)}}m → ${{sMap.hankou.maxZR.toFixed(2)}}m (保证29.73m)</div></div>
      <div class="kpi k-amber"><div class="kl">南京下关水位压降</div><div class="kv">-${{sMap.nanjing.dropM.toFixed(2)}} m</div><div class="ks">${{sMap.nanjing.maxZN.toFixed(2)}}m → ${{sMap.nanjing.maxZR.toFixed(2)}}m (2020实测10.39m)</div></div>`;
  }} else {{
    document.getElementById("dispKpis").innerHTML = `
      <div class="kpi"><div class="kl">三峡累计补水消耗兴利库容</div><div class="kv">${{peakStor.toFixed(1)}} 亿m³</div><div class="ks">占165亿m³兴利库容 ${{(peakStor/165*100).toFixed(1)}}%</div></div>
      <div class="kpi k-teal"><div class="kl">宜昌枯季最小下泄流量</div><div class="kv">${{Math.round(sMap.yichang.minQR).toLocaleString()}}</div><div class="ks">天然 ${{Math.round(sMap.yichang.minQN).toLocaleString()}} m³/s 抬升 +${{Math.round(sMap.yichang.minQR - sMap.yichang.minQN).toLocaleString()}}</div></div>
      <div class="kpi k-indigo"><div class="kl">大通最小流量（压咸红线1万）</div><div class="kv">${{Math.round(sMap.datong.minQR).toLocaleString()}}</div><div class="ks">天然 ${{Math.round(sMap.datong.minQN).toLocaleString()}} m³/s · 咸潮风险 ${{sMap.datong.saltN}}→${{sMap.datong.saltR}}天</div></div>
      <div class="kpi k-amber"><div class="kl">南京/长江口压咸减风险</div><div class="kv">-${{sMap.nanjing.saltN - sMap.nanjing.saltR}} 天</div><div class="ks">咸潮风险天数 ${{sMap.nanjing.saltN}}天 → ${{sMap.nanjing.saltR}}天</div></div>`;
  }}

  document.getElementById("tblReaches").innerHTML = V7.muskingum_reaches.map(rc =>
    `<tr><td class="k">${{rc.name}} (${{rc.length_km}}km)</td><td class="v">K=${{rc.K_days}}d · x=${{rc.x}}</td></tr>`
  ).join("");

  document.getElementById("dispStationChips").innerHTML = sids.map(sid =>
    `<button class="chip ${{sid===DISP_FOCUS_SID?'active':''}}" onclick="DISP_FOCUS_SID='${{sid}}';renderDispatchCharts()">${{SMAP[sid].name}}</button>`
  ).join("");

  document.getElementById("tblDispatchSummary").innerHTML = sc.mode === "flood_shaving" ? `
    <thead><tr><th>控制断面</th><th>峰现传播时间</th><th>天然/调度洪峰(m³/s)</th><th>削峰率</th><th>天然最高水位</th><th>调度最高水位</th><th>压降幅度</th><th>保证水位守住?</th></tr></thead>
    <tbody>${{summary.map(s => `<tr><td><strong>${{s.name}}</strong></td><td>第 ${{s.peakDay}} 天</td><td>${{Math.round(s.maxQN).toLocaleString()}} / <strong>${{Math.round(s.maxQR).toLocaleString()}}</strong></td><td style="color:#0369a1;font-weight:700;">-${{s.shavePct.toFixed(1)}}%</td><td>${{s.maxZN.toFixed(2)}} m</td><td><strong>${{s.maxZR.toFixed(2)}} m</strong></td><td style="color:#047857;font-weight:800;">-${{s.dropM.toFixed(2)}} m</td><td><span class="badge ${{s.maxZR<s.guar?'lv-safe':'lv-warning'}}">${{s.maxZR<s.guar?'守住保证线':'超保需分洪'}}</span></td></tr>`).join("")}}</tbody>`
  : `<thead><tr><th>控制断面</th><th>天然最枯流量(m³/s)</th><th>补水后最枯流量</th><th>流量抬升</th><th>咸潮风险天数(&lt;1万)</th><th>压咸评估</th></tr></thead>
    <tbody>${{summary.map(s => `<tr><td><strong>${{s.name}}</strong></td><td>${{Math.round(s.minQN).toLocaleString()}}</td><td><strong>${{Math.round(s.minQR).toLocaleString()}}</strong></td><td style="color:#047857;font-weight:700;">+${{Math.round(s.minQR-s.minQN).toLocaleString()}}</td><td>${{s.sid==='datong'||s.sid==='nanjing'?`${{s.saltN}}天 → <strong>${{s.saltR}}天</strong>`:'非感潮段'}}</td><td><span class="badge ${{s.minQR>=10000?'lv-safe':'lv-caution'}}">${{s.minQR>=10000?'压咸达标':'仍需加大补水'}}</span></td></tr>`).join("")}}</tbody>`;

  renderDispatchCharts();
}}

function renderDispatchCharts() {{
  if (!LAST_DISP) return;
  const {{ sc, qNatMap, qRegMap, zNatMap, zRegMap, sids }} = LAST_DISP;
  const dIdx = Math.max(0, Math.min(DISP_DAY - 1, 44));
  document.getElementById("dispDayLabel").textContent = `第 ${{DISP_DAY}} 天`;
  document.getElementById("dispLongTitle").textContent = `沿程 6 站实时推进纵剖面（第 ${{DISP_DAY}} 天 · 宜昌 → 南京 1,376 km）`;

  // Chart 1: 沿程6站距警戒水位动态纵剖面（灰框=天然, 实柱=三峡调度）
  const W = 860, H = 205, ml = 54, mr = 20, mt = 20, mb = 34, pw = W - ml - mr, ph = H - mt - mb;
  const diffsN = sids.map(sid => zNatMap[sid][dIdx] - SMAP[sid].flood_levels.warning);
  const diffsR = sids.map(sid => zRegMap[sid][dIdx] - SMAP[sid].flood_levels.warning);
  const allD = diffsN.concat(diffsR, [0, 3, -6]);
  const dMin = Math.min(...allD) - 0.8, dMax = Math.max(...allD) + 0.8;
  const yp = d => mt + ph - (d - dMin) / (dMax - dMin) * ph, y0 = yp(0), step = pw / sids.length;
  let svg1 = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  svg1 += `<line x1="${{ml}}" y1="${{y0}}" x2="${{W-mr}}" y2="${{y0}}" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="5,3"/>`;
  svg1 += `<text x="${{ml+6}}" y="${{y0-4}}" font-size="9.8" font-weight="700" fill="#dc2626">0 m（各站警戒水位基准线）</text>`;
  sids.forEach((sid, i) => {{
    const x0 = ml + i * step + step * 0.16, bw = step * 0.30;
    const dn = diffsN[i], dr = diffsR[i];
    const ynT = Math.min(yp(dn), y0), hn = Math.max(Math.abs(yp(dn) - y0), 2);
    const yrT = Math.min(yp(dr), y0), hr = Math.max(Math.abs(yp(dr) - y0), 2);
    svg1 += `<rect x="${{x0.toFixed(1)}}" y="${{ynT.toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hn.toFixed(1)}}" fill="#cbd5e1" stroke="#64748b" stroke-dasharray="3,2" rx="2"/>`;
    const col = dr >= 0 ? "#f97316" : "#0284c7";
    svg1 += `<rect x="${{(x0+bw+4).toFixed(1)}}" y="${{yrT.toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{hr.toFixed(1)}}" fill="${{col}}" rx="2"/>`;
    svg1 += `<text x="${{(x0+bw+2).toFixed(1)}}" y="${{(Math.min(ynT,yrT)-4).toFixed(1)}}" text-anchor="middle" font-size="9.2" font-weight="700" fill="#0f172a">${{zRegMap[sid][dIdx].toFixed(2)}}m</text>`;
    svg1 += `<text x="${{(x0+bw+2).toFixed(1)}}" y="${{H-9}}" text-anchor="middle" font-size="10.2" fill="#1e293b">${{SMAP[sid].name}}</text>`;
  }});
  svg1 += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph}}" fill="none" stroke="#cbd5e1"/></svg>`;
  document.getElementById("dispLongChart").innerHTML = svg1;

  // Chart 2: 选中断面45天双过程线
  const st = SMAP[DISP_FOCUS_SID];
  const zn = zNatMap[DISP_FOCUS_SID], zr = zRegMap[DISP_FOCUS_SID];
  document.getElementById("dispHydroTitle").textContent = `${{st.name}} 45 天逐日水位过程线（灰虚线: 天然 · 蓝实线: 三峡调度）`;
  document.querySelectorAll("#dispStationChips .chip").forEach(c => c.classList.toggle("active", c.textContent === st.name));
  const H2 = 210, ph2 = H2 - mt - mb;
  const zAll = zn.concat(zr, [st.flood_levels.warning]);
  const zMin = Math.floor(Math.min(...zAll) - 0.6), zMax = Math.ceil(Math.max(...zAll) + 0.6);
  const xp2 = i => ml + i / 44 * pw, yp2 = z => mt + ph2 - (z - zMin) / Math.max(zMax - zMin, 0.5) * ph2;
  const ptsN = zn.map((z, i) => `${{xp2(i).toFixed(1)}},${{yp2(z).toFixed(1)}}`).join(" ");
  const ptsR = zr.map((z, i) => `${{xp2(i).toFixed(1)}},${{yp2(z).toFixed(1)}}`).join(" ");
  let svg2 = `<svg viewBox="0 0 ${{W}} ${{H2}}" width="100%">`;
  for (let k = 0; k <= 4; k++) {{
    const zv = zMin + (zMax - zMin) * k / 4;
    svg2 += `<line x1="${{ml}}" y1="${{yp2(zv)}}" x2="${{W-mr}}" y2="${{yp2(zv)}}" stroke="#eef2f7"/>`;
    svg2 += `<text x="${{ml-6}}" y="${{yp2(zv)+3.5}}" text-anchor="end" font-size="10" fill="#64748b">${{zv.toFixed(1)}}m</text>`;
  }}
  [1, 10, 20, 30, 40, 45].forEach(d => svg2 += `<text x="${{xp2(d-1).toFixed(1)}}" y="${{mt+ph2+15}}" text-anchor="middle" font-size="10" fill="#64748b">第${{d}}天</text>`);
  const yw = yp2(st.flood_levels.warning);
  if (yw >= mt && yw <= mt + ph2) svg2 += `<line x1="${{ml}}" y1="${{yw}}" x2="${{W-mr}}" y2="${{yw}}" stroke="#d97706" stroke-dasharray="5,3"/><text x="${{ml+6}}" y="${{yw-3}}" font-size="9.5" fill="#d97706">警戒 ${{st.flood_levels.warning}}m</text>`;
  svg2 += `<line x1="${{xp2(dIdx).toFixed(1)}}" y1="${{mt}}" x2="${{xp2(dIdx).toFixed(1)}}" y2="${{mt+ph2}}" stroke="#ef4444" stroke-width="1.3" opacity="0.6"/>`;
  svg2 += `<polyline points="${{ptsN}}" fill="none" stroke="#94a3b8" stroke-width="2" stroke-dasharray="5,3"/>`;
  svg2 += `<polyline points="${{ptsR}}" fill="none" stroke="#0284c7" stroke-width="2.6"/>`;
  svg2 += `<circle cx="${{xp2(dIdx).toFixed(1)}}" cy="${{yp2(zr[dIdx]).toFixed(1)}}" r="5" fill="#ef4444" stroke="#fff" stroke-width="1.6"/>`;
  svg2 += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph2}}" fill="none" stroke="#cbd5e1"/></svg>`;
  document.getElementById("dispHydroChart").innerHTML = svg2;
}}

// ================= v7.0 MODULE B: 6,575 天逐日 ML 消融与 CSV 在线批测引擎 =================
let ML_CUR_H = 1, CSV_DATA = null, LAST_CSV_EVAL = null;

function evalHydroMetricsJS(obs, sim) {{
  const n = obs.length;
  const mo = obs.reduce((a,b)=>a+b,0)/n, ms = sim.reduce((a,b)=>a+b,0)/n;
  let ssRes = 0, ssTot = 0, sAbs = 0, sMape = 0, cov = 0, vo = 0, vs = 0, sumO = 0, sumDiff = 0;
  let maxO = -1, idxO = 0, maxS = -1, idxS = 0;
  for (let i = 0; i < n; i++) {{
    const o = obs[i], s = sim[i], d = s - o;
    ssRes += d * d; ssTot += (o - mo) * (o - mo); sAbs += Math.abs(d);
    if (o > 1e-6) sMape += Math.abs(d) / o;
    cov += (o - mo) * (s - ms); vo += (o - mo) * (o - mo); vs += (s - ms) * (s - ms);
    sumO += o; sumDiff += (o - s);
    if (o > maxO) {{ maxO = o; idxO = i; }}
    if (s > maxS) {{ maxS = s; idxS = i; }}
  }}
  const nse = 1 - ssRes / Math.max(ssTot, 1e-12);
  const r = cov / Math.max(Math.sqrt(vo * vs), 1e-12);
  const alpha = Math.sqrt(vs / n) / Math.max(Math.sqrt(vo / n), 1e-12);
  const beta = ms / Math.max(mo, 1e-12);
  const kge = 1 - Math.sqrt((r - 1)**2 + (alpha - 1)**2 + (beta - 1)**2);
  const pbias = sumDiff / Math.max(sumO, 1e-12) * 100;
  const rmse = Math.sqrt(ssRes / n), mape = sMape / n * 100;
  const peakErr = (maxS - maxO) / Math.max(maxO, 1e-9) * 100, peakLag = idxS - idxO;
  const grade = nse >= 0.90 ? "甲级（极优）" : (nse >= 0.75 ? "乙级（优良）" : (nse >= 0.50 ? "丙级（合格）" : "需改进"));
  return {{ n, nse, kge, r, alpha, beta, pbias, rmse, mae: sAbs/n, mape, maxO, maxS, peakErr, peakLag, grade }};
}}

function renderMlBenchmark(h) {{
  ML_CUR_H = h;
  const b = V7.daily_benchmarks_2017_2020[String(h)];
  const hyb = b.hybrid_ensemble, gbd = b.gbdt_sklearn, per = b.persistence;
  document.getElementById("mlInsightBanner").innerHTML =
    `<strong>消融核心发现（h=${{h}}天，2017–2020 盲测 ${{b.test_days}} 天）：</strong>纯树模型 GBDT 在未见过的 2020 特大洪峰（83,400 m³/s）上因无法外推出现 <strong>${{gbd.peak_err_pct}}%</strong> 严重截断；采用 <strong>物理线性骨架 Ridge-Hydro + 有界残差 GBDT</strong> 后，盲测 <strong>NSE = ${{hyb.nse}}（${{hyb.grade}}）</strong>、<strong>KGE = ${{hyb.kge}}</strong>、RMSE 较持续性基线直降 <strong>${{((per.rmse-hyb.rmse)/per.rmse*100).toFixed(1)}}%</strong>，且 2020 极端洪峰误差精准控制在 <strong>${{hyb.peak_err_pct>=0?'+':''}}${{hyb.peak_err_pct}}%</strong>！`;

  const rows = [
    ["1. Persistence 持续性基线", b.persistence],
    ["2. AR-Physics 滞后退水", b.ar_physics],
    ["3. Ridge-Hydro 物理季节", b.ridge_hydro],
    ["4. GBDT (scikit-learn)", b.gbdt_sklearn],
    ["5. Hybrid 物理残差融合", b.hybrid_ensemble]
  ];
  document.getElementById("tblMlAblation").innerHTML = `
    <thead><tr><th>模型</th><th>NSE</th><th>KGE</th><th>RMSE</th><th>MAPE</th><th>2020洪峰误差</th><th>等级</th></tr></thead>
    <tbody>${{rows.map(([nm, m], i) => `<tr style="${{i===4?'background:#ecfdf5;font-weight:700;':''}}"><td>${{nm}}</td><td><strong>${{m.nse}}</strong></td><td>${{m.kge}}</td><td>${{m.rmse}}</td><td>${{m.mape_pct}}%</td><td style="color:${{Math.abs(m.peak_err_pct)>10?'#b91c1c':'#047857'}}">${{m.peak_err_pct>=0?'+':''}}${{m.peak_err_pct}}%</td><td>${{m.grade}}</td></tr>`).join("")}}</tbody>`;

  const repKey = `2020_flood_h${{h === 15 ? 7 : h}}`;
  const rep = V7.replay_events[repKey];
  document.getElementById("mlReplayTitle").textContent = `${{rep.title}}（Hybrid NSE=${{rep.metrics_hybrid.nse}} vs 持续性 ${{rep.metrics_pers.nse}}）`;
  renderDualHydroSvg("mlReplayChart", rep.dates, rep.obs_q, rep.pred_hybrid, rep.pred_pers, "大通实测流量", "物理-ML融合预测", "持续性基线");
}}

function renderDualHydroSvg(elId, dates, obs, sim, baseline, l1, l2, l3) {{
  const W = 740, H = 225, ml = 56, mr = 18, mt = 16, mb = 32, pw = W - ml - mr, ph = H - mt - mb;
  const all = obs.concat(sim, baseline || []);
  const yMin = Math.max(0, Math.floor(Math.min(...all) * 0.9 / 1000) * 1000);
  const yMax = Math.ceil(Math.max(...all) * 1.06 / 1000) * 1000;
  const xp = i => ml + i / Math.max(obs.length - 1, 1) * pw;
  const yp = v => mt + ph - (v - yMin) / Math.max(yMax - yMin, 100) * ph;
  const toPts = arr => arr.map((v, i) => `${{xp(i).toFixed(1)}},${{yp(v).toFixed(1)}}`).join(" ");
  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%">`;
  for (let k = 0; k <= 4; k++) {{
    const qv = yMin + (yMax - yMin) * k / 4;
    svg += `<line x1="${{ml}}" y1="${{yp(qv)}}" x2="${{W-mr}}" y2="${{yp(qv)}}" stroke="#eef2f7"/>`;
    svg += `<text x="${{ml-6}}" y="${{yp(qv)+3.5}}" text-anchor="end" font-size="9.6" fill="#64748b">${{(qv/10000).toFixed(1)}}万</text>`;
  }}
  [0, Math.floor(dates.length*0.25), Math.floor(dates.length*0.5), Math.floor(dates.length*0.75), dates.length-1].forEach(idx => {{
    if (dates[idx]) svg += `<text x="${{xp(idx).toFixed(1)}}" y="${{mt+ph+15}}" text-anchor="middle" font-size="9.5" fill="#64748b">${{dates[idx].slice(5)}}</text>`;
  }});
  if (baseline) svg += `<polyline points="${{toPts(baseline)}}" fill="none" stroke="#94a3b8" stroke-width="1.4" stroke-dasharray="4,3"/>`;
  svg += `<polyline points="${{toPts(obs)}}" fill="none" stroke="#0f172a" stroke-width="2.2"/>`;
  svg += `<polyline points="${{toPts(sim)}}" fill="none" stroke="#0284c7" stroke-width="2.1" stroke-dasharray="5,2"/>`;
  svg += `<rect x="${{ml}}" y="${{mt}}" width="${{pw}}" height="${{ph}}" fill="none" stroke="#cbd5e1"/>`;
  svg += `<text x="${{ml+8}}" y="${{mt+13}}" font-size="9.5" fill="#0f172a">━ ${{l1}}</text><text x="${{ml+108}}" y="${{mt+13}}" font-size="9.5" fill="#0284c7">┅ ${{l2}}</text>${{baseline?`<text x="${{ml+225}}" y="${{mt+13}}" font-size="9.5" fill="#64748b">┈ ${{l3}}</text>`:''}}</svg>`;
  document.getElementById(elId).innerHTML = svg;
}}

function parseDoy(dateStr) {{
  const m = String(dateStr).match(/(\\d{{4}})[-\\/](\\d{{1,2}})[-\\/](\\d{{1,2}})/);
  if (!m) return 180;
  const yr = +m[1], mo = +m[2], dy = +m[3];
  const md = [0,31,59,90,120,151,181,212,243,273,304,334];
  return (md[Math.max(0, Math.min(mo-1, 11))] || 0) + dy + (mo > 2 && yr % 4 === 0 ? 1 : 0);
}}

function runCsvEvaluation() {{
  if (!CSV_DATA || CSV_DATA.q.length < 25) {{
    document.getElementById("csvErrBanner").innerHTML = `<div class="err-chip">有效数据行数需 ≥ 25 天（含日期与流量两列），请检查 CSV 格式。</div>`;
    return;
  }}
  document.getElementById("csvErrBanner").innerHTML = "";
  const sid = document.getElementById("csvStation").value;
  const h = parseInt(document.getElementById("csvHorizon").value, 10) || 1;
  const modelH = V7.ridge_hydro_models[String(h)];
  const dates = CSV_DATA.dates, qRaw = CSV_DATA.q;
  const doys = dates.map(parseDoy);
  // 线性插补缺测值
  const qClean = qRaw.slice();
  for (let i = 0; i < qClean.length; i++) {{
    if (!isFinite(qClean[i]) || qClean[i] <= 0) qClean[i] = i > 0 ? qClean[i-1] : SMAP[sid].mean_q_m3s;
  }}
  // 若非大通站，先通过实测传递矩阵映射到等效大通尺度跑 Ridge-Hydro，再映射回本站
  const qDat = qClean.map(q => sid === "datong" ? q : transferFlowBetweenStations(sid, "datong", q));
  const evalDates = [], obs = [], sim = [], pers = [];
  for (let t = 15; t < qDat.length - h; t++) {{
    const q0 = qDat[t], q1 = qDat[t-1], q2 = qDat[t-2], q3 = qDat[t-3], q5 = qDat[t-5], q7 = qDat[t-7], q14 = qDat[t-14];
    const dq1 = q0 - q1, dq3 = (q0 - q3) / 3, ddq = (q0 - q1) - (q1 - q2);
    let s7 = 0, s15 = 0;
    for (let k = t - 6; k <= t; k++) s7 += qDat[k];
    for (let k = t - 14; k <= t; k++) s15 += qDat[k];
    const m7 = s7 / 7, m15 = s15 / 15, ratio15 = q0 / Math.max(m15, 1000);
    const a1 = 2 * Math.PI * doys[t + h] / 365.25, a2 = 4 * Math.PI * doys[t + h] / 365.25;
    const feats = [q0, q1, q2, q3, q5, q7, q14, dq1, dq3, ddq, m7, m15, ratio15, Math.sin(a1), Math.cos(a1), Math.sin(a2), Math.cos(a2)];
    let pDat = modelH.intercept;
    for (let j = 0; j < feats.length; j++) pDat += modelH.weights[j] * feats[j];
    pDat = Math.max(4000, Math.min(98000, pDat));
    const pSt = sid === "datong" ? pDat : transferFlowBetweenStations("datong", sid, pDat);
    evalDates.push(dates[t + h]);
    obs.push(qClean[t + h]);
    sim.push(pSt);
    pers.push(qClean[t]);
  }}
  const m = evalHydroMetricsJS(obs, sim), mP = evalHydroMetricsJS(obs, pers);
  const st = SMAP[sid];
  const yrCsv = parseInt((String(dates[0] || "2024").match(/(\\d{{4}})/) || [0, "2024"])[1], 10) || 2024;
  const overWarn = obs.filter(q => forwardStageExact(st, q, yrCsv, "mean", 0, "high").zHigh >= st.flood_levels.warning).length;
  // 基于上传的逐日实测流量直接执行逐日积分：累计径流量 (亿m³) & 逐日非线性积分输沙量 (亿t，消除年尺度 Jensen 聚合并差!)
  const totalRunoff100m = qClean.reduce((acc, q) => acc + q * SEC_DAY / 1e8, 0);
  const totalSed100mt = qClean.reduce((acc, q) => acc + evalSedimentV6(st, q * SEC_YEAR / 1e8, q, yrCsv).d10k / 10000.0, 0);
  LAST_CSV_EVAL = {{ sid, name: st.name, h, yrCsv, label: CSV_DATA.label, totalDays: qClean.length, totalRunoff100m, totalSed100mt, evalDates, obs, sim, m, mP, overWarn }};

  document.getElementById("csvKpis").innerHTML = `
    <div class="kpi"><div class="kl">纳什效率系数 NSE</div><div class="kv">${{m.nse.toFixed(4)}}</div><div class="ks">${{m.grade}}（持续性基线 ${{mP.nse.toFixed(4)}}）</div></div>
    <div class="kpi k-teal"><div class="kl">克林-古普塔 KGE</div><div class="kv">${{m.kge.toFixed(4)}}</div><div class="ks">r=${{m.r.toFixed(3)}} · α=${{m.alpha.toFixed(3)}} · β=${{m.beta.toFixed(3)}}</div></div>
    <div class="kpi k-indigo"><div class="kl">RMSE / MAPE</div><div class="kv">${{Math.round(m.rmse).toLocaleString()}}</div><div class="ks">m³/s · 相对误差 ${{m.mape.toFixed(2)}}% · PBIAS ${{m.pbias.toFixed(2)}}%</div></div>
    <div class="kpi k-amber"><div class="kl">洪峰误差 / 逐日积分水沙</div><div class="kv">${{m.peakErr>=0?'+':''}}${{m.peakErr.toFixed(2)}}%</div><div class="ks">${{qClean.length}}天积分来水 ${{totalRunoff100m.toFixed(1)}}亿m³ · 输沙 ${{totalSed100mt.toFixed(3)}}亿t</div></div>`;
  renderDualHydroSvg("csvChart", evalDates, obs, sim, pers, `实测流量 (${{CSV_DATA.label}})`, `Ridge-Hydro 提前${{h}}天预报`, "持续性基线");
  document.getElementById("csvExtraMeta").textContent = `有效评测样本 ${{m.n}} 天（全序列 ${{qClean.length}} 天逐日积分水量 ${{totalRunoff100m.toFixed(1)}} 亿m³、逐日积分输沙 ${{totalSed100mt.toFixed(3)}} 亿t、超警 ${{overWarn}} 天）· RMSE 较持续性基线改善 ${{((mP.rmse - m.rmse)/Math.max(mP.rmse,1)*100).toFixed(1)}}%。`;
}}

function loadBuiltinCsv(key) {{
  const ds = V7.sample_csv_datasets[key];
  if (!ds) return;
  document.getElementById("csvStation").value = "datong";
  CSV_DATA = {{ label: ds.label, dates: ds.dates, q: ds.q_obs }};
  runCsvEvaluation();
}}

document.querySelectorAll("#dispScenGrid .scen-card").forEach(c => c.addEventListener("click", () => {{
  document.querySelectorAll("#dispScenGrid .scen-card").forEach(x => x.classList.remove("active"));
  c.classList.add("active");
  DISP_SCEN = c.dataset.dscen;
  const sl = document.getElementById("dispCapSlider");
  if (DISP_SCEN === "flood_2020") {{
    sl.min = 38000; sl.max = 75000; sl.step = 1000; sl.value = 49000; DISP_CAP = 49000;
    document.getElementById("dispCapLabel").textContent = "三峡最大控泄流量上限";
    document.getElementById("dispMinHint").textContent = "38,000 (强拦蓄)";
    document.getElementById("dispMaxHint").textContent = "75,000 (无控泄天然态)";
  }} else {{
    sl.min = 5000; sl.max = 12000; sl.step = 500; sl.value = 8500; DISP_CAP = 8500;
    document.getElementById("dispCapLabel").textContent = "三峡枯季生态补水下泄流量";
    document.getElementById("dispMinHint").textContent = "5,000 (低基流)";
    document.getElementById("dispMaxHint").textContent = "12,000 (强力压咸)";
  }}
  document.getElementById("dispCapVal").textContent = `${{DISP_CAP.toLocaleString()}} m³/s`;
  runDispatchSim();
}}));
document.getElementById("dispCapSlider").addEventListener("input", e => {{
  DISP_CAP = +e.target.value;
  document.getElementById("dispCapVal").textContent = `${{DISP_CAP.toLocaleString()}} m³/s`;
  runDispatchSim();
}});
document.getElementById("dispDaySlider").addEventListener("input", e => {{
  DISP_DAY = +e.target.value; renderDispatchCharts();
}});
document.getElementById("dispPlayBtn").addEventListener("click", () => {{
  const btn = document.getElementById("dispPlayBtn");
  if (DISP_TIMER) {{ clearInterval(DISP_TIMER); DISP_TIMER = null; btn.textContent = "▶ 播放洪峰演进动画"; return; }}
  btn.textContent = "⏸ 暂停演进";
  DISP_DAY = 1;
  DISP_TIMER = setInterval(() => {{
    DISP_DAY = DISP_DAY >= 45 ? 1 : DISP_DAY + 1;
    document.getElementById("dispDaySlider").value = DISP_DAY;
    renderDispatchCharts();
  }}, 180);
}});
document.getElementById("dispExportBtn").addEventListener("click", () => {{
  if (!LAST_DISP) return;
  const d = LAST_DISP;
  const lines = [
    `# 长江三峡水库调度与 5 河段马斯京根演进报告`, ``,
    `- 场景：${{d.sc.name}}`, `- 三峡控泄/补水设定：${{DISP_CAP.toLocaleString()}} m³/s`,
    `- 最大占用/消耗库容：${{d.peakStor.toFixed(2)}} 亿m³`, ``,
    `| 控制站 | 天然最高水位(m) | 调度最高水位(m) | 压降(m) | 削峰率(%) |`, `| :---: | :---: | :---: | :---: | :---: |`,
    ...d.summary.map(s => `| ${{s.name}} | ${{s.maxZN.toFixed(2)}} | ${{s.maxZR.toFixed(2)}} | -${{s.dropM.toFixed(2)}} | -${{s.shavePct.toFixed(1)}}% |`)
  ];
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([lines.join("\\n")], {{type:"text/markdown;charset=utf-8"}})); a.download = `三峡调度演进报告_${{DISP_SCEN}}.md`; a.click();
}});

document.querySelectorAll("#mlHorChips .chip").forEach(c => c.addEventListener("click", () => {{
  document.querySelectorAll("#mlHorChips .chip").forEach(x => x.classList.remove("active"));
  c.classList.add("active"); renderMlBenchmark(+c.dataset.mlh);
}}));
document.getElementById("csvStation").addEventListener("change", runCsvEvaluation);
document.getElementById("csvHorizon").addEventListener("change", runCsvEvaluation);
document.getElementById("csvFileInput").addEventListener("change", e => {{
  const file = e.target.files[0]; if (!file) return;
  const rd = new FileReader();
  rd.onload = () => {{
    const lines = String(rd.result).trim().split(/\\r?\\n/);
    const dates = [], q = [];
    for (const ln of lines) {{
      const parts = ln.split(/[,;\\t]+/).map(s => s.trim());
      if (parts.length < 2) continue;
      const val = parseFloat(parts[1]);
      if (!isNaN(val) && val > 0) {{ dates.push(parts[0]); q.push(val); }}
    }}
    CSV_DATA = {{ label: file.name, dates, q }};
    runCsvEvaluation();
  }};
  rd.readAsText(file, "utf-8");
}});
document.getElementById("dlCsvTplBtn").addEventListener("click", () => {{
  const ds = V7.sample_csv_datasets.datong_2020_flood;
  const body = ["date,discharge", ...ds.dates.map((d, i) => `${{d}},${{ds.q_obs[i]}}`)].join("\\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([body], {{type:"text/csv;charset=utf-8"}})); a.download = "yangtze_datong_2020_template.csv"; a.click();
}});
document.getElementById("exportCsvResBtn").addEventListener("click", () => {{
  if (!LAST_CSV_EVAL) return;
  const e = LAST_CSV_EVAL;
  const body = ["date,obs_q_m3s,sim_q_m3s,err_pct", ...e.evalDates.map((d,i)=>`${{d}},${{e.obs[i].toFixed(1)}},${{e.sim[i].toFixed(1)}},${{((e.sim[i]-e.obs[i])/e.obs[i]*100).toFixed(2)}}`)].join("\\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([body], {{type:"text/csv;charset=utf-8"}})); a.download = `逐日模拟结果_${{e.name}}_h${{e.h}}d.csv`; a.click();
}});
document.getElementById("exportCsvReportBtn").addEventListener("click", () => {{
  if (!LAST_CSV_EVAL) return;
  const e = LAST_CSV_EVAL, m = e.m;
  const md = `# 长江水文逐日预报与水沙积分批量评测报告（${{e.name}} · h=${{e.h}}天）\\n\\n- 数据源：${{e.label}}（全序列 ${{e.totalDays}} 天，有效预报评测 ${{m.n}} 天）\\n- **逐日过程直接积分水量 / 输沙量（${{e.yrCsv}}年基准）**：**${{e.totalRunoff100m.toFixed(2)}} 亿m³** / **${{e.totalSed100mt.toFixed(4)}} 亿t**（消除年尺度汇总偏差）\\n- **NSE（纳什效率系数）**：${{m.nse.toFixed(4)}} — **${{m.grade}}**（持续性基线 ${{e.mP.nse.toFixed(4)}}）\\n- **KGE（克林-古普塔效率）**：${{m.kge.toFixed(4)}}（r=${{m.r.toFixed(3)}}, α=${{m.alpha.toFixed(3)}}, β=${{m.beta.toFixed(3)}}）\\n- **RMSE / MAPE / PBIAS**：${{m.rmse.toFixed(1)}} m³/s / ${{m.mape.toFixed(2)}}% / ${{m.pbias.toFixed(2)}}%\\n- **洪峰相对误差 / 峰现时差**：${{m.peakErr>=0?'+':''}}${{m.peakErr.toFixed(2)}}% / ${{m.peakLag>=0?'+':''}}${{m.peakLag}} 天（实测峰值 ${{Math.round(m.maxO).toLocaleString()}} m³/s，超警 ${{e.overWarn}} 天）`;
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([md], {{type:"text/markdown;charset=utf-8"}})); a.download = `水文精度评测报告_${{e.name}}_h${{e.h}}d.md`; a.click();
}});

document.querySelectorAll(".seg-btn").forEach(b => b.addEventListener("click", () => switchView(b.dataset.view)));
document.getElementById("yStation").addEventListener("change", e => selectStation(e.target.value));
document.getElementById("yYear").addEventListener("input", runYearCalc);
document.getElementById("yTide").addEventListener("change", runYearCalc);
document.getElementById("yN").addEventListener("input", runYearCalc);
document.getElementById("addObsBtn").addEventListener("click", () => {{
  const used = new Set(YEAR_OBS_ROWS.map(r=>r.type));
  const nextType = ["sediment","stage_annual","stage_high","q","annual_w"].find(t => !used.has(t)) || "stage_mean";
  YEAR_OBS_ROWS.push({{ type: nextType, val: "" }});
  renderYearObsRows();
}});

document.getElementById("fStation").addEventListener("change", e => {{ CURRENT_SID = e.target.value; renderRibbon(); reset2026Fcst(e.target.value); }});
document.querySelectorAll("#horChips .chip").forEach(c => c.addEventListener("click", () => {{
  document.querySelectorAll("#horChips .chip").forEach(x=>x.classList.remove("active"));
  c.classList.add("active"); FCST_HORIZON = parseInt(c.dataset.h, 10); runForecast();
}}));
document.querySelectorAll("#scenCards .scen-card").forEach(c => c.addEventListener("click", () => {{
  document.querySelectorAll("#scenCards .scen-card").forEach(x=>x.classList.remove("active"));
  c.classList.add("active"); FCST_SCEN = c.dataset.scen; FCST_ENSO = c.dataset.enso; runForecast();
}}));
document.getElementById("addFcstObsBtn").addEventListener("click", () => {{
  const minYr = Math.min(...FCST_OBS_ROWS.map(r=>+r.year||2026));
  FCST_OBS_ROWS.push({{ year: minYr - 1, type: "annual_w", val: "" }});
  renderFcstObsRows();
}});
document.getElementById("reset2026Btn").addEventListener("click", () => reset2026Fcst(document.getElementById("fStation").value));
["casSource","casQ","casYear"].forEach(id => document.getElementById(id).addEventListener("input", runCascade));

document.getElementById("openVerifyBtn").addEventListener("click", () => {{ renderVerifyModal(); document.getElementById("verifyModal").classList.add("open"); }});
document.getElementById("closeVerifyBtn").addEventListener("click", () => document.getElementById("verifyModal").classList.remove("open"));
document.getElementById("verifyModal").addEventListener("click", e => {{ if (e.target.id === "verifyModal") document.getElementById("verifyModal").classList.remove("open"); }});

document.getElementById("exportYearBtn").addEventListener("click", () => {{
  if (!LAST_YEAR_RES) return;
  const r = LAST_YEAR_RES.r;
  const md = r.isAnnualMode
    ? `# 长江${{r.st.full_name}}（${{r.year}}年 · 全年水文统计）简报\\n\\n- 年径流量：${{r.annualR.toFixed(1)}} 亿m³（年均流量 ${{Math.round(r.q).toLocaleString()}} m³/s，距平 ${{r.anomaly>=0?'+':''}}${{r.anomaly.toFixed(1)}}%）\\n- 水位（含 Jensen 修正）：年均 ${{r.jen.zAnnMean.toFixed(2)}}m · 枯季P10 ${{r.jen.zDryP10.toFixed(2)}}m · 汛期P90 ${{r.jen.zFloodP90.toFixed(2)}}m\\n- 泥沙（${{r.sed.era}}）：年输沙 ${{r.sed.wsFull.toFixed(4)}} 亿t，年均含沙 ${{r.sed.sAnnMean.toFixed(3)}} kg/m³\\n- 评估：${{r.flood.t}} · ${{r.eco.t}} · ${{r.salt.t}}`
    : `# 长江${{r.st.full_name}}（${{r.year}}年 · 单日/洪峰实时工况）简报\\n\\n- 瞬时流量：${{Math.round(r.q).toLocaleString()}} m³/s（日来水量 ${{r.dailyR.toFixed(3)}} 亿m³）\\n- 实时水位：高 ${{r.sf.zHigh.toFixed(2)}}m / 均 ${{r.sf.zMean.toFixed(2)}}m / 低 ${{r.sf.zLow.toFixed(2)}}m（警戒 ${{r.st.flood_levels.warning}}m）\\n- 水动力：流速 ${{r.vel.toFixed(2)}} m/s，比降 ${{r.slopeE5.toFixed(2)}}×10⁻⁵\\n- 瞬时泥沙：含沙 ${{r.sed.sInst.toFixed(3)}} kg/m³，日输沙 ${{r.sed.d10k.toFixed(1)}} 万t\\n- 评估：${{r.flood.t}} · ${{r.eco.t}} · ${{r.salt.t}}`;
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([md],{{type:"text/markdown;charset=utf-8"}})); a.download = `长江_${{r.st.name}}_${{r.year}}年.md`; a.click();
}});
document.getElementById("exportFcstBtn").addEventListener("click", () => {{
  if (!LAST_FCST_RES) return;
  const f = LAST_FCST_RES;
  const lines = [
    `# 长江${{f.st.full_name}} 未来预测简报（${{f.fcsts[0].year}}–${{f.fcsts[f.fcsts.length-1].year}}）`, ``,
    `- 情景：${{f.scen.label}} · ${{f.enso.label}}`, ``,
    `| 年份 | P50径流(亿m³) | 80%置信带 | 枯P10/年均/汛P90水位(m) | 平衡输沙(亿t) | 偏枯/偏丰概率 |`,
    `| :---: | :---: | :---: | :---: | :---: | :---: |`,
    ...f.fcsts.map(r => `| ${{r.year}} | **${{r.wP50.toFixed(1)}}** | ${{r.wP10.toFixed(1)}}~${{r.wP90.toFixed(1)}} | ${{r.zDry.toFixed(2)}}/${{r.zMean.toFixed(2)}}/${{r.zFlood.toFixed(2)}} | ${{r.wsP50.toFixed(3)}} | ${{r.pDrought.toFixed(1)}}%/${{r.pWet.toFixed(1)}}% |`)
  ];
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([lines.join("\\n")],{{type:"text/markdown;charset=utf-8"}})); a.download = `长江_${{f.st.name}}_${{f.fcsts[0].year}}起预测.md`; a.click();
}});

selectStation("datong");
runCascade();
runDispatchSim();
renderMlBenchmark(1);
loadBuiltinCsv("datong_2020_flood");
</script>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"已编译 v7.1 物理精化 + NOAA ONI + 逐日Log-Hybrid + CSV水沙积分版独立网站：{out_html}")
    return out_html


if __name__ == "__main__":
    build_site()
