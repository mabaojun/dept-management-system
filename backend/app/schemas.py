from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


# ── Auth / Users ──
class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    name: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreate(BaseModel):
    username: str
    password: str
    name: str
    role: str = "staff"


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str


class ResetPasswordIn(BaseModel):
    new_password: str


# ── AI 配置 ──
class AiConfigOut(BaseModel):
    base_url: str
    model: str
    api_key_set: bool
    api_key_tail: str  # 密钥末 4 位，用于确认已配置
    mock_mode: bool


class AiConfigIn(BaseModel):
    base_url: str | None = None  # None=保持不变
    model: str | None = None
    api_key: str | None = None  # None=保持不变，空串=清除


# ── Tasks ──
class TaskCreate(BaseModel):
    title: str
    description: str = ""
    assignee_id: int
    # 协作人：创建时按负责人+每位协作人生成各自独立的任务
    collaborator_ids: list[int] = []
    priority: str = "mid"
    due_date: date | None = None
    # 任务难度三因素（1-5 分）
    difficulty_process: int = 3
    difficulty_cross_dept: int = 3
    difficulty_client: int = 3


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    progress: str | None = None  # 当前进展叙述
    assignee_id: int | None = None
    priority: str | None = None
    status: str | None = None
    due_date: date | None = None
    difficulty_process: int | None = None
    difficulty_cross_dept: int | None = None
    difficulty_client: int | None = None


class DifficultyEstimateIn(BaseModel):
    title: str
    description: str = ""
    progress: str = ""
    status: str = ""


class DifficultyScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    difficulty_process: int
    difficulty_cross_dept: int
    difficulty_client: int
    reason: str
    source: str
    status: str
    progress_snapshot: str
    created_at: datetime


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    progress: str
    assignee_id: int
    creator_id: int
    priority: str
    status: str
    due_date: date | None
    created_at: datetime
    completed_at: datetime | None
    archived: bool
    difficulty_process: int
    difficulty_cross_dept: int
    difficulty_client: int
    difficulty_scored_at: datetime | None
    difficulty_source: str
    difficulty_reason: str


class TaskChangeLogOut(BaseModel):
    id: int
    task_id: int
    user_id: int
    user_name: str
    field: str
    old_value: str | None
    new_value: str | None
    created_at: datetime


# ── WorkLogs ──
class WorkLogCreate(BaseModel):
    log_date: date
    content: str


class WorkLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    log_date: date
    content: str
    parsed: dict[str, Any] | None
    created_at: datetime


# ── Analysis ──
class MonthlyReviewIn(BaseModel):
    month: str  # YYYY-MM
    user_id: int | None = None


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    month: str
    content: dict[str, Any]
    created_at: datetime


# ── 阶段工作总结 ──
class ReportGenerateIn(BaseModel):
    # weekly=周五周报（本周一至今） / midweek=周二简报（上周六至今）
    kind: str = "weekly"


class PeriodReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    period_start: date
    period_end: date
    content: dict[str, Any]
    created_at: datetime


# ── Dashboard ──
class DashboardSummary(BaseModel):
    task_total: int
    task_done: int
    completion_rate: float
    worklog_month_count: int
    task_stats: dict[str, int]
    completion_trend: list[dict[str, Any]]
    member_load: list[dict[str, Any]]
    recent_tasks: list[TaskOut]


# ── 知识库 ──
class KnowledgeCreate(BaseModel):
    title: str
    category: str
    content: str = ""


class KnowledgeUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    content: str | None = None


class KnowledgePinIn(BaseModel):
    pinned: bool


class KnowledgeFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_name: str
    size: int
    created_at: datetime


class KnowledgeOut(BaseModel):
    id: int
    title: str
    category: str
    content: str
    creator_id: int
    creator_name: str = ""
    summary: str
    keywords: list[str] | None
    suggested_category: str | None
    index_kind: str
    pinned: bool
    created_at: datetime
    updated_at: datetime
    files: list[KnowledgeFileOut]


class KnowledgePageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[KnowledgeOut]


class KnowledgeAskIn(BaseModel):
    question: str


class KnowledgeAskOut(BaseModel):
    answer: str
    references: list[dict[str, Any]]


# ── 个人 AI 配置 ──
class MyAiConfigOut(BaseModel):
    # 生效配置（个人非空字段优先，回退统一配置）
    base_url: str
    model: str
    mock_mode: bool
    using_personal: bool  # 当前是否走个人 API Key
    # 个人配置现状（空=跟随统一）
    personal_api_key_set: bool
    personal_api_key_tail: str
    personal_base_url: str
    personal_model: str


# ── 天气 ──
class WeatherCurrentOut(BaseModel):
    text: str
    alert: bool
    report_date: date | None = None
    fetched_at: datetime | None = None
