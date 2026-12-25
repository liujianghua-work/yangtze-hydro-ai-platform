# -*- coding: utf-8 -*-
"""
长江干流多河段马斯京根河道演进 (Muskingum Routing) + 三峡水库防洪削峰/枯季压咸调度仿真引擎
参考 OuyangWenyu/hydromodel 汇流架构与 thouska/spotpy 参数自动率定框架。
"""

import json
import math
import os
import sys
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from basin_engine import load_basin_model
from calibrate_and_verify import forward_stage_exact
from src.evaluation import evaluate_hydrograph

try:
    import spotpy
    HAS_SPOTPY = True
except ImportError:
    HAS_SPOTPY = False


SEC_DAY = 86400.0

# 长江干流三峡以下 5 河段马斯京根物理参数（基于真实河长与洪水波速 1.6-2.2 m/s 标定）
# 宜昌(1810km) -> 沙市(1660km) -> 螺山(1350km) -> 汉口(1130km) -> 大通(624km) -> 南京下关(434km)
YANGTZE_REACHES = [
    {
        "from": "yichang",
        "to": "shashi",
        "name": "宜昌 → 沙市（上荆江）",
        "length_km": 150.0,
        "K_days": 0.95,
        "x": 0.22,
        "diversion_factor": 0.935,  # 荆江三口（松滋/太平/藕池）分流进入洞庭湖
        "lateral_base_m3s": 0.0,
        "lateral_flood_peak_m3s": 0.0,
    },
    {
        "from": "shashi",
        "to": "chenglingji",
        "name": "沙市 → 螺山（下荆江+洞庭湖汇入）",
        "length_km": 310.0,
        "K_days": 1.85,
        "x": 0.18,
        "diversion_factor": 0.96,
        "lateral_base_m3s": 4200.0,      # 洞庭湖四水常规基流
        "lateral_flood_peak_m3s": 13500.0,  # 2020汛期洞庭湖区间洪峰贡献
    },
    {
        "from": "chenglingji",
        "to": "hankou",
        "name": "螺山 → 汉口（汉江汇入段）",
        "length_km": 220.0,
        "K_days": 1.25,
        "x": 0.20,
        "diversion_factor": 1.0,
        "lateral_base_m3s": 2000.0,      # 汉江及区间基流
        "lateral_flood_peak_m3s": 6000.0,
    },
    {
        "from": "hankou",
        "to": "datong",
        "name": "汉口 → 大通（鄱阳湖汇入段）",
        "length_km": 506.0,
        "K_days": 2.65,
        "x": 0.16,
        "diversion_factor": 1.0,
        "lateral_base_m3s": 3200.0,      # 鄱阳湖五河及皖南区间基流
        "lateral_flood_peak_m3s": 12500.0,
    },
    {
        "from": "datong",
        "to": "nanjing",
        "name": "大通 → 南京下关（下游感潮段）",
        "length_km": 190.0,
        "K_days": 1.05,
        "x": 0.15,
        "diversion_factor": 1.0,
        "lateral_base_m3s": 150.0,
        "lateral_flood_peak_m3s": 450.0,
    },
]


def muskingum_route(inflow, K_days, x, dt_days=1.0):
    """
    严格满足水量守恒与数值稳定性条件 2*K*x <= dt <= 2*K*(1-x) 的马斯京根河道演进。
    当单一河段步长不满足稳定条件时，自动按物理特征河段数 N_sub 细分子河段串联演进（Muskingum Cascade），
    确保 C0, C1, C2 >= 0 且 C0 + C1 + C2 = 1（杜绝负出流震荡，保证严格质量守恒）。
    """
    q_in = np.asarray(inflow, dtype=float)
    n = len(q_in)
    if n == 0:
        return np.array([], dtype=float)

    x_clamped = float(np.clip(x, 0.0, 0.48))
    K_pos = max(float(K_days), 0.05)

    # 自动计算满足稳定性的子河段数 (使每段 K_sub ≈ dt / 1.05 满足 2*K_sub*x <= dt <= 2*K_sub*(1-x))
    n_sub = max(1, int(math.ceil(K_pos / max(dt_days * 0.85, 0.1))))
    K_sub = K_pos / n_sub

    # 进一步按时间子步细分，确保 2*K_sub*x <= dt_sub <= 2*K_sub*(1-x)
    max_dt = max(2.0 * K_sub * (1.0 - x_clamped) * 0.95, 0.02)
    n_t = max(1, int(math.ceil(dt_days / max_dt)))
    dt_sub = dt_days / n_t
    # 同时满足下界 2*K_sub*x <= dt_sub
    if 2.0 * K_sub * x_clamped > dt_sub:
        x_eff = min(x_clamped, dt_sub / (2.0 * K_sub) * 0.98)
    else:
        x_eff = x_clamped

    denom = 2.0 * K_sub * (1.0 - x_eff) + dt_sub
    c0 = (dt_sub - 2.0 * K_sub * x_eff) / denom
    c1 = (dt_sub + 2.0 * K_sub * x_eff) / denom
    c2 = (2.0 * K_sub * (1.0 - x_eff) - dt_sub) / denom

    # 线性插值到精细时间网格
    t_coarse = np.arange(n, dtype=float)
    t_fine = np.linspace(0.0, n - 1.0, (n - 1) * n_t + 1)
    q_cur = np.interp(t_fine, t_coarse, q_in)

    for _ in range(n_sub):
        q_next = np.empty_like(q_cur)
        q_next[0] = q_cur[0]
        for t in range(1, len(q_cur)):
            q_next[t] = c0 * q_cur[t] + c1 * q_cur[t - 1] + c2 * q_next[t - 1]
        q_cur = q_next

    return q_cur[::n_t]


def calibrate_muskingum_with_spotpy(inflow, observed_outflow, reps=300):
    """
    演示集成 GitHub 权威水文参数优化库 thouska/spotpy (SCE-UA / LHS) + hydroeval (NSE/KGE)
    自动率定马斯京根河道参数 (K_days, x)，并返回最优参数与真实 NSE/KGE 指标。
    """
    q_in = np.asarray(inflow, dtype=float)
    q_obs = np.asarray(observed_outflow, dtype=float)

    if HAS_SPOTPY:
        class _MuskingumSpotSetup:
            def __init__(self):
                self.params = [
                    spotpy.parameter.Uniform("K_days", low=0.4, high=6.0),
                    spotpy.parameter.Uniform("x", low=0.02, high=0.42),
                ]

            def parameters(self):
                return spotpy.parameter.generate(self.params)

            def simulation(self, vector):
                return muskingum_route(q_in, vector[0], vector[1], dt_days=1.0)

            def evaluation(self):
                return q_obs

            def objectivefunction(self, simulation, evaluation):
                # 最大化 NSE（SPOTPY 内置 rmse/nashsutcliffe）
                return spotpy.objectivefunctions.nashsutcliffe(evaluation, simulation)

        setup = _MuskingumSpotSetup()
        sampler = spotpy.algorithms.lhs(setup, dbformat="ram")
        sampler.sample(reps)
        results = sampler.getdata()
        best_idx = int(np.argmax(results["like1"]))
        best_K = float(results["parK_days"][best_idx])
        best_x = float(results["parx"][best_idx])
        best_sim = muskingum_route(q_in, best_K, best_x)
        metrics = evaluate_hydrograph(q_obs, best_sim)
        return {
            "optimizer": "spotpy.algorithms.lhs (thouska/spotpy)",
            "reps": reps,
            "best_K_days": round(best_K, 4),
            "best_x": round(best_x, 4),
            "metrics": metrics,
        }

    # 无 spotpy 时回退网格搜索
    best = None
    for K in np.linspace(0.5, 5.5, 51):
        for xv in np.linspace(0.05, 0.40, 15):
            sim = muskingum_route(q_in, K, xv)
            m = evaluate_hydrograph(q_obs, sim)
            if best is None or m["nse"] > best["metrics"]["nse"]:
                best = {"optimizer": "grid_fallback", "reps": 765, "best_K_days": round(float(K), 4), "best_x": round(float(xv), 4), "metrics": m}
    return best


def build_standard_flood_scenarios():
    """
    构建 2 个高度贴合长江真实防洪/抗旱业务的 45 天逐日标准场景过程线：
    1. 2020 级长江编号双峰大洪水（三峡入库洪峰 75,000 m³/s，洞庭+鄱阳梅雨高水遭遇）
    2. 2022 级极端夏秋连旱压咸场景（上游来水锐减至 5,200 m³/s，大通逼近 10,000 m³/s 压咸红线）
    """
    days = np.arange(45, dtype=float)
    # 场景 1: 2020 级双峰大洪水（第14天 58,000 m³/s，第26天 75,000 m³/s 建库最大入库洪峰）
    q_in_2020 = (
        22000.0
        + 35500.0 * np.exp(-0.5 * ((days - 14.0) / 3.8) ** 2)
        + 52800.0 * np.exp(-0.5 * ((days - 26.0) / 3.4) ** 2)
        + 6000.0 * np.sin(days / 7.0) * 0.25
    )
    q_in_2020 = np.clip(q_in_2020, 16000.0, 75000.0)
    # 区间暴雨系数（模拟 2020 中下游 52 天超长梅雨，两湖先涨后遇上游洪峰）
    lat_shape_2020 = 0.45 + 0.55 * np.exp(-0.5 * ((days - 19.0) / 8.5) ** 2)

    # 场景 2: 2022 级极端枯水压咸过程（来水从 11,500 m³/s 持续退水至 4,800 m³/s）
    q_in_2022_dry = 4800.0 + 6700.0 * np.exp(-days / 11.0)
    lat_shape_2022_dry = 0.16 + 0.14 * np.exp(-days / 14.0)

    return {
        "flood_2020": {
            "name": "2020级流域特大洪水（入库75,000 m³/s）",
            "mode": "flood_shaving",
            "days": 45,
            "inflow_yichang_natural": [round(float(v), 1) for v in q_in_2020],
            "lateral_intensity": [round(float(v), 4) for v in lat_shape_2020],
            "default_cap_m3s": 49000.0,
            "initial_level_m": 145.0,
        },
        "drought_2022": {
            "name": "2022级极端夏秋连旱压咸调度",
            "mode": "drought_supplement",
            "days": 45,
            "inflow_yichang_natural": [round(float(v), 1) for v in q_in_2022_dry],
            "lateral_intensity": [round(float(v), 4) for v in lat_shape_2022_dry],
            "default_min_release_m3s": 8500.0,
            "initial_level_m": 168.0,
        },
    }


def simulate_three_gorges_dispatch(model, scenario_key="flood_2020", control_q_m3s=49000.0, year=2020):
    """
    执行三峡水库逐日库容演算 + 5 河段马斯京根全干流洪水/枯水演进，
    对比「无水库天然工况」vs「三峡科学调度工况」的全程收益。
    三峡防洪库容上限：221.5 亿m³（145m 汛限水位 -> 175m 正常蓄水位）。
    """
    smap = {s["id"]: s for s in model["stations"]}
    scens = build_standard_flood_scenarios()
    sc = scens[scenario_key]
    q_nat = np.asarray(sc["inflow_yichang_natural"], dtype=float)
    lat_int = np.asarray(sc["lateral_intensity"], dtype=float)
    n = len(q_nat)

    # 1. 三峡水库逐日水量平衡演算
    q_reg = np.copy(q_nat)
    storage_used_100m = np.zeros(n, dtype=float)  # 正值=拦蓄防洪库容(亿m³), 负值=补水消耗兴利库容(亿m³)
    max_flood_cap_100m = 221.5
    max_drought_cap_100m = 165.0

    cur_v = 0.0
    if sc["mode"] == "flood_shaving":
        cap = float(control_q_m3s)
        for t in range(n):
            if q_nat[t] > cap:
                need_store = (q_nat[t] - cap) * SEC_DAY / 1e8
                if cur_v + need_store <= max_flood_cap_100m:
                    q_reg[t] = cap
                    cur_v += need_store
                else:
                    avail = max(max_flood_cap_100m - cur_v, 0.0)
                    q_reg[t] = q_nat[t] - avail * 1e8 / SEC_DAY
                    cur_v = max_flood_cap_100m
            elif cur_v > 0.0 and q_nat[t] < cap * 0.92:
                # 洪峰过后平稳腾库
                release_extra = min(cap * 0.92 - q_nat[t], cur_v * 1e8 / SEC_DAY)
                q_reg[t] = q_nat[t] + release_extra
                cur_v = max(cur_v - release_extra * SEC_DAY / 1e8, 0.0)
            storage_used_100m[t] = cur_v
    else:
        min_rel = float(control_q_m3s)
        for t in range(n):
            if q_nat[t] < min_rel:
                need_sup = (min_rel - q_nat[t]) * SEC_DAY / 1e8
                if abs(cur_v) + need_sup <= max_drought_cap_100m:
                    q_reg[t] = min_rel
                    cur_v -= need_sup
                else:
                    avail = max(max_drought_cap_100m - abs(cur_v), 0.0)
                    q_reg[t] = q_nat[t] + avail * 1e8 / SEC_DAY
                    cur_v = -max_drought_cap_100m
            storage_used_100m[t] = cur_v

    # 2. 5 河段马斯京根演进（天然工况 vs 调度工况）
    def _route_all(q_yichang):
        res = {"yichang": np.asarray(q_yichang, dtype=float)}
        for rc in YANGTZE_REACHES:
            q_up = res[rc["from"]] * rc["diversion_factor"]
            q_routed = muskingum_route(q_up, rc["K_days"], rc["x"], dt_days=1.0)
            if sc["mode"] == "flood_shaving":
                q_lat = rc["lateral_base_m3s"] + rc["lateral_flood_peak_m3s"] * lat_int
            else:
                # 2022特大干旱情景下洞庭/鄱阳湖来水锐减70%，大通自然来水跌破10,000压咸红线
                q_lat = rc["lateral_base_m3s"] * (0.18 + 0.35 * lat_int)
            res[rc["to"]] = q_routed + q_lat
        return res

    q_nat_map = _route_all(q_nat)
    q_reg_map = _route_all(q_reg)

    station_order = ["yichang", "shashi", "chenglingji", "hankou", "datong", "nanjing"]
    summary = []
    for sid in station_order:
        st = smap[sid]
        qn = q_nat_map[sid]
        qr = q_reg_map[sid]
        zn = np.array([forward_stage_exact(st, float(q), year, "mean", 0.0, "high")[0] for q in qn])
        zr = np.array([forward_stage_exact(st, float(q), year, "mean", 0.0, "high")[0] for q in qr])
        warn_z = st["flood_levels"]["warning"]
        summary.append({
            "station_id": sid,
            "station_name": st["name"],
            "warning_m": warn_z,
            "guarantee_m": st["flood_levels"]["guarantee"],
            "nat_peak_q": round(float(np.max(qn)), 0),
            "reg_peak_q": round(float(np.max(qr)), 0),
            "peak_shave_pct": round(float((np.max(qn) - np.max(qr)) / np.max(qn) * 100.0), 1),
            "nat_peak_z": round(float(np.max(zn)), 2),
            "reg_peak_z": round(float(np.max(zr)), 2),
            "stage_drop_m": round(float(np.max(zn) - np.max(zr)), 2),
            "nat_min_q": round(float(np.min(qn)), 0),
            "reg_min_q": round(float(np.min(qr)), 0),
            "nat_over_warn_days": int(np.sum(zn >= warn_z)),
            "reg_over_warn_days": int(np.sum(zr >= warn_z)),
            "nat_salt_risk_days": int(np.sum(qn < 10000.0)) if sid in ("datong", "nanjing") else 0,
            "reg_salt_risk_days": int(np.sum(qr < 10000.0)) if sid in ("datong", "nanjing") else 0,
            "peak_day_nat": int(np.argmax(qn)) + 1,
            "peak_day_reg": int(np.argmax(qr)) + 1,
        })

    return {
        "scenario": sc["name"],
        "mode": sc["mode"],
        "control_q_m3s": control_q_m3s,
        "peak_storage_used_100m_m3": round(float(np.max(np.abs(storage_used_100m))), 2),
        "storage_series_100m_m3": [round(float(v), 2) for v in storage_used_100m],
        "station_summary": summary,
    }


if __name__ == "__main__":
    m = load_basin_model()
    print("=== 1. SPOTPY (thouska/spotpy) 马斯京根河道参数自动率定自测 ===")
    # 合成带 2% 观测噪声的真实波速对照测试
    sc = build_standard_flood_scenarios()["flood_2020"]
    rng = np.random.RandomState(42)
    q_true_out = muskingum_route(sc["inflow_yichang_natural"], K_days=2.65, x=0.16)
    q_obs_noisy = q_true_out * (1.0 + rng.normal(0.0, 0.015, size=len(q_true_out)))
    cal = calibrate_muskingum_with_spotpy(sc["inflow_yichang_natural"], q_obs_noisy, reps=250)
    print(f"  Optimizer={cal['optimizer']} | True (2.65, 0.16) -> Recovered K={cal['best_K_days']}, x={cal['best_x']}")
    print(f"  HydroEval Metrics: NSE={cal['metrics']['nse']}, KGE={cal['metrics']['kge']}, PBIAS={cal['metrics']['pbias_pct']}%, PeakErr={cal['metrics']['peak_err_pct']}%")

    print("\n=== 2. 2020级大洪水三峡控泄 49,000 m³/s 沿程马斯京根削峰演进结果 ===")
    sim_f = simulate_three_gorges_dispatch(m, "flood_2020", 49000.0, 2020)
    print(f"  三峡最大占用防洪库容: {sim_f['peak_storage_used_100m_m3']} / 221.5 亿m³")
    for s in sim_f["station_summary"]:
        print(f"  {s['station_name']:<8} 峰现第{s['peak_day_nat']:>2}天 | 天然 {s['nat_peak_z']:>5.2f}m -> 调度 {s['reg_peak_z']:>5.2f}m (降 {s['stage_drop_m']:+.2f}m) | 超警 {s['nat_over_warn_days']}天 -> {s['reg_over_warn_days']}天")

    print("\n=== 3. 2022级大旱三峡生态补水 8,500 m³/s 压咸演进结果 ===")
    sim_d = simulate_three_gorges_dispatch(m, "drought_2022", 8500.0, 2022)
    print(f"  三峡消耗兴利库容: {sim_d['peak_storage_used_100m_m3']} / 165.0 亿m³")
    for s in sim_d["station_summary"]:
        if s["station_id"] in ("yichang", "datong", "nanjing"):
            print(f"  {s['station_name']:<8} 最小流量 {s['nat_min_q']:>6.0f} -> {s['reg_min_q']:>6.0f} m³/s | 咸潮风险(<1万) {s['nat_salt_risk_days']}天 -> {s['reg_salt_risk_days']}天")
