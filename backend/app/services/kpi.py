"""效能 KPI 规则计算：任务难度加权 + 产出/跟进评分 + 同周期归一排名。

设计口径：
- 难度三因素（1-5 分）加权成难度系数，越难系数越高（1.0-2.0）
- 单任务贡献 = 难度系数 × 产出分 × 跟进分
- 成员 KPI = 100 × 本人原始分 / 同周期最高原始分（用于横向排名）
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Task, TaskChangeLog, TaskDifficultyScore, User
from app.services import difficulty

# 难度因素权重：流程复杂度 / 跨部门协作 / 客户协调难度
FACTOR_WEIGHTS = {
    "difficulty_process": 0.40,
    "difficulty_cross_dept": 0.35,
    "difficulty_client": 0.25,
}

# 优先级微调系数
PRIORITY_FACTORS = {"low": 0.9, "mid": 1.0, "high": 1.1, "urgent": 1.25}

# 产出分：任务状态对应的贡献基准
OUTCOME_SCORES = {
    "done": 1.0,
    "in_progress": 0.65,
    "blocked": 0.25,
    "todo": 0.15,
}

# 跟进分下限（零更新）
FOLLOW_FLOOR = 0.35


def resolve_period(
    period_type: str,
    period: str | None,
    start: date | None,
    end: date | None,
) -> tuple[date, date, str]:
    """解析评定周期，返回 (起始日, 结束日含当天, 展示标签)。"""
    if period_type == "month":
        try:
            y, m = map(int, (period or "").split("-"))
            first = date(y, m, 1)
            next_first = date(y + (m == 12), m % 12 + 1, 1)
        except ValueError as e:
            raise ValueError("月度周期格式应为 YYYY-MM") from e
        return first, next_first - timedelta(days=1), f"{y}年{m}月"

    if period_type == "quarter":
        raw = (period or "").upper()
        try:
            if "-Q" not in raw:
                raise ValueError
            y_part, q_part = raw.split("-Q")
            y, q = int(y_part), int(q_part)
            if not 1 <= q <= 4:
                raise ValueError
        except ValueError as e:
            raise ValueError("季度周期格式应为 YYYY-Q1 ~ YYYY-Q4") from e
        first = date(y, 3 * (q - 1) + 1, 1)
        next_first = date(y + 1, 1, 1) if q == 4 else date(y, 3 * q + 1, 1)
        return first, next_first - timedelta(days=1), f"{y}年第{q}季度"

    if period_type == "custom":
        if not start or not end:
            raise ValueError("自定义周期需同时提供起止日期")
        if start > end:
            raise ValueError("起始日期不能晚于结束日期")
        return start, end, f"{start.isoformat()} ~ {end.isoformat()}"

    raise ValueError("period_type 仅支持 month / quarter / custom")


def difficulty_weight(task: Task) -> float:
    """难度系数：三因素加权均值 1-5 → 系数 1.0-2.0，再乘优先级微调。"""
    d = sum(getattr(task, f) * w for f, w in FACTOR_WEIGHTS.items())
    base = 1.0 + 0.25 * (d - 1)
    return round(base * PRIORITY_FACTORS.get(task.priority, 1.0), 3)


def difficulty_avg(task: Task) -> float:
    return round(sum(getattr(task, f) for f in FACTOR_WEIGHTS) / len(FACTOR_WEIGHTS), 2)


def outcome_score(task: Task) -> float:
    """产出分：完成看是否按期，未完成按状态给部分分。"""
    if task.status == "done":
        if task.due_date and task.completed_at and task.completed_at.date() > task.due_date:
            return 0.8
        return 1.0
    return OUTCOME_SCORES.get(task.status, 0.15)


def follow_score(update_count: int, period_days: int) -> float:
    """跟进分：按周期长度折算更新频率，0.35-1.0。"""
    expected = max(2, round(period_days / 7))
    if update_count <= 0:
        return FOLLOW_FLOOR
    return round(min(1.0, FOLLOW_FLOOR + (1.0 - FOLLOW_FLOOR) * min(1.0, update_count / expected)), 3)


def _tier(kpi: float | None) -> str:
    if kpi is None:
        return "无数据"
    if kpi >= 80:
        return "领先"
    if kpi >= 60:
        return "稳定"
    return "需关注"


def compute_kpi(
    db: Session,
    start: date,
    end: date,
    user_ids: list[int] | None = None,
    ensure_difficulty: bool = True,
) -> dict:
    """按周期计算全员 KPI 与排名（仅管理侧调用）。

    计算前会先补齐所有未核算 / 进展已变化任务的难度（AI 优先，失败退回规则），
    保证难度加权口径一致。系统管理员不参与评分。
    """
    period_days = (end - start).days + 1
    start_dt = datetime.combine(start, time.min)
    end_dt = datetime.combine(end + timedelta(days=1), time.min)

    diff_summary = (
        difficulty.ensure_scores(db)
        if ensure_difficulty
        else {"scored": 0, "failed": 0, "pending": 0, "mode": "skipped"}
    )

    # 系统管理员是系统维护角色，不参与部门 KPI 评分与排名
    members = db.query(User).filter(User.role != "admin").order_by(User.id).all()
    if user_ids:
        members = [m for m in members if m.id in set(user_ids)]

    # 周期内相关的任务：创建早于周期结束，且未在周期开始前完成
    tasks = db.query(Task).all()
    relevant = [
        t
        for t in tasks
        if t.created_at.date() < end + timedelta(days=1)
        and (t.completed_at is None or t.completed_at.date() >= start)
    ]
    task_ids = {t.id for t in relevant}

    score_counts = dict(
        db.query(TaskDifficultyScore.task_id, func.count(TaskDifficultyScore.id))
        .filter(TaskDifficultyScore.task_id.in_(task_ids))
        .group_by(TaskDifficultyScore.task_id)
        .all()
    ) if task_ids else {}

    changes = (
        db.query(TaskChangeLog)
        .filter(TaskChangeLog.created_at >= start_dt, TaskChangeLog.created_at < end_dt)
        .all()
    )
    changes_by_task: dict[int, list[TaskChangeLog]] = defaultdict(list)
    for c in changes:
        if c.task_id in task_ids:
            changes_by_task[c.task_id].append(c)

    rows = []
    for m in members:
        my_tasks = [t for t in relevant if t.assignee_id == m.id]
        details = []
        points = 0.0
        update_total = 0
        progress_updates = 0
        done = 0
        on_time_done = 0
        stale = 0
        for t in my_tasks:
            cs = changes_by_task.get(t.id, [])
            updates = len(cs)
            p_updates = sum(1 for c in cs if c.field == "progress")
            weight = difficulty_weight(t)
            outcome = outcome_score(t)
            follow = follow_score(updates, period_days)
            task_points = round(weight * outcome * follow, 3)
            points += task_points
            update_total += updates
            progress_updates += p_updates
            if t.status == "done":
                done += 1
                if not t.due_date or (t.completed_at and t.completed_at.date() <= t.due_date):
                    on_time_done += 1
            elif updates == 0:
                stale += 1
            details.append(
                {
                    "id": t.id,
                    "title": t.title,
                    "status": t.status,
                    "priority": t.priority,
                    "difficulty_avg": difficulty_avg(t),
                    "weight": weight,
                    "outcome": outcome,
                    "follow": follow,
                    "points": task_points,
                    "updates": updates,
                    "progress_updates": p_updates,
                    "progress": (t.progress or "")[:200],
                    "difficulty_source": t.difficulty_source or "default",
                    "difficulty_reason": (t.difficulty_reason or "")[:200],
                    "difficulty_scored_at": (
                        t.difficulty_scored_at.isoformat() if t.difficulty_scored_at else None
                    ),
                    "difficulty_score_count": int(score_counts.get(t.id, 0)),
                }
            )
        details.sort(key=lambda d: d["points"], reverse=True)
        by_status = {
            s: sum(1 for t in my_tasks if t.status == s)
            for s in ("todo", "in_progress", "blocked", "done")
        }
        rows.append(
            {
                "user_id": m.id,
                "name": m.name,
                "raw_score": round(points, 2),
                "task_total": len(my_tasks),
                "task_done": by_status["done"],
                "task_in_progress": by_status["in_progress"],
                "task_blocked": by_status["blocked"],
                "task_todo": by_status["todo"],
                "weighted_output": round(points, 2),
                "updates": update_total,
                "progress_updates": progress_updates,
                "stale_tasks": stale,
                "on_time_rate": round(on_time_done / done, 2) if done else 0.0,
                "tasks": details,
            }
        )

    max_raw = max((r["raw_score"] for r in rows), default=0.0)
    for r in rows:
        if r["task_total"] == 0:
            r["kpi_score"] = None
            r["tier"] = "无数据"
        else:
            r["kpi_score"] = round(100 * r["raw_score"] / max_raw, 1) if max_raw > 0 else 0.0
            r["tier"] = _tier(r["kpi_score"])

    ranked = sorted(
        [r for r in rows if r["kpi_score"] is not None],
        key=lambda r: (r["kpi_score"], r["task_done"], r["on_time_rate"]),
        reverse=True,
    )
    for i, r in enumerate(ranked, start=1):
        r["rank"] = i
    for r in rows:
        if r["kpi_score"] is None:
            r["rank"] = None

    # 无数据的成员排在最后
    ordered = ranked + [r for r in rows if r["kpi_score"] is None]
    scored = [r["kpi_score"] for r in rows if r["kpi_score"] is not None]
    return {
        "period": {
            "type": "custom",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "days": period_days,
        },
        "summary": {
            "member_count": len(rows),
            "scored_count": len(scored),
            "max_raw": round(max_raw, 2),
            "avg_kpi": round(sum(scored) / len(scored), 1) if scored else 0.0,
            "total_updates": sum(r["updates"] for r in rows),
            "stale_tasks": sum(r["stale_tasks"] for r in rows),
            # 本次计算前补齐的难度核算统计
            "difficulty_scored": diff_summary.get("scored", 0),
            "difficulty_failed": diff_summary.get("failed", 0),
            "difficulty_pending": diff_summary.get("pending", 0),
            "difficulty_mode": diff_summary.get("mode", "none"),
            "excluded_admin": True,
        },
        "members": ordered,
    }
