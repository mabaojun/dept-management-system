"""系统配置读写：DB（system_configs 表）中的设置覆盖 .env 默认值。"""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import SystemConfig, UserAiConfig

# AI 配置的存储键
KEY_LLM_API_KEY = "llm_api_key"
KEY_LLM_BASE_URL = "llm_base_url"
KEY_LLM_MODEL = "llm_model"


def _db_get(db: Session, key: str) -> str | None:
    row = db.get(SystemConfig, key)
    return row.value if row else None


def get_llm_config(db: Session) -> dict:
    """返回统一 LLM 配置；DB 未设置的项回退到 .env 默认值。"""
    s = get_settings()
    return {
        "api_key": _db_get(db, KEY_LLM_API_KEY) or s.LLM_API_KEY,
        "base_url": _db_get(db, KEY_LLM_BASE_URL) or s.LLM_BASE_URL,
        "model": _db_get(db, KEY_LLM_MODEL) or s.LLM_MODEL,
    }


def get_llm_config_for(db: Session, user_id: int | None = None) -> dict:
    """解析生效 LLM 配置：个人配置非空字段优先，逐字段回退统一配置。

    user_id 为 None（定时任务等系统场景）时直接返回统一配置。
    """
    cfg = get_llm_config(db)
    if user_id is None:
        return cfg
    row = db.get(UserAiConfig, user_id)
    if row is None:
        return cfg
    return {
        "api_key": row.api_key or cfg["api_key"],
        "base_url": row.base_url or cfg["base_url"],
        "model": row.model or cfg["model"],
    }


def set_llm_config(
    db: Session,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> None:
    """更新 LLM 配置。None=保持不变；空串=清除（回退 .env 默认值）。"""
    for key, value in (
        (KEY_LLM_API_KEY, api_key),
        (KEY_LLM_BASE_URL, base_url),
        (KEY_LLM_MODEL, model),
    ):
        if value is None:
            continue
        if value == "":
            row = db.get(SystemConfig, key)
            if row:
                db.delete(row)
        else:
            row = db.get(SystemConfig, key)
            if row:
                row.value = value
            else:
                db.add(SystemConfig(key=key, value=value))
    db.commit()


def set_user_llm_config(
    db: Session,
    user_id: int,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> None:
    """更新个人 AI 配置。None=保持不变；空串=清除（回退统一配置）。"""
    row = db.get(UserAiConfig, user_id)
    if row is None:
        row = UserAiConfig(user_id=user_id)
        db.add(row)
    for field, value in (("api_key", api_key), ("base_url", base_url), ("model", model)):
        if value is not None:
            setattr(row, field, value.strip())
    db.commit()
