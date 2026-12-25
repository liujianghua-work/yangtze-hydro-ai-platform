# 长江全流域水文资源智算与洪水演进调度平台（Yangtze Hydro v7.1）

[![Tests](https://img.shields.io/badge/pytest-6%20passed-brightgreen)]()
[![HydroEval](https://img.shields.io/badge/1d%20Blind%20NSE-0.9995%20(MAPE%200.84%25)-blue)]()
[![Basin Backtest](https://img.shields.io/badge/12%20Stations%20Sediment%20R%C2%B2-0.9632-teal)]()
[![NOAA ONI](https://img.shields.io/badge/NOAA%20ONI%20Rolling%20RMSE--20%25-orange)]()
[![Python](https://img.shields.io/badge/Python-3.7%2B-blue)]()

面向长江干流全长 6,300 km 12 座国家控制水文站（**直门达 → 向家坝/屏山 → 重庆寸滩 → 湖北宜昌 → 湖北沙市 → 湖北监利 → 螺山/城陵矶 → 武汉汉口 → 九江/湖口 → 安徽大通 → 南京下关 → 江阴/徐六泾**）的一体化水文水资源计算、动态洪水演进、三峡削峰/压咸调度仿真与逐日实测验证平台。

> **在线体验地址（国内免 VPN 直连）**：`https://modelscope.cn/studios/pioggia/changjiang-hydro-luxx`

---

## 一、 核心工程模块与亮点

| 模块 | 核心算法与物理机理 | 验证精度（全部基于权威公开实测） |
| :--- | :--- | :--- |
| **1. 指定年份单/多源水文同化** | 幂律骨架 + Fritsch-Carlson 单调保形 PCHIP 复式断面残差 + 2003–2025 河床冲刷演进 + 6,575 天实测分布 **Jensen 凹函数年均水位修正** + **三峡 135/156/175m + 白鹤滩过渡斜坡 + 起动阈值 $W_0$ 泥沙模型** | 12 站水位 LOOCV **`0.012–0.224 m`**；300 点闭环残差 `< 10⁻⁶%`；全流域 50 条跨站官方水沙回测 **$R^2 = 0.9632$**（MAPE 13.33%）；大通 23 年 LOOCV **$R^2 = 0.9109$（MAPE `9.35%`，2025 盲测 `-6.2%`）** |
| **2. 洪水演进与三峡调度仿真** | 5 河段稳定子步串联 **马斯京根河道演进（Muskingum Cascade）** + 三峡 `221.5 亿m³` 防洪库容水量平衡演算 + `thouska/spotpy` 自动参数率定 | SPOTPY 自动率定回测 **NSE = `0.9987` / KGE = `0.9927`**；2020 级洪峰控泄 49,000 模拟南京 `10.38 m`（实测 `10.39 m`，误差 **`0.10%`**） |
| **3. 6,575 天逐日预测 & CSV 水沙批测** | 对比 Persistence / AR-Physics / Ridge-Hydro / GBDT / **对数距平与物理引导残差融合（Log-Hybrid / Ridge-Hybrid）**；支持上传任意逐日 CSV 自动完成 **NSE/KGE 校验 + 逐日积分水量/输沙量计算** 与工程报告导出 | 2017–2020（1,461 天盲测，含 2020 洪峰 83,400）：1 天 **NSE `0.9995` / MAPE `0.84%`**（`<1%`）；3 天 **NSE `0.9944` (2.66%)**；7 天 **NSE `0.9615` (6.84%)**；15 天 **NSE `0.8479`** |
| **4. 2027+ 未来概率预测 & 12 站联动** | 接入官方 **NOAA CPC 海洋尼诺指数（ONI, 1950–2026 实测）** 前冬海温因果耦合 + CMIP6 气候路径 + 跨站实测传递矩阵（含荆江三口分流） | 2015–2025 严格因果滚动盲测 **RMSE `1135.1 亿m³`（MAPE `10.58%`）**，较气候均值基线降 **19.8%**、较持续性基线降 **28.1%** |

---

## 二、 权威公开数据源

1. **Zenodo-22975242**：大通站 2003-01-01 至 2020-12-31 连续 **6,575 天逐日实测流量**（CWRC 来源，与水利部/上海水务公报逐年吻合至 0.03%）。
2. **Figshare-14151623**：华东师范大学河口海岸国家重点实验室整编 **大通站 1953–2018 连续 66 年实测输沙量与月分配**。
3. **Zenodo-6585905**：长江水利委员会（CWRC）**1970–2017 长江流域 13 站 48 年实测年输沙量矩阵**。
4. **水利部 & 长江委官方年度公报（2018–2025）**：《中国河流泥沙公报》《长江泥沙公报》《三峡工程公报》《上海水资源公报》多站核定数据。
5. **NOAA CPC ONI（1950–2026）**：美国国家海洋和大气管理局气候预测中心官方海洋尼诺指数实时序列（`oni.ascii.txt`，已更新至 `SON 2026 = +2.73°C`）。

---

## 三、 工程目录结构

```text
长江流域水文资源智能计算平台/
├── README.md                          # 项目说明与核心评测总览
├── requirements.txt                   # numpy / scipy / scikit-learn / hydroeval / spotpy / pytest
├── build_verified_datasets.py         # 权威数据源清洗、6,575天逐日统计与多站档案生成
├── calibrate_and_verify.py            # 12站混合PCHIP水位 + 5阶段梯级泥沙 + 跨站传递矩阵率定
├── forecast_and_assimilate.py         # 多观测同化与 2027+ 多年滚动概率预测
├── build_site.py                      # 编译生成零外链 v7.0 交互式单文件前端 web/index.html
├── server.py                          # 本地 Python HTTP + REST API 服务
├── src/
│   ├── evaluation.py                  # 集成 ThibHlln/hydroeval 标准 NSE/KGE/PBIAS/洪峰指标套件
│   ├── routing_and_reservoir.py       # 5河段马斯京根演进 + 三峡削峰/压咸调度 + thouska/spotpy 率定
│   └── daily_forecast_ml.py           # 6,575天逐日 5 模型严格消融实验与权重导出
├── tests/
│   └── test_hydro_engine.py           # 6项核心物理守恒与精度门槛 pytest 自动化单元测试
├── docs/
│   ├── ablation_study_and_verification.md  # v1 -> v6 -> v7 真实误差排查与消融实验技术报告
│   └── interview_defense_handbook.md       # 水利技术面高频深挖 10 问自查手册
└── data/ & model/ & web/ & 魔搭创空间_上传文件夹/
```

---

## 四、 快速复现与自动化测试

```bash
# 1. 安装依赖（集成开源库 hydroeval & spotpy）
pip install -r requirements.txt

# 2. 重新清洗数据并率定全流域 12 站物理-水沙模型
python build_verified_datasets.py
python calibrate_and_verify.py

# 3. 运行 6,575 天逐日 5 模型消融训练 & SPOTPY 马斯京根率定
python src/daily_forecast_ml.py

# 4. 运行自动化单元测试（验证单调性、马斯京根水量守恒、库容约束与甲级 NSE 门槛）
python -m pytest -v tests/test_hydro_engine.py

# 5. 编译 v7.0 零外链静态网站并启动本地服务
python build_site.py
python server.py --port 8088
```

详细误差消融对比见 [docs/ablation_study_and_verification.md](docs/ablation_study_and_verification.md)，面试专业问答见 [docs/interview_defense_handbook.md](docs/interview_defense_handbook.md)。
