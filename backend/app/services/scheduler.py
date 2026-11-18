"""定时调度：阶段总结（周二/周五 17:00）+ 天气（每天 0/12 点）+ 难度核算（每天 03:00）。

轻量实现（不引入 APScheduler）：asyncio 循环计算距下个触发点的秒数后休眠。
服务重启后自动重新对齐到下一个触发点。
"""
import asyncio
import logging
from datetime import datetime, time, timedelta

logger = logging.getLogger("scheduler")

# weekday(): 周一=0 … 周五=4
REPORT_TIMES: dict[int, tuple[str, time]] = {
    1: ("midweek", time(17, 0)),  # 周二 17:00 中期简报
    4: ("weekly", time(17, 0)),  # 周五 17:00 周报
}
# 天气播报：每天 0 点与 12 点各抓取一次
WEATHER_TIMES: tuple[time, ...] = (time(0, 0), time(12, 0))
# 任务难度：每天凌晨 03:00 按最新进展重算所有失效任务
DIFFICULTY_TIME = time(3, 0)


def _next_event(now: datetime) -> tuple[datetime, str]:
    """距 now 最近的下个触发点，返回 (时间, 任务标识)。"""
    candidates: list[tuple[datetime, str]] = []
    for offset in range(9):
        day = (now + timedelta(days=offset)).date()
        if day.weekday() in REPORT_TIMES:
            kind, at = REPORT_TIMES[day.weekday()]
            run_at = datetime.combine(day, at)
            if run_at > now:
                candidates.append((run_at, f"report:{kind}"))
        for at in WEATHER_TIMES:
            run_at = datetime.combine(day, at)
            if run_at > now:
                candidates.append((run_at, "weather"))
        run_at = datetime.combine(day, DIFFICULTY_TIME)
        if run_at > now:
            candidates.append((run_at, "difficulty"))
        if candidates:
            break
    if not candidates:
        raise RuntimeError("unreachable")  # 每天必有天气触发点
    return min(candidates, key=lambda c: c[0])


async def scheduler_loop() -> None:
    while True:
        now = datetime.now()
        run_at, kind = _next_event(now)
        wait = (run_at - now).total_seconds() + 1
        logger.info("下次定时任务：%s (%s)", run_at, kind)
        try:
            await asyncio.sleep(wait)
        except asyncio.CancelledError:
            return
        try:
            # 生成过程涉及同步 DB/LLM/网络调用，放入线程避免阻塞事件循环
            await asyncio.to_thread(_run, kind)
        except Exception:  # noqa: BLE001 单次失败不影响服务，下个周期重试
            logger.exception("定时任务失败 kind=%s", kind)


def _run(kind: str) -> None:
    if kind.startswith("report:"):
        from app.db.base import SessionLocal
        from app.services.report import generate_period_report

        report_kind = kind.split(":", 1)[1]
        with SessionLocal() as db:
            report = generate_period_report(db, report_kind)
        logger.info("阶段总结已生成 #%s kind=%s", report.id, report_kind)
    elif kind == "difficulty":
        from app.db.base import SessionLocal
        from app.services import difficulty

        with SessionLocal() as db:
            stats = difficulty.refresh_all(db)
        logger.info("每日任务难度核算完成：%s", stats)
    else:
        from app.services.weather import run_weather_job

        run_weather_job()
