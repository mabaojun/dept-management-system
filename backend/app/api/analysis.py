from collections import Counter, defaultdict
from datetime import date, datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import MANAGEMENT_ROLES, get_current_user, require_roles
from app.db.base import get_db
from app.models import PerformanceReview, Task, TaskChangeLog, User, WorkLog
from app.schemas import MonthlyReviewIn, ReviewOut
from app.services import ai, difficulty, kpi

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/monthly-review", response_model=ReviewOut)
def monthly_review(
    body: MonthlyReviewIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    month = body.month
    try:
        y, m = map(int, month.split("-"))
        start = date(y, m, 1)
        end = date(y + (m == 12), m % 12 + 1, 1)
    except ValueError:
        raise HTTPException(status_code=400, detail="月份格式应为 YYYY-MM")

    target_id = body.user_id or user.id
    if user.role not in MANAGEMENT_ROLES:
        target_id = user.id
    target = db.get(User, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    if target.role == "admin":
        raise HTTPException(status_code=400, detail="系统管理员不参与评分")

    # ── 任务统计（评定重点：逐任务进展 + 更新频率，日志仅作辅助）──
    tasks = (
        db.query(Task)
        .filter(Task.assignee_id == target_id)
        .order_by(Task.updated_at.desc())
        .all()
    )
    # 评分前先按实际进展补齐难度，避免用旧难度做评定
    difficulty.ensure_scores(db, tasks=tasks, user_id=user.id)
    status_counter = Counter(t.status for t in tasks)
    task_stats = {
        "total": len(tasks),
        "done": status_counter.get("done", 0),
        "in_progress": status_counter.get("in_progress", 0),
        "todo": status_counter.get("todo", 0),
        "blocked": status_counter.get("blocked", 0),
    }

    # 当月任务改动记录：用于衡量更新频率与进展质量
    task_ids = [t.id for t in tasks]
    month_changes = (
        db.query(TaskChangeLog)
        .filter(
            TaskChangeLog.task_id.in_(task_ids),
            TaskChangeLog.created_at >= datetime.combine(start, time.min),
            TaskChangeLog.created_at < datetime.combine(end, time.min),
        )
        .order_by(TaskChangeLog.created_at)
        .all()
        if task_ids
        else []
    )
    changes_by_task: dict[int, list[TaskChangeLog]] = defaultdict(list)
    for c in month_changes:
        changes_by_task[c.task_id].append(c)

    task_items = []
    for t in tasks[:40]:
        cs = changes_by_task.get(t.id, [])
        task_items.append(
            {
                "title": t.title,
                "status": t.status,
                "priority": t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "progress": (t.progress or "")[:300],
                "difficulty_avg": kpi.difficulty_avg(t),
                "difficulty_weight": kpi.difficulty_weight(t),
                "created_at": t.created_at.date().isoformat(),
                "completed_at": t.completed_at.date().isoformat() if t.completed_at else None,
                "updates_in_month": len(cs),
                "progress_updates": sum(1 for c in cs if c.field == "progress"),
                "status_updates": sum(1 for c in cs if c.field == "status"),
                "updates_by_assignee": sum(1 for c in cs if c.user_id == target_id),
                "last_update": cs[-1].created_at.date().isoformat() if cs else None,
            }
        )

    task_overview = {
        **task_stats,
        "updated_task_count": len({c.task_id for c in month_changes}),
        "total_updates": len(month_changes),
        "progress_updates": sum(1 for c in month_changes if c.field == "progress"),
        "tasks_without_progress": sum(
            1 for t in tasks if not (t.progress or "").strip() and t.status != "done"
        ),
        "stale_tasks": sum(
            1 for t in tasks if t.status != "done" and t.id not in changes_by_task
        ),
    }

    # ── 日志统计（当月，仅作佐证）──
    logs = (
        db.query(WorkLog)
        .filter(WorkLog.user_id == target_id, WorkLog.log_date >= start, WorkLog.log_date < end)
        .order_by(WorkLog.log_date)
        .all()
    )
    total_hours = 0.0
    parsed_task_count = 0
    samples: list[str] = []
    for log in logs:
        if log.parsed:
            parsed_task_count += len(log.parsed.get("tasks", []))
            for t in log.parsed.get("tasks", []):
                hours = t.get("duration_hours")
                if isinstance(hours, (int, float)):
                    total_hours += hours
        samples.append(f"{log.log_date}：{log.content[:120]}")

    payload = {
        "member": target.name,
        "month": month,
        "task_overview": task_overview,
        "tasks": task_items,
        "worklog_stats": {
            "log_count": len(logs),
            "parsed_task_count": parsed_task_count,
            "total_hours": round(total_hours, 1),
        },
        "worklog_samples": samples[:5],
    }

    content = ai.monthly_review(payload, user_id=user.id)
    review = PerformanceReview(user_id=target_id, month=month, content=content)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get("/kpi")
def kpi_ranking(
    period_type: str = "month",
    period: str | None = None,
    start: date | None = None,
    end: date | None = None,
    user_ids: str | None = None,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """按周期计算全员 KPI 与排名（仅管理员可见）。"""
    try:
        s, e, label = kpi.resolve_period(period_type, period, start, end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ids = [int(x) for x in user_ids.split(",") if x.strip()] if user_ids else None
    data = kpi.compute_kpi(db, s, e, ids)
    data["period"].update({"type": period_type, "label": label})
    return data


@router.post("/kpi/difficulty/refresh")
def refresh_kpi_difficulty(
    force: bool = False,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """按实际进展重算任务难度（管理侧手动刷新；force=true 全量重算）。"""
    stats = difficulty.refresh_all(db, user_id=user.id, force=force)
    return {"ok": True, **stats}


@router.post("/kpi/commentary")
def kpi_commentary(
    period_type: str = "month",
    period: str | None = None,
    start: date | None = None,
    end: date | None = None,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """基于规则 KPI 结果生成评语与调度建议（仅管理员，AI 可选）。"""
    try:
        s, e, label = kpi.resolve_period(period_type, period, start, end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = kpi.compute_kpi(db, s, e)
    payload = {
        "period": {**data["period"], "label": label},
        "summary": data["summary"],
        "members": [
            {
                "name": m["name"],
                "kpi_score": m["kpi_score"],
                "rank": m["rank"],
                "tier": m["tier"],
                "task_total": m["task_total"],
                "task_done": m["task_done"],
                "task_blocked": m["task_blocked"],
                "weighted_output": m["weighted_output"],
                "updates": m["updates"],
                "progress_updates": m["progress_updates"],
                "stale_tasks": m["stale_tasks"],
                "on_time_rate": m["on_time_rate"],
                "top_tasks": [
                    {
                        "title": t["title"],
                        "status": t["status"],
                        "points": t["points"],
                        "updates": t["updates"],
                        "progress": t["progress"][:80],
                    }
                    for t in m["tasks"][:5]
                ],
            }
            for m in data["members"]
        ],
    }
    return ai.kpi_commentary(payload, user_id=user.id)


@router.get("/reviews", response_model=list[ReviewOut])
def list_reviews(
    month: str | None = None,
    user_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(PerformanceReview)
    if user.role not in MANAGEMENT_ROLES:
        q = q.filter(PerformanceReview.user_id == user.id)
    elif user_id:
        q = q.filter(PerformanceReview.user_id == user_id)
    if month:
        q = q.filter(PerformanceReview.month == month)
    return q.order_by(PerformanceReview.created_at.desc()).limit(50).all()
