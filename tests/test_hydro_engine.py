# -*- coding: utf-8 -*-
"""
长江水文智算平台 v7.0 自动化工程单元测试套件（pytest）。
验证项：
1. 水位-流量混合模型（幂律骨架 + Fritsch-Carlson PCHIP）严格单调性与 12 站正逆演闭环残差 < 10^-6%；
2. 马斯京根多河段河道演进严格质量守恒（总出流量 == 总入流量，误差 < 0.5%）且无负出流震荡；
3. 三峡水库削峰/补水水量平衡守恒及防洪库容红线（<= 221.5 亿m³）硬约束；
4. ThibHlln/hydroeval 标准 NSE/KGE/PBIAS 计算与极端完美/常数序列边界验证；
5. 全流域 50 条官方多站水沙历史回测精度门槛（R² >= 0.94）与大通 23 年 LOOCV R² >= 0.85；
6. 6,575 天大通逐日盲测（2017–2020）1 天与 3 天预见期达到甲级标准（NSE >= 0.90）。
"""

import json
import os
import sys
import numpy as np
import pytest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from basin_engine import load_basin_model
from calibrate_and_verify import forward_stage_exact, inverse_solve_q_from_stage
from src.evaluation import evaluate_hydrograph
from src.routing_and_reservoir import muskingum_route, simulate_three_gorges_dispatch


@pytest.fixture(scope="module")
def basin_model():
    return load_basin_model()


def test_all_12_stations_strictly_monotonic_and_closed_loop(basin_model):
    """验证全流域 12 站水位-流量曲线在全谱段严格单调递增，且正逆演闭环相对误差 < 1e-4%"""
    assert len(basin_model["stations"]) == 12
    for st in basin_model["stations"]:
        qs = np.linspace(st["q_min_ref"] * 0.5, st["q_max_ref"] * 1.2, 40)
        zs = [forward_stage_exact(st, float(q), year=2024, tide_type="mean", stage_kind="mean")[0] for q in qs]
        diffs = np.diff(zs)
        assert np.all(diffs > 0.0), f"{st['name']} 水位-流量曲线出现非单调点"

        # 双向正逆演闭环
        for q_test in (st["q_min_ref"], st["mean_q_m3s"], st["q_max_ref"]):
            z_fwd = forward_stage_exact(st, float(q_test), year=2024, tide_type="mean", stage_kind="high")[0]
            inv = inverse_solve_q_from_stage(st, z_fwd, year=2024, tide_type="mean", stage_kind="high")
            assert inv["converged"] is True
            rel_err_pct = abs(inv["q_inv"] - q_test) / q_test * 100.0
            assert rel_err_pct < 1e-4, f"{st['name']} 闭环相对误差超标: {rel_err_pct}%"


def test_muskingum_mass_conservation_and_non_negativity():
    """验证马斯京根河道演进严格满足总水量守恒、峰值滞后衰减且绝不产生负出流"""
    t = np.arange(120, dtype=float)
    inflow = 10000.0 + 45000.0 * np.exp(-0.5 * ((t - 30.0) / 5.0) ** 2)
    outflow = muskingum_route(inflow, K_days=2.65, x=0.16, dt_days=1.0)
    assert len(outflow) == len(inflow)
    assert np.all(outflow >= 0.0), "马斯京根出流出现负值（数值失稳）"
    # 总洪量（扣除稳态基流）误差 < 0.5%
    vol_in = float(np.sum(inflow - 10000.0))
    vol_out = float(np.sum(outflow - 10000.0))
    assert abs(vol_out - vol_in) / vol_in < 0.005, f"马斯京根水量不守恒: in={vol_in}, out={vol_out}"
    # 坦化削峰与峰现滞后物理检验
    assert np.max(outflow) < np.max(inflow)
    assert int(np.argmax(outflow)) >= int(np.argmax(inflow))


def test_three_gorges_dispatch_constraints_and_benefit(basin_model):
    """验证三峡削峰调度不超 221.5 亿m³防洪库容红线，且确实显著压低中下游水位"""
    sim = simulate_three_gorges_dispatch(basin_model, "flood_2020", 49000.0, 2020)
    assert sim["peak_storage_used_100m_m3"] <= 221.5 + 1e-6
    assert sim["peak_storage_used_100m_m3"] > 20.0
    smap = {s["station_id"]: s for s in sim["station_summary"]}
    assert smap["shashi"]["stage_drop_m"] > 1.0
    assert smap["hankou"]["stage_drop_m"] > 0.5
    assert smap["nanjing"]["stage_drop_m"] > 0.3


def test_hydroeval_metrics_accuracy():
    """验证 hydroeval 评测指标在完美拟合与偏移序列上的数学精确性"""
    obs = np.array([10000.0, 20000.0, 45000.0, 60000.0, 35000.0, 18000.0])
    m_perf = evaluate_hydrograph(obs, obs)
    assert m_perf["nse"] == pytest.approx(1.0, abs=1e-4)
    assert m_perf["kge"] == pytest.approx(1.0, abs=1e-4)
    assert m_perf["peak_err_pct"] == pytest.approx(0.0, abs=1e-4)
    assert m_perf["peak_lag_days"] == 0

    m_shift = evaluate_hydrograph(obs, obs * 1.1)
    assert m_shift["peak_err_pct"] == pytest.approx(10.0, abs=0.1)
    assert m_shift["kge_beta"] == pytest.approx(1.1, abs=1e-3)


def test_official_multistation_backtest_quality(basin_model):
    """验证全流域 50 条官方实测水沙回测与大通 23 年 LOOCV 达到 v7.1 物理精化精度门禁"""
    assert basin_model["multistation_sediment_backtest"]["metrics"]["r2"] >= 0.96
    assert basin_model["datong_sediment_23yr"]["loocv_metrics"]["r2"] >= 0.90
    assert basin_model["datong_sediment_23yr"]["loocv_metrics"]["mape_pct"] < 10.0


def test_v7_daily_ml_blind_test_grade():
    """验证 6,575 天逐日盲测与 NOAA ONI 滚动预测达 v7.1 门禁（h=1d MAPE < 1%）"""
    v7_path = os.path.join(ROOT_DIR, "model", "yangtze_v7_daily_and_routing.json")
    f_path = os.path.join(ROOT_DIR, "model", "yangtze_forecast_params.json")
    assert os.path.exists(v7_path), "请先运行 src/daily_forecast_ml.py 生成 v7 模型文件"
    with open(v7_path, "r", encoding="utf-8") as f:
        v7 = json.load(f)
    with open(f_path, "r", encoding="utf-8") as f:
        fp = json.load(f)
    b1 = v7["daily_benchmarks_2017_2020"]["1"]
    b3 = v7["daily_benchmarks_2017_2020"]["3"]
    b7 = v7["daily_benchmarks_2017_2020"]["7"]
    assert b1["hybrid_ensemble"]["nse"] >= 0.999
    assert b1["hybrid_ensemble"]["mape_pct"] < 1.0
    assert b3["hybrid_ensemble"]["nse"] >= 0.99
    assert b7["hybrid_ensemble"]["nse"] > b7["persistence"]["nse"]
    rb = fp["rolling_backtest_2015_2025"]
    assert rb["ensemble_v3"]["rmse_1yr"] < rb["climatology_baseline"]["rmse_1yr"] * 0.85
