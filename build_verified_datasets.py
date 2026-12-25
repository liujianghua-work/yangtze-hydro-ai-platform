# -*- coding: utf-8 -*-
"""
从已下载的权威科研/官方公报原始数据文件生成清洗后的标准水文水沙训练数据集：
1. data/open_datasets/zenodo_22975242_Datong_discharge.csv (2003-2020 大通逐日6,575天实测流量)
2. data/open_datasets/figshare_14151623_upload_data.zip (1953-2018 大通年输沙 + 月输沙分配)
3. data/open_datasets/zenodo_6585905_sediment_load.pdf (CWRC 1970-2017 长江流域13站年输沙表)
4. 2018-2025 水利部《中国河流泥沙公报》/《长江泥沙公报》/《三峡工程公报》/《上海水资源公报》官方核定值

输出：
- data/datong_official_2003_2025.csv (连续23年精确官方径流与泥沙)
- data/cwrc_multistation_1970_2025.json (全干流多站多年权威实测历史档案 + 逐日分布特征)
"""

import collections
import csv
import io
import json
import math
import os
import xml.etree.ElementTree as ET
import zipfile


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OPEN_DIR = os.path.join(BASE_DIR, "data", "open_datasets")

# 经核验的 CWRC 1970-2017 官方年输沙量 (Mt/yr = 百万吨/年; 除以100即亿吨/年)
# 来源: zenodo_6585905_sediment_load.pdf (CWRC http://www.cjw.gov.cn/zwzc/bmgb/)
# 列: year, pingshan(向家坝/屏山), cuntan(寸滩), yichang(宜昌), chenglingji(城陵矶), hukou(湖口), hankou(汉口), datong(大通)
CWRC_SED_1970_2017_MT = [
    (1970, 238.3, 305.7, 397.1, 61.4, 17.5, 322.6, 456.7),
    (1971, 196.7, 261.7, 340.2, 39.0, 3.7, 334.2, 377.7),
    (1972, 173.3, 236.8, 315.2, 41.7, 11.3, 305.2, 339.9),
    (1973, 368.1, 323.4, 417.7, 43.5, 12.9, 316.0, 456.7),
    (1974, 508.2, 472.4, 549.5, 32.8, 6.8, 377.4, 473.8),
    (1975, 129.0, 284.8, 383.7, 39.0, 15.5, 391.6, 508.2),
    (1976, 149.8, 235.3, 300.2, 39.0, 10.3, 298.0, 360.5),
    (1977, 263.9, 290.6, 378.3, 31.7, 5.8, 345.5, 442.9),
    (1978, 152.3, 311.8, 361.2, 39.0, 11.3, 321.0, 370.8),
    (1979, 266.5, 347.9, 387.2, 38.3, 9.2, 354.3, 449.8),
    (1980, 217.1, 356.5, 438.4, 43.5, 12.0, 326.4, 473.8),
    (1981, 217.1, 580.5, 594.2, 41.7, 6.1, 398.3, 535.6),
    (1982, 261.1, 325.6, 456.4, 40.0, 7.7, 354.0, 467.0),
    (1983, 261.1, 386.3, 506.9, 34.8, 13.7, 372.6, 501.3),
    (1984, 323.4, 467.7, 547.7, 35.2, 8.4, 408.2, 504.7),
    (1985, 227.3, 423.1, 433.0, 30.0, 9.2, 335.9, 405.2),
    (1986, 250.6, 271.4, 294.9, 25.5, 8.4, 265.5, 309.0),
    (1987, 323.3, 376.4, 433.8, 28.6, 9.6, 340.4, 401.7),
    (1988, 214.2, 326.7, 352.1, 25.5, 9.5, 287.6, 353.6),
    (1989, 263.5, 368.7, 414.5, 25.9, 6.8, 327.2, 388.0),
    (1990, 304.9, 385.4, 374.3, 23.9, 5.2, 318.3, 398.3),
    (1991, 382.9, 405.3, 447.0, 21.9, 0.5, 355.1, 418.9),
    (1992, 276.3, 233.4, 261.7, 20.3, 8.2, 241.8, 305.6),
    (1993, 175.0, 314.7, 378.1, 24.6, 5.0, 281.8, 370.8),
    (1994, 294.4, 156.1, 172.5, 19.0, 7.0, 190.4, 236.9),
    (1995, 263.2, 276.1, 296.0, 17.9, 4.9, 269.5, 353.6),
    (1996, 395.6, 214.4, 292.2, 19.8, 3.7, 237.8, 326.2),
    (1997, 476.1, 258.2, 273.4, 25.0, 6.3, 247.5, 298.7),
    (1998, 314.9, 500.7, 603.0, 14.5, 6.6, 296.5, 401.7),
    (1999, 272.4, 283.9, 352.7, 15.9, 4.4, 230.2, 315.9),
    (2000, 244.8, 243.9, 318.2, 16.6, 4.8, 273.6, 339.9),
    (2001, 190.2, 246.5, 244.3, 19.5, 8.9, 233.2, 274.7),
    (2002, 158.9, 159.0, 185.3, 14.4, 11.6, 194.8, 274.7),
    (2003, 151.2, 168.5, 80.0, 11.7, 14.6, 135.3, 206.0),
    (2004, 192.7, 141.9, 52.8, 13.3, 11.2, 111.6, 144.2),
    (2005, 93.9, 219.2, 89.1, 12.5, 12.8, 141.9, 212.9),
    (2006, 153.6, 88.4, 7.4, 9.2, 11.6, 47.1, 82.4),
    (2007, 208.1, 171.2, 42.8, 14.3, 10.1, 93.1, 140.8),
    (2008, 140.5, 173.6, 26.0, 13.7, 6.0, 82.3, 130.5),
    (2009, 137.9, 140.8, 28.4, 21.5, 4.7, 71.3, 109.9),
    (2010, 57.3, 171.3, 26.5, 11.9, 13.2, 90.8, 185.4),
    (2011, 155.9, 74.9, 5.1, 21.0, 6.3, 56.3, 72.1),
    (2012, 10.5, 171.3, 34.5, 23.7, 11.5, 102.9, 157.9),
    (2013, 16.5, 97.7, 24.2, 18.5, 9.2, 75.7, 116.7),
    (2014, 18.1, 42.5, 7.7, 20.1, 9.9, 65.9, 120.2),
    (2015, 10.8, 26.8, 47.5, 20.2, 9.8, 51.7, 113.3),
    (2016, 17.7, 34.8, 59.6, 13.2, 9.7, 55.5, 124.3),
    (2017, 12.1, 16.7, 16.7, 13.2, 3.8, 103.4, 85.2),
]

# 经核验的 2010-2025 多站官方《中国河流泥沙公报》/《长江泥沙公报》/《三峡工程公报》实测记录
# 格式: (station_id, year, annual_runoff_100m_m3, annual_sediment_100m_t, source)
OFFICIAL_RECENT_STATION_RECORDS = [
    # 直门达 (Zhimenda)
    ("zhimenda", 2021, 191.0, 0.162, "2021年中国河流泥沙公报/河海大学引述"),
    ("zhimenda", 2022, 193.0, 0.071, "2022年中国河流泥沙公报(水利部)"),
    # 向家坝 (Xiangjiaba)
    ("xiangjiaba", 2021, 1230.0, 0.0038, "2021年中国河流泥沙公报(偏小14%/减沙99%)"),
    ("xiangjiaba", 2022, 1280.0, 0.0053, "2022年中国河流泥沙公报(偏小10%/减沙~100%)"),
    # 寸滩 (Cuntan)
    ("cuntan", 2010, 3400.0, 1.713, "2010年CWRC泥沙公报"),
    ("cuntan", 2018, 3932.0, 0.540, "2018年长江泥沙公报(cjh.com.cn)"),
    ("cuntan", 2020, 4480.0, 1.310, "2020年长江泥沙公报(hhu.edu.cn)"),
    ("cuntan", 2021, 3520.0, 0.270, "2021年长江泥沙公报(基本持平/2700万吨)"),
    ("cuntan", 2022, 2770.0, 0.120, "2022年中国河流泥沙公报(偏小17%/偏小96%)"),
    # 宜昌 (Yichang)
    ("yichang", 2010, 4048.0, 0.265, "2010年CWRC泥沙公报"),
    ("yichang", 2018, 4651.0, 0.130, "2018年长江泥沙公报(cjh.com.cn)"),
    ("yichang", 2020, 4733.0, 0.468, "2020年三峡工程公报/长江航道局报告"),
    ("yichang", 2021, 4560.0, 0.111, "2021年长江泥沙公报(偏大9%/1110万吨)"),
    ("yichang", 2022, 3623.0, 0.0276, "2022年中国河流泥沙公报/三峡工程公报(276万吨)"),
    ("yichang", 2023, 3505.0, 0.0195, "2023年三峡工程公报(195万吨)"),
    # 沙市 (Shashi)
    ("shashi", 2022, 3411.0, 0.0616, "2022年三峡工程公报(616万吨)"),
    ("shashi", 2023, 3330.0, 0.0523, "2023年三峡工程公报(523万吨)"),
    # 监利 (Jianli)
    ("jianli", 2022, 3368.0, 0.198, "2022年三峡工程公报(1980万吨)"),
    ("jianli", 2023, 3309.0, 0.130, "2023年三峡工程公报(1300万吨)"),
    # 螺山 (Luoshan / Chenglingji reach)
    ("chenglingji", 2022, 5627.0, 0.428, "2022年三峡工程公报(螺山4280万吨)"),
    ("chenglingji", 2023, 4685.0, 0.262, "2023年三峡工程公报(螺山2620万吨)"),
    # 汉口 (Hankou)
    ("hankou", 2010, 7472.0, 0.908, "2010年CWRC泥沙公报"),
    ("hankou", 2018, 6758.0, 0.940, "2018年长江泥沙公报(cjh.com.cn)"),
    ("hankou", 2020, 8970.0, 0.886, "2020年长江泥沙公报/长江航道局报告"),
    ("hankou", 2021, 7952.0, 0.860, "2021年长江泥沙公报(hhu.edu.cn)"),
    ("hankou", 2022, 6009.0, 0.363, "2022年中国河流泥沙公报/三峡工程公报(3630万吨)"),
    ("hankou", 2023, 5189.0, 0.340, "2023年三峡工程公报(3400万吨)"),
    # 大通 (Datong 2021-2025; 2003-2020 来自逐日实测聚合 + ECNU/CWRC表)
    ("datong", 2021, 9646.0, 1.020, "2021年中国河流泥沙公报/上海水务局公报"),
    ("datong", 2022, 7712.0, 0.665, "2022年中国河流泥沙公报/水利部官方"),
    ("datong", 2023, 6720.0, 0.445, "2023年三峡工程公报/中国河流泥沙公报"),
    ("datong", 2024, 9126.0, 1.080, "2024年长江泥沙公报(水利部长江委)"),
    ("datong", 2025, 6966.0, 0.541, "2025年长江泥沙公报(水利部长江委)"),
]


def parse_xlsx_rows(raw_bytes):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as xz:
        ss = []
        if "xl/sharedStrings.xml" in xz.namelist():
            root = ET.fromstring(xz.read("xl/sharedStrings.xml"))
            for si in root.findall(".//s:si", ns):
                ss.append("".join(t.text or "" for t in si.findall(".//s:t", ns)))
        sh = ET.fromstring(xz.read("xl/worksheets/sheet1.xml"))
        out = []
        for row in sh.findall(".//s:row", ns):
            vals = []
            for c in row.findall("s:c", ns):
                t = c.attrib.get("t")
                v = c.find("s:v", ns)
                if v is None:
                    vals.append("")
                elif t == "s":
                    vals.append(ss[int(v.text)])
                else:
                    vals.append(v.text)
            out.append(vals)
        return out


def main():
    # 1. Parse Figshare 1953-2018 official Datong sediment
    datong_sed_1953_2018 = {}
    zp = os.path.join(OPEN_DIR, "figshare_14151623_upload_data.zip")
    with zipfile.ZipFile(zp) as z:
        rows = parse_xlsx_rows(z.read("annual sediment yield of the Datong station(1953-2018).xlsx"))
        for r in rows[1:]:
            if len(r) >= 2 and r[0] and r[1]:
                datong_sed_1953_2018[int(float(r[0]))] = round(float(r[1]), 4)

    # 2. Parse Zenodo 2003-2020 daily Datong discharge (6,575 daily observations)
    daily_by_year = collections.defaultdict(list)
    monthly_qs = collections.defaultdict(list)
    all_daily_q = []
    daily_csv = os.path.join(OPEN_DIR, "zenodo_22975242_Datong_discharge.csv")
    with open(daily_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            yr = int(r["date"][:4])
            mo = int(r["date"][5:7])
            q = float(r["discharge"])
            daily_by_year[yr].append(q)
            monthly_qs[mo].append(q)
            all_daily_q.append(q)

    # Compute exact empirical intra-annual flow shape (from 6,575 daily observations)
    # normalized Q_daily / Q_year_mean across all 18 years
    norm_daily = []
    max_ratios, min_ratios, p90_ratios, p10_ratios = [], [], [], []
    for yr, qs in sorted(daily_by_year.items()):
        mq = sum(qs) / len(qs)
        sqs = sorted(qs)
        n = len(sqs)
        max_ratios.append(sqs[-1] / mq)
        min_ratios.append(sqs[0] / mq)
        p90_ratios.append(sqs[int(0.90 * (n - 1))] / mq)
        p10_ratios.append(sqs[int(0.10 * (n - 1))] / mq)
        for q in qs:
            norm_daily.append(q / mq)

    monthly_mean_q = [round(sum(monthly_qs[m]) / len(monthly_qs[m]), 1) for m in range(1, 13)]
    tot_m = sum(monthly_mean_q)
    monthly_runoff_share = [round(v / tot_m, 4) for v in monthly_mean_q]

    # Sample 36 empirical quantiles of Q_daily / Q_mean (used for exact Jensen concavity correction!)
    norm_sorted = sorted(norm_daily)
    nn = len(norm_sorted)
    daily_shape_36 = [round(norm_sorted[int((k + 0.5) / 36.0 * nn)], 4) for k in range(36)]

    # 3. Build continuous 23-year (2003-2025) clean official Datong dataset
    # 2019-2025 sediment from verified official MWR/CWRC bulletins
    datong_sed_2019_2025 = {
        2019: 1.10,   # 2019中国河流泥沙公报 (~1.1亿t)
        2020: 1.64,   # 2020长江航道局/泥沙公报 (1.64亿t)
        2021: 1.02,   # 2021中国河流泥沙公报 (10200万吨)
        2022: 0.665,  # 2022中国河流泥沙公报 (6650万吨)
        2023: 0.445,  # 2023三峡工程公报/泥沙公报 (4450万吨)
        2024: 1.08,   # 2024长江泥沙公报 (10800万吨)
        2025: 0.541,  # 2025长江泥沙公报 (5410万吨)
    }
    datong_w_2021_2025 = {
        2021: (9646.0, "2021年中国河流泥沙公报/上海水务局公报"),
        2022: (7712.0, "2022年中国河流泥沙公报(水利部)"),
        2023: (6720.0, "2023年三峡工程公报/中国河流泥沙公报"),
        2024: (9126.0, "2024年长江泥沙公报(长江委)"),
        2025: (6966.0, "2025年长江泥沙公报(水利部)"),
    }

    datong_23yr = []
    for yr in range(2003, 2026):
        if yr in daily_by_year:
            qs = daily_by_year[yr]
            w = round(sum(qs) * 86400.0 / 1e8, 1)
            q_mean = round(sum(qs) / len(qs), 1)
            q_min = round(min(qs), 0)
            q_max = round(max(qs), 0)
            src = "Zenodo-22975242逐日实测(CWRC)+ECNU/CWRC官方泥沙"
        else:
            w, src = datong_w_2021_2025[yr]
            days = 366 if yr % 4 == 0 else 365
            q_mean = round(w * 1e8 / (days * 86400.0), 1)
            q_min = None
            q_max = None
        ws = datong_sed_1953_2018.get(yr, datong_sed_2019_2025.get(yr))
        s_conc = round((ws / w) * 1000.0, 4)  # kg/m^3
        if yr <= 2012:
            regime = "tgd_2003_2012"
        elif yr <= 2020:
            regime = "jinsha1_2013_2020"
        else:
            regime = "jinsha2_2021_2025"
        datong_23yr.append({
            "year": yr,
            "annual_runoff_100m_m3": w,
            "annual_sediment_100m_t": round(ws, 4),
            "mean_discharge_m3s": q_mean,
            "mean_sediment_conc_kg_m3": s_conc,
            "min_daily_q_m3s": q_min,
            "max_daily_q_m3s": q_max,
            "regime": regime,
            "source": src,
        })

    out_csv = os.path.join(BASE_DIR, "data", "datong_official_2003_2025.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        wtr = csv.DictWriter(f, fieldnames=list(datong_23yr[0].keys()))
        wtr.writeheader()
        wtr.writerows(datong_23yr)
    print(f"Wrote {out_csv} ({len(datong_23yr)} years: 2003-2025)")

    # 4. Build multi-station official archive & regime averages from CWRC 1970-2017 + 2018-2025
    station_sed_series = collections.defaultdict(dict)
    # 1953-2025 Datong (ECNU 1953-2018 + MWR 2019-2025)
    for yr, ws in datong_sed_1953_2018.items():
        station_sed_series["datong"][yr] = ws
    for yr, ws in datong_sed_2019_2025.items():
        station_sed_series["datong"][yr] = ws
    # 1970-2017 CWRC trunk stations (convert Mt -> 100M t by /100.0)
    # 注: PDF中 Chenglingji(七里山) 与 Hukou(湖口) 分别为洞庭湖/鄱阳湖出湖支流站，不可混作干流螺山/九江输沙量！
    col_map = [
        (1, "xiangjiaba"),
        (2, "cuntan"),
        (3, "yichang"),
        (4, "dongting_outlet"),
        (5, "poyang_outlet"),
        (6, "hankou"),
        (7, "datong"),
    ]
    for row in CWRC_SED_1970_2017_MT:
        yr = row[0]
        for idx, sid in col_map:
            # For datong prefer ECNU 1953-2018; both agree within ~1%
            if sid == "datong" and yr in station_sed_series["datong"]:
                continue
            station_sed_series[sid][yr] = round(row[idx] / 100.0, 4)

    # Combine with recent 2010-2025 official (W, Ws) records
    official_station_records = collections.defaultdict(dict)
    for d in datong_23yr:
        official_station_records["datong"][d["year"]] = {
            "W": d["annual_runoff_100m_m3"],
            "Ws": d["annual_sediment_100m_t"],
            "Q_mean": d["mean_discharge_m3s"],
            "S_mean": d["mean_sediment_conc_kg_m3"],
            "Q_min": d["min_daily_q_m3s"],
            "Q_max": d["max_daily_q_m3s"],
            "source": d["source"],
        }
    for sid, yr, w, ws, src in OFFICIAL_RECENT_STATION_RECORDS:
        if sid == "datong":
            continue
        days = 366 if yr % 4 == 0 else 365
        official_station_records[sid][yr] = {
            "W": w,
            "Ws": ws,
            "Q_mean": round(w * 1e8 / (days * 86400.0), 1),
            "S_mean": round(ws / w * 1000.0, 4),
            "source": src,
        }
        station_sed_series[sid][yr] = ws

    # Compute exact empirical regime medians/means for every station in CWRC series
    regimes_def = [
        ("pre_1984", 1953, 1984),
        ("soil_1985_2002", 1985, 2002),
        ("tgd_2003_2012", 2003, 2012),
        ("jinsha1_2013_2020", 2013, 2020),
        ("jinsha2_2021_2025", 2021, 2025),
    ]
    regime_stats = {}
    for sid, yr_map in station_sed_series.items():
        regime_stats[sid] = {}
        for rname, y0, y1 in regimes_def:
            vals = [v for y, v in yr_map.items() if y0 <= y <= y1]
            if vals:
                regime_stats[sid][rname] = {
                    "n": len(vals),
                    "mean_ws_100mt": round(sum(vals) / len(vals), 4),
                    "min_ws": round(min(vals), 4),
                    "max_ws": round(max(vals), 4),
                }

    archive = {
        "sources": [
            "Zenodo-22975242: Datong daily discharge 2003-2020 (6,575 daily observations, CWRC)",
            "Figshare-14151623: ECNU/CWRC Datong annual sediment yield 1953-2018 & monthly distribution",
            "Zenodo-6585905: CWRC 13-station Yangtze annual sediment load 1970-2017",
            "MWR/CWRC Official Bulletins 2018-2025 (《中国河流泥沙公报》《长江泥沙公报》《三峡工程公报》《上海水资源公报》)",
        ],
        "datong_daily_hydrograph_stats_2003_2020": {
            "total_days": len(all_daily_q),
            "mean_w_2003_2025": round(sum(d["annual_runoff_100m_m3"] for d in datong_23yr) / len(datong_23yr), 1),
            "mean_q_2003_2025": round(sum(d["mean_discharge_m3s"] for d in datong_23yr) / len(datong_23yr), 1),
            "monthly_mean_q_m3s": monthly_mean_q,
            "monthly_runoff_share": monthly_runoff_share,
            "q_max_to_mean_ratio": round(sum(max_ratios) / len(max_ratios), 3),
            "q_min_to_mean_ratio": round(sum(min_ratios) / len(min_ratios), 3),
            "q_p90_to_mean_ratio": round(sum(p90_ratios) / len(p90_ratios), 3),
            "q_p10_to_mean_ratio": round(sum(p10_ratios) / len(p10_ratios), 3),
            "daily_shape_36_quantiles": daily_shape_36,
        },
        "datong_23yr": datong_23yr,
        "cwrc_sediment_regime_stats": regime_stats,
        "station_sediment_1953_2025": {sid: {str(y): v for y, v in sorted(ym.items())} for sid, ym in station_sed_series.items()},
        "official_station_records": {sid: {str(y): v for y, v in sorted(ym.items())} for sid, ym in official_station_records.items()},
    }

    out_json = os.path.join(BASE_DIR, "data", "cwrc_multistation_1970_2025.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False, indent=2)
    print(f"Wrote {out_json}")
    print("\n=== Verified Empirical Sediment Regime Means (亿t/年) ===")
    for sid in ("xiangjiaba", "cuntan", "yichang", "shashi", "jianli", "chenglingji", "hankou", "hukou", "datong"):
        rs = regime_stats.get(sid, {})
        line = " | ".join(f"{k}:{v['mean_ws_100mt']}(n={v['n']})" for k, v in rs.items())
        print(f"  {sid:<12} -> {line}")
    print("\n=== Datong 2003-2020 Daily Shape ===")
    st = archive["datong_daily_hydrograph_stats_2003_2020"]
    print(f"  2003-2025 Mean W={st['mean_w_2003_2025']} 亿m³, Q_p10/Q={st['q_p10_to_mean_ratio']}, Q_p90/Q={st['q_p90_to_mean_ratio']}, Q_min/Q={st['q_min_to_mean_ratio']}, Q_max/Q={st['q_max_to_mean_ratio']}")


if __name__ == "__main__":
    main()
