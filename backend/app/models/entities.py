from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(64))
    # admin=系统管理员 / manager=部门管理者 / staff=部门成员
    role: Mapped[str] = mapped_column(String(16), default="staff")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    assignee_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # low / mid / high / urgent
    priority: Mapped[str] = mapped_column(String(16), default="mid")
    # todo / in_progress / done / blocked
    status: Mapped[str] = mapped_column(String(16), default="todo", index=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 已结束任务归档：默认不进任务列表，管理者可重新下发
    archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    # 当前进展叙述：负责人在界面上更新
    progress: Mapped[str] = mapped_column(Text, default="")
    # 任务难度三因素（1-5 分）：取最新一次核算结果（AI 多次核算 / 管理侧手工校准）
    difficulty_process: Mapped[int] = mapped_column(Integer, default=3)
    difficulty_cross_dept: Mapped[int] = mapped_column(Integer, default=3)
    difficulty_client: Mapped[int] = mapped_column(Integer, default=3)
    # 难度核算元信息：最近核算时间 / 来源 / 依据 / 核算内容指纹
    # source: ai=AI 按实际进展核算 / manual=管理员手工调整 / rule=无 LLM 时规则兜底
    difficulty_scored_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    difficulty_source: Mapped[str] = mapped_column(String(16), default="")
    difficulty_reason: Mapped[str] = mapped_column(Text, default="")
    # 内容指纹：标题/详情/进展/状态变化后自动失效，触发下一次核算
    difficulty_digest: Mapped[str] = mapped_column(String(64), default="")

    changes: Mapped[list["TaskChangeLog"]] = relationship(
        "TaskChangeLog", back_populates="task", cascade="all, delete-orphan"
    )
    difficulty_scores: Mapped[list["TaskDifficultyScore"]] = relationship(
        "TaskDifficultyScore", back_populates="task", cascade="all, delete-orphan"
    )


class TaskDifficultyScore(Base):
    """任务难度核算历史：同一个任务可随实际进展多次核算，保留每次结果。

    KPI 使用 tasks 表上的最新分值，本表用于审计与解释「难度是怎么变过来的」。
    """

    __tablename__ = "task_difficulty_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), index=True)
    difficulty_process: Mapped[int] = mapped_column(Integer, default=3)
    difficulty_cross_dept: Mapped[int] = mapped_column(Integer, default=3)
    difficulty_client: Mapped[int] = mapped_column(Integer, default=3)
    reason: Mapped[str] = mapped_column(Text, default="")
    # ai / manual / rule
    source: Mapped[str] = mapped_column(String(16), default="ai")
    # 本次核算所依据的内容指纹
    digest: Mapped[str] = mapped_column(String(64), default="")
    # 核算时任务状态与进展快照（摘要），便于回看历史
    status: Mapped[str] = mapped_column(String(16), default="")
    progress_snapshot: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    task: Mapped[Task] = relationship("Task", back_populates="difficulty_scores")


class TaskChangeLog(Base):
    """任务改动审计：谁在何时把哪个字段从什么改成什么。"""

    __tablename__ = "task_change_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # 被改动的字段名：title/description/progress/status/priority/assignee_id/due_date
    field: Mapped[str] = mapped_column(String(32))
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    task: Mapped[Task] = relationship("Task", back_populates="changes")


class WorkLog(Base):
    __tablename__ = "worklogs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    log_date: Mapped[date] = mapped_column(Date, index=True)
    content: Mapped[str] = mapped_column(Text)
    # AI 解析后的结构化结果（无则未解析）
    parsed: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PerformanceReview(Base):
    __tablename__ = "performance_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    content: Mapped[dict] = mapped_column(JSON)  # AI 参考意见
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PeriodReport(Base):
    """阶段工作总结：每周二/周五 17:00 结合改动日志自动生成。"""

    __tablename__ = "period_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # midweek=周二简报 / weekly=周五周报
    kind: Mapped[str] = mapped_column(String(16), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    content: Mapped[dict] = mapped_column(JSON)  # 总结 + 任务进展明细
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class SystemConfig(Base):
    """系统配置（键值对）：DB 中显式设置的项覆盖 .env 默认值。"""

    __tablename__ = "system_configs"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(512), default="")


class KnowledgeItem(Base):
    """知识库条目：全员零散收集，AI 建立索引，admin 负责编辑/删除/置顶。"""

    __tablename__ = "knowledge_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200))
    # 政策 / 产品方案 / 项目 / 流程 / 通知 / 其他
    category: Mapped[str] = mapped_column(String(32), index=True)
    content: Mapped[str] = mapped_column(Text, default="")
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # AI/规则索引：一句话摘要（列表展示 + 检索）
    summary: Mapped[str] = mapped_column(Text, default="")
    # 检索关键词数组
    keywords: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # AI 分类建议（不覆盖用户所选，仅参考提示）
    suggested_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # ""=未索引 / "ai"=LLM 索引 / "rule"=规则索引
    index_kind: Mapped[str] = mapped_column(String(8), default="")
    # 公告栏置顶：置顶条目在首页公告栏固定显示（仅 admin 可设置）
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    files: Mapped[list["KnowledgeFile"]] = relationship(
        "KnowledgeFile", back_populates="item", cascade="all, delete-orphan"
    )


class KnowledgeFile(Base):
    """知识附件：物理文件存 uploads/knowledge/，抽取文本用于 AI 索引与问答。"""

    __tablename__ = "knowledge_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    knowledge_id: Mapped[int] = mapped_column(ForeignKey("knowledge_items.id"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(128))
    size: Mapped[int] = mapped_column(Integer, default=0)
    # 抽取文本（截断存储）；不支持抽取的类型为空串
    content_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    item: Mapped[KnowledgeItem] = relationship("KnowledgeItem", back_populates="files")


class UserAiConfig(Base):
    """个人 AI 配置：未设置的项逐字段回退统一配置（DB → .env）。"""

    __tablename__ = "user_ai_configs"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    api_key: Mapped[str] = mapped_column(String(256), default="")
    base_url: Mapped[str] = mapped_column(String(256), default="")
    model: Mapped[str] = mapped_column(String(64), default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WeatherReport(Base):
    """天气播报：定时脚本每天 0 点/12 点抓取平阴县天气并由 AI 生成规范文本。"""

    __tablename__ = "weather_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_date: Mapped[date] = mapped_column(Date, index=True)
    raw: Mapped[dict] = mapped_column(JSON)  # 原始天气数据
    text: Mapped[str] = mapped_column(Text)  # AI 规范播报文本
    # 暴雨/大风/高温/低温/雷电/冰雪/雾霾等特殊天气
    alert: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
