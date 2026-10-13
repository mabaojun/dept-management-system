"""天气 API：最新播报查询（全员）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.base import get_db
from app.models import User, WeatherReport
from app.schemas import WeatherCurrentOut

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get("/current", response_model=WeatherCurrentOut)
def current_weather(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """返回最新一次天气播报；脚本尚未运行时返回空态。"""
    report = db.query(WeatherReport).order_by(WeatherReport.fetched_at.desc()).first()
    if report is None:
        return WeatherCurrentOut(text="", alert=False)
    return WeatherCurrentOut(
        text=report.text,
        alert=report.alert,
        report_date=report.report_date,
        fetched_at=report.fetched_at,
    )
