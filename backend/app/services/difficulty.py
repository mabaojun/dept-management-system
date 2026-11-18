"""任务难度多次核算：内容指纹 + AI 批量评分 + 历史留痕。

设计口径：
- 难度不是一次性字段。标题 / 详情 / 进展叙述 / 状态任一变化，内容指纹即失效，
  标记为「待核算」；任务进展更新后由后台任务即时重算，另有每日 03:00 全量兜底。
- 每次核算都写入 task_difficulty_scores 历史表；tasks 表保留最新分值供 KPI 直接使用。
- KPI 计算前先补齐所有「未核算 / 已失效」任务，保证难度参与加权的口径一致。
- LLM 不可用时退回规则估算（source=rule），不阻塞 KPI，也不伪造 AI 结果。
"""
import hashlib
import json
import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.models import Task, TaskDifficultyScore
from app.services import ai

logger = logging.getLogger("difficulty")

# 同一进程内串行核算，避免后台任务 / KPI / 每日任务并发重复写历史
_SCORE_LOCK = threading.Lock()



def content_digest(task: Task) -> str:
    """核算输入指纹：标题+详情+进展+状态。任一变化都应重新核算。"""
    payload = json.dumps(
        {
            "title": task.title or "",
            "description": task.description or "",
            "progress": task.progress or "",
            "status": task.status or "",
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def needs_rescore(task: Task) -> bool:
    """是否需要（重新）核算难度。旧数据无核算时间，首次会全部纳入。

    规则兜底（通常是 LLM 超时/失败）保留 12 小时后再重试，避免每次打开 KPI
    都重复请求已经故障的模型；每日 03:00 调度会自然重试。
    """
    if task.difficulty_scored_at is None:
        return True
    if (task.difficulty_digest or "") != content_digest(task):
        return True
    if (task.difficulty_source or "") == "rule":
        return datetime.now() - task.difficulty_scored_at > timedelta(hours=12)
    return False


def previous_scores(task: Task) -> dict | None:
    if task.difficulty_scored_at is None:
        return None
    return {
        "process": task.difficulty_process,
        "cross_dept": task.difficulty_cross_dept,
        "client": task.difficulty_client,
    }


def _task_payload(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description or "",
        "progress": task.progress or "",
        "status": task.status,
        "previous": previous_scores(task),
    }


def _clamp(value: object) -> int:
    try:
        return max(1, min(5, int(value)))
    except (TypeError, ValueError):
        return 3


def apply_score(
    db: Session,
    task: Task,
    data: dict,
    source: str,
    digest: str | None = None,
) -> TaskDifficultyScore:
    """把一次核算结果写入任务当前值 + 历史表（调用方负责 commit）。"""
    task.difficulty_process = _clamp(data.get("process"))
    task.difficulty_cross_dept = _clamp(data.get("cross_dept"))
    task.difficulty_client = _clamp(data.get("client"))
    task.difficulty_scored_at = datetime.now()
    task.difficulty_source = source
    task.difficulty_reason = str(data.get("reason", ""))[:300]
    task.difficulty_digest = digest or content_digest(task)
    record = TaskDifficultyScore(
        task_id=task.id,
        difficulty_process=task.difficulty_process,
        difficulty_cross_dept=task.difficulty_cross_dept,
        difficulty_client=task.difficulty_client,
        reason=task.difficulty_reason,
        source=source,
        digest=task.difficulty_digest,
        status=task.status or "",
        progress_snapshot=(task.progress or "")[:2000],
    )
    db.add(record)
    return record


def record_manual(db: Session, task: Task, operator: str = "管理员") -> TaskDifficultyScore:
    """管理侧手工校准难度：刷新当前值与指纹，并留一条 manual 历史。"""
    task.difficulty_scored_at = datetime.now()
    task.difficulty_source = "manual"
    task.difficulty_reason = f"{operator}手动调整"
    task.difficulty_digest = content_digest(task)
    record = TaskDifficultyScore(
        task_id=task.id,
        difficulty_process=task.difficulty_process,
        difficulty_cross_dept=task.difficulty_cross_dept,
        difficulty_client=task.difficulty_client,
        reason=task.difficulty_reason,
        source="manual",
        digest=task.difficulty_digest,
        status=task.status or "",
        progress_snapshot=(task.progress or "")[:2000],
    )
    db.add(record)
    return record


def _score_one(db: Session, task: Task, user_id: int | None = None) -> str:
    """单任务核算，返回实际使用的来源（ai/rule）。"""
    payload = _task_payload(task)
    try:
        data = ai.estimate_difficulty(
            task.title,
            task.description or "",
            progress=task.progress or "",
            status=task.status or "",
            previous=payload["previous"],
            user_id=user_id,
        )
        source = "rule" if ai.is_mock_mode(user_id) else "ai"
    except Exception:  # noqa: BLE001 LLM 故障时退回规则，保证 KPI 仍可计算
        logger.exception("AI 难度核算失败 task_id=%s，改用规则兜底", task.id)
        data = ai.fallback_difficulty(payload)
        source = "rule"
    apply_score(db, task, data, source)
    return source


def ensure_scores(
    db: Session,
    tasks: list[Task] | None = None,
    user_id: int | None = None,
    batch_size: int = 6,
    force: bool = False,
) -> dict:
    """补齐所有未核算 / 已失效任务的难度；返回本次核算统计。

    force=True 时无视指纹全部重算（管理侧手动刷新用）。
    """
    with _SCORE_LOCK:
        scope = tasks if tasks is not None else db.query(Task).all()
        pending = list(scope) if force else [t for t in scope if needs_rescore(t)]
        if not pending:
            return {"scored": 0, "failed": 0, "pending": 0, "mode": "none"}

        mode = "mock" if ai.is_mock_mode(user_id) else "ai"
        scored = 0
        failed = 0
        for i in range(0, len(pending), batch_size):
            chunk = pending[i : i + batch_size]
            results: dict[int, dict] = {}
            batch_failed = False
            if mode == "ai":
                try:
                    results = ai.estimate_difficulty_batch(
                        [_task_payload(t) for t in chunk], user_id=user_id
                    )
                except Exception:  # noqa: BLE001 批量超时/失败：本批规则兜底，避免阻塞 KPI
                    logger.exception("AI 批量难度核算失败，本批改用规则兜底")
                    db.rollback()
                    batch_failed = True

            for task in chunk:
                data = results.get(task.id)
                source = "ai"
                if batch_failed or not data:
                    if mode == "mock":
                        data = ai.fallback_difficulty(_task_payload(task))
                        source = "rule"
                    elif batch_failed:
                        data = ai.fallback_difficulty(_task_payload(task))
                        source = "rule"
                        failed += 1
                    else:
                        try:
                            data = ai.estimate_difficulty(
                                task.title,
                                task.description or "",
                                progress=task.progress or "",
                                status=task.status or "",
                                previous=previous_scores(task),
                                user_id=user_id,
                            )
                            source = "ai"
                        except Exception:  # noqa: BLE001 单条失败也不阻塞整批
                            logger.exception("AI 单条难度核算失败 task_id=%s，改用规则兜底", task.id)
                            data = ai.fallback_difficulty(_task_payload(task))
                            source = "rule"
                            failed += 1
                apply_score(db, task, data, source)
                scored += 1
            db.commit()

        logger.info("任务难度核算完成：本次 %s 项，失败 %s 项，模式 %s", scored, failed, mode)
        return {
            "scored": scored,
            "failed": failed,
            "pending": max(0, len(pending) - scored),
            "mode": mode,
        }


def rescore_task(task_id: int, user_id: int | None = None, force: bool = False) -> dict:
    """按任务 ID 重新核算（供进度更新后的后台任务 / 管理侧手动刷新调用）。"""
    with _SCORE_LOCK, SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None:
            return {"ok": False, "reason": "任务不存在"}
        if not force and not needs_rescore(task):
            return {"ok": True, "skipped": True, "reason": "进展未变化，无需重算"}
        source = _score_one(db, task, user_id=user_id)
        db.commit()
        return {
            "ok": True,
            "skipped": False,
            "source": source,
            "task_id": task.id,
            "process": task.difficulty_process,
            "cross_dept": task.difficulty_cross_dept,
            "client": task.difficulty_client,
            "scored_at": task.difficulty_scored_at.isoformat() if task.difficulty_scored_at else None,
        }


def refresh_all(db: Session, user_id: int | None = None, force: bool = False) -> dict:
    """每日兜底：把所有失效任务重新核算一遍；管理侧可 force 全量重算。"""
    return ensure_scores(db, user_id=user_id, force=force)
