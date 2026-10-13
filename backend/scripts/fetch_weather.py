"""手动抓取平阴县天气并生成 AI 播报（可配合外置 cron 使用）。

用法：在 backend 目录下执行
    .venv/bin/python scripts/fetch_weather.py
Docker 部署下由内置调度（每天 0 点/12 点）自动执行，无需外置 cron。
"""
import logging
import sys
from pathlib import Path

# 保证可从任意 cwd 以脚本方式运行
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

logging.basicConfig(level=logging.INFO)

from app.services.weather import run_weather_job  # noqa: E402

if __name__ == "__main__":
    report = run_weather_job()
    print(f"已生成天气播报 #{report.id}（alert={report.alert}）：\n{report.text}")
