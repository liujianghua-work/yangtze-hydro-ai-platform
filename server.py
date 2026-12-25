# -*- coding: utf-8 -*-
"""
长江流域全干流水文资源智能计算与未来预测平台 —— 独立网站后端服务 v4.0（零第三方依赖）。
提供静态网站服务 + REST API：
  GET  /                  -> 独立网站主页
  GET  /api/health        -> 服务状态
  GET  /api/model         -> 12 站完整率定参数 + 未来预测滚动回测报告
  POST /api/assimilate    -> 模式一：任意 1 个或多个观测融合计算所选年份全套水文数据
  POST /api/forecast      -> 模式二：当前/近期 1 个或多个观测滚动预测未来 1–10 年水文数据
  GET  /api/cascade       -> 模式三：全流域 12 站沿程水量平衡联动推演
"""

import argparse
import json
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from basin_engine import cascade_basin, load_basin_model
from forecast_and_assimilate import (
    assimilate_year_observations,
    forecast_future_years,
    load_forecast_params,
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")
MODEL_CACHE = load_basin_model()
FORECAST_CACHE = load_forecast_params(MODEL_CACHE)


class YangtzeHandler(BaseHTTPRequestHandler):
    def _send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filepath, content_type):
        with open(filepath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        def p_str(k, default=""):
            return qs.get(k, [default])[0]

        def p_float(k, default=0.0):
            return float(qs.get(k, [str(default)])[0])

        def p_int(k, default=2024):
            return int(float(qs.get(k, [str(default)])[0]))

        try:
            if path in ("/", "/index.html", "/changjiang", "/changjiang/", "/yangtze", "/yangtze/"):
                return self._send_file(os.path.join(WEB_DIR, "index.html"), "text/html; charset=utf-8")
            if path == "/api/health":
                return self._send_json({"ok": True, "version": "4.0-forecast", "stations": len(MODEL_CACHE["stations"])})
            if path == "/api/model":
                return self._send_json({"basin": MODEL_CACHE, "forecast": FORECAST_CACHE})
            if path == "/api/cascade":
                res = cascade_basin(
                    MODEL_CACHE,
                    source_station_id=p_str("source_station", "datong"),
                    q_m3s=p_float("q", 28700),
                    year=p_int("year", 2024),
                    tide_type=p_str("tide", "mean"),
                    surge_m=p_float("surge", 0.0),
                )
                return self._send_json(res)
            self.send_error(404, "Not Found")
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, code=400)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(raw)
            if parsed.path == "/api/assimilate":
                res = assimilate_year_observations(
                    MODEL_CACHE,
                    station_id=body.get("station_id", "nanjing"),
                    year=int(body.get("year", 2024)),
                    obs_q=body.get("obs_q"),
                    obs_daily_runoff=body.get("obs_daily_runoff"),
                    obs_annual_runoff=body.get("obs_annual_runoff"),
                    obs_stage=body.get("obs_stage"),
                    stage_kind=body.get("stage_kind", "high"),
                    obs_sediment_100m_t=body.get("obs_sediment_100m_t"),
                    obs_other_station_id=body.get("obs_other_station_id"),
                    obs_other_q=body.get("obs_other_q"),
                    tide_type=body.get("tide_type", "mean"),
                    manning_n=body.get("manning_n"),
                    surge_m=float(body.get("surge_m", 0.0)),
                )
                return self._send_json(res)
            if parsed.path == "/api/forecast":
                res = forecast_future_years(
                    MODEL_CACHE,
                    FORECAST_CACHE,
                    station_id=body.get("station_id", "nanjing"),
                    recent_observations=body.get("recent_observations", []),
                    horizon_years=int(body.get("horizon_years", 5)),
                    scenario=body.get("scenario", "ssp245"),
                    enso=body.get("enso", "neutral"),
                    tide_type=body.get("tide_type", "mean"),
                )
                return self._send_json(res)
            self.send_error(404, "Not Found")
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, code=400)

    def log_message(self, fmt, *args):
        print(f"[YangtzeWeb v4] {self.address_string()} - {fmt % args}")


def main():
    parser = argparse.ArgumentParser(description="长江流域水文资源智能计算与未来预测平台 v5.0")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), YangtzeHandler)
    print(f"=== 长江流域全干流水文资源智能计算与未来预测平台 v5.0 已启动 ===")
    print(f"本机访问地址：http://localhost:{args.port}/changjiang")
    print(f"备用访问地址：http://127.0.0.1:{args.port}/changjiang")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")


if __name__ == "__main__":
    main()
