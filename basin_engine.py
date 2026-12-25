# -*- coding: utf-8 -*-
"""
长江全流域 12 站统一正向推算 / 逆向反演 / 沿程联动演算引擎（零第三方依赖）。
供 server.py REST API 与命令行工具共同调用。
"""

import json
import math
import os

from calibrate_and_verify import (
    G, RHO, SEC_DAY, SEC_MONTH, SEC_YEAR, TIDE_FACTORS,
    annual_mean_stage_jensen, forward_stage_exact, inverse_solve_q_from_stage,
    predict_station_sediment_v6, run_basin_calibration,
)


def load_basin_model():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base_dir, "model", "yangtze_basin_model.json")
    if not os.path.exists(path):
        return run_basin_calibration()
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_station_map(model):
    return {s["id"]: s for s in model["stations"]}


def _eval_station_sediment(st, annual_r_100m, q_m3s, year, datong_23yr):
    mean_q = st["mean_q_m3s"]
    w_mean = mean_q * SEC_YEAR / 1e8
    in_band = (0.42 * w_mean) <= annual_r_100m <= (1.75 * w_mean)
    era, ws_full = predict_station_sediment_v6(st, datong_23yr, annual_r_100m, year)
    _, ws_mean = predict_station_sediment_v6(st, datong_23yr, w_mean, year)
    ws_ann = ws_full if in_band else None

    s0 = (ws_mean / w_mean) * 1000.0
    s_inst = s0 * ((q_m3s / mean_q) ** 0.95)
    s_annual_mean = (ws_full / annual_r_100m) * 1000.0 if annual_r_100m > 0 else s_inst
    qs = q_m3s * s_inst
    daily_10k = qs * SEC_DAY / 1e7
    return {
        "era_label": era,
        "in_annual_band": in_band,
        "annual_sediment_100m_t": round(ws_ann, 4) if ws_ann is not None else None,
        "annual_sediment_full_100m_t": ws_full,
        "sediment_conc_kg_m3": round(s_inst, 4),
        "annual_sediment_conc_kg_m3": round(s_annual_mean, 4),
        "sediment_rate_kg_s": round(qs, 1),
        "daily_sediment_10k_t": round(daily_10k, 2),
        "ws_mean_ref": ws_mean,
        "w_mean_ref": w_mean,
    }


def forward_station(model, station_id, q_m3s, year=2024, tide_type="mean", manning_n=None, surge_m=0.0):
    smap = get_station_map(model)
    if station_id not in smap:
        raise ValueError(f"未知站点：{station_id}")
    if q_m3s <= 0:
        raise ValueError("来水流量 Q 必须大于 0")
    st = smap[station_id]
    n_val = st["manning_n_default"] if manning_n is None else float(manning_n)
    tide_info = TIDE_FACTORS.get(tide_type, TIDE_FACTORS["mean"])

    # 1. 水资源量（严格解析计算）
    daily_r = q_m3s * SEC_DAY / 1e8
    month_r = q_m3s * SEC_MONTH / 1e8
    annual_r = q_m3s * SEC_YEAR / 1e8
    mean_q = st["mean_q_m3s"]
    anomaly_pct = (q_m3s - mean_q) / mean_q * 100.0
    modulus = q_m3s / st["basin_area_km2"] * 1000.0
    depth_mm = (annual_r * 1e8) / (st["basin_area_km2"] * 1e6) * 1000.0

    # 2. 水位与潮汐
    z_high, z_mean, z_low, dz_act = forward_stage_exact(st, q_m3s, year, tide_type, surge_m, "high")
    offset = st.get("wusong_offset_m", 0.0)
    fl = st["flood_levels"]
    m_warn = fl["warning"] - z_high
    m_guar = fl["guarantee"] - z_high

    # 3. 断面一维水动力学
    cg = st["channel_geom"]
    dz_ref = max(z_mean - cg["z_ref"], -0.8)
    width = cg["b0"] + 2.0 * cg["ms"] * dz_ref
    area = cg["a_ref"] + cg["b0"] * dz_ref + cg["ms"] * (dz_ref ** 2)
    h_mean = area / width
    rh = area / (width + 2.0 * h_mean)
    vel = q_m3s / area
    fr = vel / math.sqrt(G * h_mean)
    slope = (n_val * vel / (rh ** (2.0 / 3.0))) ** 2
    shear = RHO * G * rh * slope
    power = RHO * G * q_m3s * slope / 1000.0

    # 4. 泥沙通量
    sed = _eval_station_sediment(st, annual_r, q_m3s, year, model["datong_sediment_18yr"])

    # 5. 安全评估
    if z_high >= fl["guarantee"]:
        flood = {"title": "红色 · 超保证水位", "level": "danger", "detail": f"超保证水位 {z_high - fl['guarantee']:+.2f} m"}
    elif z_high >= fl["warning"]:
        flood = {"title": "橙色 · 超警戒水位", "level": "warning", "detail": f"超警戒水位 {z_high - fl['warning']:+.2f} m"}
    elif z_high >= fl["defense"]:
        flood = {"title": "黄色 · 超设防水位", "level": "caution", "detail": f"超设防水位 {z_high - fl['defense']:+.2f} m"}
    else:
        flood = {"title": "绿色 · 防汛安全", "level": "safe", "detail": f"低于警戒水位 {m_warn:.2f} m"}

    tennant = q_m3s / mean_q * 100.0
    if q_m3s < st["eco_min_q_m3s"]:
        eco = {"title": "红色 · 低于生态红线", "level": "danger", "detail": f"低于控制基流 {st['eco_min_q_m3s']:,} m³/s（占多年均值 {tennant:.1f}%）"}
    elif tennant < 40.0:
        eco = {"title": "黄色 · 偏枯基流状态", "level": "caution", "detail": f"满足最小生态基流，占多年均值 {tennant:.1f}%"}
    elif tennant <= 220.0:
        eco = {"title": "绿色 · 优良生态水文区间", "level": "safe", "detail": f"占多年均值 {tennant:.1f}%"}
    else:
        eco = {"title": "蓝色 · 洪峰高动能冲刷", "level": "info", "detail": f"占多年均值 {tennant:.1f}%，流速大需关注护岸"}

    if st["id"] in ("datong", "nanjing", "xuliujing"):
        if q_m3s < 10000:
            salt = {"title": "极高风险 · 强烈压咸需求", "level": "danger", "detail": "下游入海流量 < 10,000 m³/s，河口咸潮入侵风险剧增"}
        elif q_m3s < 13000:
            salt = {"title": "高风险 · 防范口门咸潮", "level": "warning", "detail": "10,000–13,000 m³/s，大潮/北风易致氯度超标"}
        else:
            salt = {"title": "低风险 · 径流压咸充足", "level": "safe", "detail": "下泄径流充足，可有效压制盐水楔上溯"}
    else:
        salt = {"title": "非感潮河段（无咸潮）", "level": "info", "detail": f"距长江口 {st['dist_to_estuary_km']} km，以径流防洪与发电航运调度为主"}

    return {
        "station": {
            "id": st["id"], "name": st["name"], "full_name": st["full_name"],
            "segment": st["segment"], "province": st["province"],
            "dist_to_estuary_km": st["dist_to_estuary_km"], "basin_area_km2": st["basin_area_km2"],
            "datum_name": st["datum_name"], "is_tidal": st["is_tidal"],
        },
        "input": {"q_m3s": round(q_m3s, 2), "year": year, "tide_type": tide_type, "tide_label": tide_info["label"], "manning_n": n_val, "surge_m": surge_m},
        "water_resources": {
            "daily_runoff_100m_m3": round(daily_r, 3),
            "monthly_runoff_100m_m3": round(month_r, 1),
            "annual_runoff_100m_m3": round(annual_r, 1),
            "anomaly_pct": round(anomaly_pct, 1),
            "runoff_modulus_L_s_km2": round(modulus, 2),
            "runoff_depth_mm_yr": round(depth_mm, 1),
        },
        "stage_and_tide": {
            "z_mean_m": round(z_mean, 2),
            "z_high_m": round(z_high, 2),
            "z_low_m": round(z_low, 2),
            "z_high_1985_m": round(z_high - offset, 2),
            "tidal_range_m": round(dz_act, 2),
            "margin_warning_m": round(m_warn, 2),
            "margin_guarantee_m": round(m_guar, 2),
        },
        "hydraulics": {
            "width_m": round(width, 1),
            "area_m2": round(area, 0),
            "mean_depth_m": round(h_mean, 2),
            "hydraulic_radius_m": round(rh, 2),
            "velocity_m_s": round(vel, 2),
            "froude_number": round(fr, 3),
            "energy_slope_e5": round(slope * 1e5, 2),
            "bed_shear_stress_pa": round(shear, 2),
            "stream_power_mw_km": round(power, 2),
        },
        "sediment": {
            "era_label": sed["era_label"],
            "in_annual_band": sed["in_annual_band"],
            "annual_sediment_100m_t": sed["annual_sediment_100m_t"],
            "sediment_conc_kg_m3": sed["sediment_conc_kg_m3"],
            "sediment_rate_kg_s": sed["sediment_rate_kg_s"],
            "daily_sediment_10k_t": sed["daily_sediment_10k_t"],
        },
        "assessments": {"flood": flood, "ecology": eco, "saltwater": salt},
    }


def inverse_station(model, station_id, mode="stage", target_value=8.70, stage_kind="high", year=2024, tide_type="mean", manning_n=None, surge_m=0.0):
    """
    逆向反演 + 正向回代闭环验证：
    - mode='stage'：已知实测水位 -> 60轮高精度二分反演来水量 Q -> 正向回代计算全套水文指标与闭环残差
    - mode='sediment'：已知实测年输沙量(亿吨) -> 逆算年径流量 W 与平均流量 Q -> 正向回代闭环验证
    """
    smap = get_station_map(model)
    st = smap[station_id]

    if mode == "stage":
        inv = inverse_solve_q_from_stage(st, float(target_value), year, tide_type, surge_m, stage_kind)
        if not inv["converged"]:
            return {"ok": False, "error": inv["error"], "valid_range": inv["valid_z_range"]}
        fwd = forward_station(model, station_id, inv["q_inv"], year, tide_type, manning_n, surge_m)
        return {
            "ok": True,
            "mode": "stage",
            "target_value": float(target_value),
            "stage_kind": stage_kind,
            "inverted_q_m3s": round(inv["q_inv"], 2),
            "recheck_value": round(inv["z_recheck"], 6),
            "closed_loop_residual": inv["residual_m"],
            "iterations": inv["iterations"],
            "forward_recheck": fwd,
        }
    else:
        # 由实测年输沙量 Ws (亿吨) 逆算年径流量 W (亿m3)
        ws_target = float(target_value)
        if ws_target <= 0:
            return {"ok": False, "error": "年输沙量必须大于 0 亿吨"}
        mean_q = st["mean_q_m3s"]
        w_mean = mean_q * SEC_YEAR / 1e8
        lo, hi = w_mean * 0.25, w_mean * 2.5
        for it in range(1, 65):
            mid = 0.5 * (lo + hi)
            q_mid = mid * 1e8 / SEC_YEAR
            sd = _eval_station_sediment(st, mid, q_mid, year, model["datong_sediment_18yr"])
            ws_mid = sd["annual_sediment_full_100m_t"]
            if abs(ws_mid - ws_target) < 1e-8:
                lo = hi = mid
                break
            if ws_mid < ws_target:
                lo = mid
            else:
                hi = mid
        w_inv = 0.5 * (lo + hi)
        q_inv = w_inv * 1e8 / SEC_YEAR
        fwd = forward_station(model, station_id, q_inv, year, tide_type, manning_n, surge_m)
        return {
            "ok": True,
            "mode": "sediment",
            "target_value": ws_target,
            "inverted_annual_runoff_100m_m3": round(w_inv, 2),
            "inverted_q_m3s": round(q_inv, 2),
            "recheck_value": round(ws_mid, 6),
            "closed_loop_residual": abs(ws_mid - ws_target),
            "iterations": it,
            "forward_recheck": fwd,
        }


def cascade_basin(model, source_station_id, q_m3s, year=2024, tide_type="mean", surge_m=0.0):
    """全流域 12 站沿程水量平衡联动推演（江源直门达 -> 河口徐六泾）"""
    smap = get_station_map(model)
    src = smap[source_station_id]
    ratio = float(q_m3s) / float(src["mean_q_m3s"])
    rows = []
    for st in model["stations"]:
        q_i = max(st["mean_q_m3s"] * ratio, st["q_min_ref"] * 0.35)
        res = forward_station(model, st["id"], q_i, year=year, tide_type=tide_type, surge_m=surge_m if st["is_tidal"] else 0.0)
        rows.append(res)
    return {
        "source_station_id": source_station_id,
        "source_station_name": src["name"],
        "source_q_m3s": round(float(q_m3s), 1),
        "basin_flow_ratio_pct": round(ratio * 100.0, 1),
        "year": year,
        "stations": rows,
    }
