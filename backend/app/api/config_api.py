"""系统配置 API：AI 接口的查看 / 修改 / 连通性测试。

- /config/ai*：统一配置（仅管理员）
- /config/ai/my*：个人 AI 配置（登录用户，逐字段回退统一配置）
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.db.base import get_db
from app.models import User, UserAiConfig
from app.schemas import AiConfigIn, AiConfigOut, MyAiConfigOut
from app.services import ai
from app.services.sysconfig import (
    get_llm_config,
    get_llm_config_for,
    set_llm_config,
    set_user_llm_config,
)

router = APIRouter(prefix="/config", tags=["config"])


def _build_out(db: Session) -> AiConfigOut:
    cfg = get_llm_config(db)
    api_key = cfg["api_key"]
    return AiConfigOut(
        base_url=cfg["base_url"],
        model=cfg["model"],
        api_key_set=bool(api_key),
        api_key_tail=api_key[-4:] if api_key else "",
        mock_mode=not api_key,
    )


@router.get("/ai", response_model=AiConfigOut)
def get_ai_config(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return _build_out(db)


@router.put("/ai", response_model=AiConfigOut)
def update_ai_config(
    body: AiConfigIn,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if body.base_url is not None and body.base_url and not body.base_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Base URL 必须以 http:// 或 https:// 开头")
    if body.model is not None and body.model == "":
        raise HTTPException(status_code=400, detail="模型名称不能为空")
    set_llm_config(db, api_key=body.api_key, base_url=body.base_url, model=body.model)
    return _build_out(db)


@router.post("/ai/test")
def test_ai_config(
    _: User = Depends(require_roles("admin")),
):
    """发送一条极小请求验证 AI 接口连通性。"""
    if ai.is_mock_mode():
        raise HTTPException(status_code=400, detail="尚未配置 API Key，无法测试")
    try:
        reply = ai.test_connection()
    except Exception as e:  # 网络/鉴权/模型名错误等
        raise HTTPException(status_code=400, detail=f"连接失败：{e}") from e
    return {"ok": True, "reply": reply}


# ── 个人 AI 配置（登录用户）──


def _build_my_out(db: Session, user: User) -> MyAiConfigOut:
    personal = db.get(UserAiConfig, user.id)
    effective = get_llm_config_for(db, user.id)
    p_key = personal.api_key if personal else ""
    return MyAiConfigOut(
        base_url=effective["base_url"],
        model=effective["model"],
        mock_mode=not effective["api_key"],
        using_personal=bool(p_key),
        personal_api_key_set=bool(p_key),
        personal_api_key_tail=p_key[-4:] if p_key else "",
        personal_base_url=personal.base_url if personal else "",
        personal_model=personal.model if personal else "",
    )


@router.get("/ai/my", response_model=MyAiConfigOut)
def get_my_ai_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """查看个人 AI 配置与当前生效配置。"""
    return _build_my_out(db, user)


@router.put("/ai/my", response_model=MyAiConfigOut)
def update_my_ai_config(
    body: AiConfigIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """绑定/修改/清除个人 AI 配置。语义：None=保持不变，空串=清除（回退统一配置）。"""
    if body.base_url and not body.base_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Base URL 必须以 http:// 或 https:// 开头")
    set_user_llm_config(db, user.id, api_key=body.api_key, base_url=body.base_url, model=body.model)
    return _build_my_out(db, user)


@router.post("/ai/my/test")
def test_my_ai_config(
    user: User = Depends(get_current_user),
):
    """按本人生效配置（个人优先，回退统一）测试连通性。"""
    if ai.is_mock_mode(user_id=user.id):
        raise HTTPException(status_code=400, detail="您未绑定个人 Key 且统一配置也未设置，无法测试")
    try:
        reply = ai.test_connection(user_id=user.id)
    except Exception as e:  # 网络/鉴权/模型名错误等
        raise HTTPException(status_code=400, detail=f"连接失败：{e}") from e
    return {"ok": True, "reply": reply}
