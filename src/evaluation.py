# -*- coding: utf-8 -*-
"""
水文行业标准精度评测模块：
集成 GitHub 权威水文评测库 ThibHlln/hydroeval（NSE / KGE / PBIAS / RMSE），
并补充水利防洪业务核心指标：洪峰相对误差（Peak Error %）与峰现时间误差（Peak Timing Error, days）。
"""

import math
import numpy as np

try:
    import hydroeval as he
    HAS_HYDROEVAL = True
except ImportError:
    HAS_HYDROEVAL = False


def evaluate_hydrograph(obs, sim):
    """
    计算完整水文过程线评测指标套件：
    - NSE: 纳什效率系数 (Nash-Sutcliffe Efficiency, 越接近 1 越好, >0.75 为甲级/优秀)
    - KGE: 克林-古普塔效率系数及三分解分量 (r 相关性, alpha 变差比, beta 均值比)
    - PBIAS (%): 水量总偏差百分比 (绝对值 <10% 为优秀)
    - RMSE / MAE / MAPE (%)
    - peak_err_pct (%): 洪峰流量相对误差
    - peak_lag_days (天): 模拟洪峰相对实测洪峰的峰现时差
    """
    o = np.asarray(obs, dtype=float)
    s = np.asarray(sim, dtype=float)
    mask = np.isfinite(o) & np.isfinite(s)
    o, s = o[mask], s[mask]
    n = len(o)
    if n < 2:
        raise ValueError("有效样本数不足 2，无法计算水文过程线指标")

    if HAS_HYDROEVAL:
        nse_val = float(he.evaluator(he.nse, s, o)[0])
        kge_arr = he.evaluator(he.kge, s, o)
        kge_val = float(kge_arr[0][0])
        kge_r = float(kge_arr[1][0])
        kge_alpha = float(kge_arr[2][0])
        kge_beta = float(kge_arr[3][0])
        pbias_val = float(he.evaluator(he.pbias, s, o)[0])
        rmse_val = float(he.evaluator(he.rmse, s, o)[0])
    else:
        mo = float(np.mean(o))
        ms = float(np.mean(s))
        so = float(np.std(o))
        ss = float(np.std(s))
        nse_val = 1.0 - float(np.sum((s - o) ** 2)) / max(float(np.sum((o - mo) ** 2)), 1e-12)
        kge_r = float(np.corrcoef(o, s)[0, 1]) if (so > 1e-12 and ss > 1e-12) else 0.0
        kge_alpha = ss / max(so, 1e-12)
        kge_beta = ms / max(mo, 1e-12)
        kge_val = 1.0 - math.sqrt((kge_r - 1.0) ** 2 + (kge_alpha - 1.0) ** 2 + (kge_beta - 1.0) ** 2)
        pbias_val = float(np.sum(o - s) / max(np.sum(o), 1e-12) * 100.0)
        rmse_val = float(np.sqrt(np.mean((s - o) ** 2)))

    mae_val = float(np.mean(np.abs(s - o)))
    nz = np.abs(o) > 1e-9
    mape_val = float(np.mean(np.abs((s[nz] - o[nz]) / o[nz])) * 100.0) if np.any(nz) else 0.0

    # 洪峰误差与峰现时差
    idx_o = int(np.argmax(o))
    idx_s = int(np.argmax(s))
    peak_o = float(o[idx_o])
    peak_s = float(s[idx_s])
    peak_err_pct = (peak_s - peak_o) / max(abs(peak_o), 1e-9) * 100.0
    peak_lag_days = int(idx_s - idx_o)

    # 水文预报规范评定等级（参考 GB/T 22482-2008 水文情报预报规范）
    if nse_val >= 0.90:
        grade = "甲级（极优）"
    elif nse_val >= 0.75:
        grade = "乙级（优良）"
    elif nse_val >= 0.50:
        grade = "丙级（合格）"
    else:
        grade = "需改进"

    return {
        "n": int(n),
        "backend": "hydroeval" if HAS_HYDROEVAL else "numpy_fallback",
        "nse": round(nse_val, 4),
        "kge": round(kge_val, 4),
        "kge_r": round(kge_r, 4),
        "kge_alpha": round(kge_alpha, 4),
        "kge_beta": round(kge_beta, 4),
        "pbias_pct": round(pbias_val, 2),
        "rmse": round(rmse_val, 2),
        "mae": round(mae_val, 2),
        "mape_pct": round(mape_val, 2),
        "obs_peak": round(peak_o, 1),
        "sim_peak": round(peak_s, 1),
        "peak_err_pct": round(peak_err_pct, 2),
        "peak_lag_days": peak_lag_days,
        "grade": grade,
    }
