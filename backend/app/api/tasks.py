from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import MANAGEMENT_ROLES, get_current_user, require_roles
from app.db.base import get_db
from app.models import Task, TaskChangeLog, TaskDifficultyScore, User
from app.schemas import (
    DifficultyEstimateIn,
    DifficultyScoreOut,
    TaskChangeLogOut,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.services import ai, difficulty

router = APIRouter(prefix="/tasks", tags=["tasks"])

VALID_STATUS = ("todo", "in_progress", "done", "blocked")
VALID_PRIORITY = ("low", "mid", "high", "urgent")

# 改动记录中的字段中文名
FIELD_LABELS = {
    "title": "标题",
    "description": "任务详情",
    "progress": "进展叙述",
    "assignee_id": "负责人",
    "priority": "优先级",
    "status": "状态",
    "due_date": "截止日期",
    "difficulty_process": "流程复杂度",
    "difficulty_cross_dept": "跨部门协作",
    "difficulty_client": "客户协调难度",
}

# 成员（非管理侧）可自行维护的字段：状态 + 详情 + 进展叙述
STAFF_EDITABLE_FIELDS = ("status", "description", "progress")

# 任务难度三因素：1-5 分
DIFFICULTY_FIELDS = ("difficulty_process", "difficulty_cross_dept", "difficulty_client")


def _scope_query(user: User, db: Session):
    """成员只能看到分配给自己的任务；管理侧可见全部。"""
    q = db.query(Task)
    if user.role not in MANAGEMENT_ROLES:
        q = q.filter(Task.assignee_id == user.id)
    return q


@router.get("", response_model=list[TaskOut])
def list_tasks(
    status: str | None = None,
    assignee_id: int | None = None,
    archived: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """archived=False 返回进行中清单，archived=True 查看存档。"""
    q = _scope_query(user, db).filter(Task.archived == archived)
    if status:
        q = q.filter(Task.status == status)
    if assignee_id and user.role in MANAGEMENT_ROLES:
        q = q.filter(Task.assignee_id == assignee_id)
    return q.order_by(Task.updated_at.desc()).all()


@router.post("", response_model=list[TaskOut], status_code=201)
def create_task(
    body: TaskCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """全员可建任务。成员只能给自己建；管理侧可指定负责人。

    指定协作人时，按「负责人 + 每位协作人」各生成一条内容相同的独立任务，
    便于各人分别跟进自己的进展。
    """
    if body.priority not in VALID_PRIORITY:
        raise HTTPException(status_code=400, detail="无效的优先级")
    difficulty_values = {f: getattr(body, f) for f in DIFFICULTY_FIELDS}
    _check_difficulty(difficulty_values)
    # 成员（非管理侧）只能给自己建任务
    assignee_id = body.assignee_id if user.role in MANAGEMENT_ROLES else user.id
    if db.get(User, assignee_id) is None:
        raise HTTPException(status_code=400, detail="负责人不存在")
    # 难度仅管理侧可评：成员自建任务一律使用默认 3 分，避免自评放水
    if user.role not in MANAGEMENT_ROLES:
        difficulty_values = {f: 3 for f in DIFFICULTY_FIELDS}
    # 协作人去重，且不与负责人重复
    collaborator_ids = [
        cid for cid in dict.fromkeys(body.collaborator_ids) if cid != assignee_id
    ]
    for cid in collaborator_ids:
        if db.get(User, cid) is None:
            raise HTTPException(status_code=400, detail="协作人不存在")

    base = body.model_dump(exclude={"collaborator_ids", "assignee_id", *DIFFICULTY_FIELDS})
    base.update(difficulty_values)
    tasks = [
        Task(**base, assignee_id=rid, creator_id=user.id)
        for rid in (assignee_id, *collaborator_ids)
    ]
    db.add_all(tasks)
    # 先 flush 拿到自增 id，人工难度基线在同一事务内写入，最后统一提交：
    # 任一步失败都整体回滚，避免「提示失败但任务已入库」导致重复建任务。
    db.flush()
    # 管理侧显式调整过难度 → 记为人工基线；仍为默认 3/3/3 的任务留待 AI 按进展核算
    if user.role in MANAGEMENT_ROLES and any(
        getattr(t, f) != 3 for t in tasks for f in DIFFICULTY_FIELDS
    ):
        for t in tasks:
            difficulty.record_manual(db, t, operator=user.name)
    db.commit()
    for t in tasks:
        db.refresh(t)
    return tasks


@router.post("/estimate-difficulty")
def estimate_difficulty(
    body: DifficultyEstimateIn,
    user: User = Depends(get_current_user),
):
    """按任务标题、详情与当前进展预评估难度，供管理侧创建/编辑时预填。"""
    if user.role not in MANAGEMENT_ROLES:
        raise HTTPException(status_code=403, detail="仅管理侧可评估任务难度")
    return ai.estimate_difficulty(
        body.title,
        body.description,
        progress=body.progress,
        status=body.status,
        user_id=user.id,
    )


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    body: TaskUpdate,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    is_manager = user.role in MANAGEMENT_ROLES
    if not is_manager and task.assignee_id != user.id:
        raise HTTPException(status_code=403, detail="只能操作自己的任务")

    changes = body.model_dump(exclude_unset=True)
    if not is_manager:
        # 成员可维护：状态、任务详情、进展叙述
        changes = {k: v for k, v in changes.items() if k in STAFF_EDITABLE_FIELDS}
    if "priority" in changes and changes["priority"] not in VALID_PRIORITY:
        raise HTTPException(status_code=400, detail="无效的优先级")
    _check_difficulty(changes)
    if "status" in changes:
        if changes["status"] not in VALID_STATUS:
            raise HTTPException(status_code=400, detail="无效的状态")
        if changes["status"] == "done" and task.status != "done":
            task.completed_at = datetime.now(timezone.utc)
        elif changes["status"] != "done":
            task.completed_at = None

    # 审计：逐字段比对旧值，有实际变化才记录
    logs = []
    changed_fields: set[str] = set()
    for k, v in changes.items():
        old = getattr(task, k)
        if _fmt(old) != _fmt(v):
            changed_fields.add(k)
            logs.append(
                TaskChangeLog(
                    task_id=task.id,
                    user_id=user.id,
                    field=k,
                    old_value=_fmt(old),
                    new_value=_fmt(v),
                )
            )
    for k, v in changes.items():
        setattr(task, k, v)
    db.add_all(logs)
    db.commit()

    if changed_fields & set(DIFFICULTY_FIELDS) and is_manager:
        # 管理侧手动校准：立即固化基线，阻止后台 AI 覆盖
        difficulty.record_manual(db, task, operator=user.name)
        db.commit()
    elif changed_fields & {"title", "description", "progress", "status"}:
        # 实际进展变化 → 后台按新进展重新核算，历史表会多一条记录
        background_tasks.add_task(difficulty.rescore_task, task.id, user.id, False)

    db.refresh(task)
    return task


def _check_difficulty(values: dict):
    """难度三因素取值范围校验：1-5。"""
    for f in DIFFICULTY_FIELDS:
        v = values.get(f)
        if v is not None and not 1 <= v <= 5:
            raise HTTPException(status_code=400, detail="难度分值须为 1-5")


def _fmt(v: object) -> str:
    """统一转字符串比对/存储，None 视为空串。"""
    return "" if v is None else str(v)


@router.get("/{task_id}/changes", response_model=list[TaskChangeLogOut])
def list_task_changes(
    task_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """任务改动记录（审计日志）。"""
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if user.role not in MANAGEMENT_ROLES and task.assignee_id != user.id:
        raise HTTPException(status_code=403, detail="只能查看自己任务的改动记录")
    rows = (
        db.query(TaskChangeLog)
        .filter(TaskChangeLog.task_id == task_id)
        .order_by(TaskChangeLog.created_at.desc(), TaskChangeLog.id.desc())
        .limit(100)
        .all()
    )
    names = {u.id: u.name for u in db.query(User).all()}
    return [
        TaskChangeLogOut(
            id=r.id,
            task_id=r.task_id,
            user_id=r.user_id,
            user_name=names.get(r.user_id, str(r.user_id)),
            field=r.field,
            old_value=r.old_value,
            new_value=r.new_value,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{task_id}/difficulty-scores", response_model=list[DifficultyScoreOut])
def list_difficulty_scores(
    task_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """任务难度核算历史（按时间倒序）：每次随进展重算都会留痕。"""
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if user.role not in MANAGEMENT_ROLES and task.assignee_id != user.id:
        raise HTTPException(status_code=403, detail="只能查看自己任务的难度核算记录")
    return (
        db.query(TaskDifficultyScore)
        .filter(TaskDifficultyScore.task_id == task_id)
        .order_by(TaskDifficultyScore.created_at.desc(), TaskDifficultyScore.id.desc())
        .limit(100)
        .all()
    )


@router.post("/{task_id}/difficulty/rescore", response_model=TaskOut)
def rescore_difficulty(
    task_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """管理侧手动触发一次难度重算（按当前实际进展）。"""
    result = difficulty.rescore_task(task_id, user_id=user.id, force=True)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail="任务不存在")
    task = db.get(Task, task_id)
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=204)
def delete_task(
    task_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    db.delete(task)
    db.commit()


@router.post("/{task_id}/archive", response_model=TaskOut)
def archive_task(
    task_id: int,
    _: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """已结束任务存档：从主清单移入存档区。"""
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "done":
        raise HTTPException(status_code=400, detail="仅已完成的任务可存档")
    task.archived = True
    db.commit()
    db.refresh(task)
    return task


@router.post("/{task_id}/reopen", response_model=TaskOut)
def reopen_task(
    task_id: int,
    _: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """重新下发：存档任务恢复为待开始，回到主任务清单。"""
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not task.archived:
        raise HTTPException(status_code=400, detail="该任务不在存档中")
    task.archived = False
    task.status = "todo"
    task.completed_at = None
    db.commit()
    db.refresh(task)
    return task
