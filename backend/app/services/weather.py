"""天气服务：抓取济南平阴县天气 + AI 生成规范播报 + 落库。

- 数据源：Open-Meteo 免 key API 为主，wttr.in 备用；网络失败抛异常由调用方记录
- 播报生成：ai.analyze_weather（统一配置，未配 Key 时规则模板降级）
- 触发：scheduler 每天 0 点/12 点自动执行；scripts/fetch_weather.py 可手动运行
"""
import logging
from datetime import date, datetime, timedelta

import httpx

from app.db.base import SessionLocal
from app.models import WeatherReport
from app.services import ai

logger = logging.getLogger("weather")

# 济南市平阴县坐标
LAT, LON = 36.28, 116.46

_OPEN_METEO_URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}"
    "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,weather_code"
    "&timezone=Asia%2FShanghai&forecast_days=1"
)
_WTTR_URL = "https://wttr.in/Pingyin,Jinan?format=j1&lang=zh"


def fetch_weather() -> dict:
    """抓取平阴县今日原始天气数据；Open-Meteo 失败时降级 wttr.in。"""
    try:
        resp = httpx.get(_OPEN_METEO_URL, timeout=15)
        resp.raise_for_status()
        daily = resp.json().get("daily", {})
        if daily.get("temperature_2m_max"):
            return {"source": "open-meteo", "daily": daily}
        raise ValueError("Open-Meteo 返回数据不完整")
    except Exception:  # noqa: BLE001 主源失败走备用源
        logger.warning("Open-Meteo 抓取失败，降级 wttr.in", exc_info=True)

    resp = httpx.get(_WTTR_URL, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    today = data.get("weather", [{}])[0]
    hourly = today.get("hourly", [])
    return {
        "source": "wttr.in",
        "daily": {
            "temperature_2m_max": [today.get("maxtempC")],
            "temperature_2m_min": [today.get("mintempC")],
            "precipitation_sum": [sum(float(h.get("precipMM", 0) or 0) for h in hourly)],
            "wind_speed_10m_max": [
                max((float(h.get("windspeedKmph", 0) or 0) for h in hourly), default=0)
            ],
            "weather_code": [],
        },
    }


def run_weather_job() -> WeatherReport:
    """完整天气任务：抓取 → AI 播报 → 落库（保留最近 30 天）。"""
    raw = fetch_weather()
    result = ai.analyze_weather(raw)
    with SessionLocal() as db:
        report = WeatherReport(
            report_date=date.today(),
            raw=raw,
            text=result["text"],
            alert=result["alert"],
        )
        db.add(report)
        db.query(WeatherReport).filter(
            WeatherReport.report_date < date.today() - timedelta(days=30)
        ).delete()
        db.commit()
        db.refresh(report)
    logger.info("天气播报已生成 #%s alert=%s", report.id, report.alert)
    return report
