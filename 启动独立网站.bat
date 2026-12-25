@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动长江流域全干流水文资源智能计算平台 (http://localhost:8088/changjiang) ...
start "" "http://localhost:8088/changjiang"
python server.py --host 0.0.0.0 --port 8088
pause
