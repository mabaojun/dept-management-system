"""知识库 API：全员收集/检索/问答/下载，admin 编辑/删除/置顶/重建索引。"""
import re

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
)
from fastapi.responses import FileResponse
from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.db.base import get_db
from app.models import KnowledgeFile, KnowledgeItem, User
from app.schemas import (
    KnowledgeAskIn,
    KnowledgeAskOut,
    KnowledgeOut,
    KnowledgePageOut,
    KnowledgePinIn,
    KnowledgeUpdate,
)
from app.services import ai, storage

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

PAGE_SIZE_MAX = 50

# 检索/切词用的分隔符（中英文标点 + 空白）
_SPLIT_RE = r"[\s，。、；：,.;:;！!？?（）()\[\]【】《》\"'“”]+"

# 注意：固定路径路由必须声明在 /{item_id} 之前，避免被当作 int 解析失败


def _like(keyword: str) -> str:
    return f"%{keyword}%"


def _search_condition(keyword: str):
    like = _like(keyword)
    return or_(
        KnowledgeItem.title.like(like),
        KnowledgeItem.summary.like(like),
        KnowledgeItem.content.like(like),
        cast(KnowledgeItem.keywords, String).like(like),
    )


def _out(db: Session, item: KnowledgeItem) -> dict:
    """组装响应字典（含收集人姓名）。"""
    creator = db.get(User, item.creator_id)
    return {
        "id": item.id,
        "title": item.title,
        "category": item.category,
        "content": item.content,
        "creator_id": item.creator_id,
        "creator_name": creator.name if creator else "",
        "summary": item.summary,
        "keywords": item.keywords,
        "suggested_category": item.suggested_category,
        "index_kind": item.index_kind,
        "pinned": item.pinned,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "files": list(item.files),
    }


def _attach_text(item: KnowledgeItem) -> str:
    return "\n".join(f.content_text for f in item.files if f.content_text)


def _apply_index(item: KnowledgeItem, index: dict, kind: str) -> None:
    item.summary = index.get("summary", "")
    item.keywords = index.get("keywords", [])
    item.suggested_category = index.get("suggested_category")
    item.index_kind = kind


def _index_kind(user_id: int) -> str:
    return "rule" if ai.is_mock_mode(user_id=user_id) else "ai"


def _build_index(db: Session, item: KnowledgeItem, user_id: int) -> None:
    """用触发者的生效配置建索引；失败不阻塞调用方（保持原索引状态）。"""
    index = ai.build_knowledge_index(
        item.title, item.category, item.content, _attach_text(item), user_id=user_id
    )
    _apply_index(item, index, _index_kind(user_id))
    db.commit()
    db.refresh(item)


@router.post("", response_model=KnowledgeOut, status_code=201)
async def create_knowledge(
    title: str = Form(...),
    category: str = Form(...),
    content: str = Form(""),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """收集知识：直接入库全员可见，同步建立索引（索引失败不影响入库）。"""
    title = title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="标题不能为空")
    if category not in ai.KNOWLEDGE_CATEGORIES:
        raise HTTPException(status_code=400, detail="分类不合法")
    if len(files) > storage.MAX_FILES_PER_ITEM:
        raise HTTPException(status_code=400, detail=f"附件最多 {storage.MAX_FILES_PER_ITEM} 个")

    item = KnowledgeItem(title=title, category=category, content=content, creator_id=user.id)
    db.add(item)
    db.flush()  # 取得 item.id 供附件关联

    saved_paths: list = []
    try:
        for f in files:
            path, original, size, text = await storage.save_upload(f)
            saved_paths.append(path)
            db.add(
                KnowledgeFile(
                    knowledge_id=item.id,
                    original_name=original,
                    stored_name=path.name,
                    size=size,
                    content_text=text,
                )
            )
        db.commit()
    except ValueError as e:
        db.rollback()
        for p in saved_paths:
            p.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception:
        db.rollback()
        for p in saved_paths:
            p.unlink(missing_ok=True)
        raise
    db.refresh(item)

    try:
        _build_index(db, item, user.id)
    except Exception:  # noqa: BLE001 索引失败保持未索引态，admin 可重试
        db.rollback()
    return _out(db, item)


@router.get("", response_model=KnowledgePageOut)
def list_knowledge(
    q: str | None = None,
    category: str | None = None,
    page: int = 1,
    page_size: int = 20,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(KnowledgeItem)
    if q and q.strip():
        query = query.filter(_search_condition(q.strip()))
    if category:
        query = query.filter(KnowledgeItem.category == category)
    total = query.count()
    page, page_size = max(1, page), min(max(1, page_size), PAGE_SIZE_MAX)
    items = (
        query.order_by(KnowledgeItem.pinned.desc(), KnowledgeItem.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_out(db, i) for i in items],
    }


@router.get("/announcements")
def announcements(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """首页公告栏：置顶条目固定显示 + 最新知识流（置顶项不重复出现）。"""
    pinned = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.pinned.is_(True))
        .order_by(KnowledgeItem.updated_at.desc())
        .all()
    )
    latest_rows = (
        db.query(KnowledgeItem).order_by(KnowledgeItem.created_at.desc()).limit(8 + len(pinned)).all()
    )
    latest = [i for i in latest_rows if not i.pinned][:8]
    return {
        "pinned": [_out(db, i) for i in pinned],
        "latest": [_out(db, i) for i in latest],
    }


@router.post("/ask", response_model=KnowledgeAskOut)
def ask_knowledge(
    body: KnowledgeAskIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """知识问答（RAG-lite）：关键词检索候选条目拼上下文，AI 带引用回答。"""
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="问题不能为空")
    candidates = _search_candidates(db, question)
    payloads = [
        {
            "id": item.id,
            "title": item.title,
            "category": item.category,
            "summary": item.summary,
            "content": item.content,
            "attach_text": _attach_text(item)[:1000],
        }
        for item in candidates
    ]
    result = ai.answer_question(question, payloads, user_id=user.id)
    return result


@router.get("/files/{file_id}/download")
def download_file(
    file_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """附件下载（JWT 鉴权，不走 StaticFiles）。"""
    f = db.get(KnowledgeFile, file_id)
    if f is None:
        raise HTTPException(status_code=404, detail="附件不存在")
    path = storage.upload_dir() / f.stored_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="附件文件已丢失")
    return FileResponse(path, filename=f.original_name)


@router.get("/{item_id}", response_model=KnowledgeOut)
def get_knowledge(
    item_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return _out(db, item)


@router.put("/{item_id}", response_model=KnowledgeOut)
def update_knowledge(
    item_id: int,
    body: KnowledgeUpdate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """编辑知识条目（仅管理员），更新后按管理员生效配置重建索引。"""
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    if body.title is not None:
        if not body.title.strip():
            raise HTTPException(status_code=400, detail="标题不能为空")
        item.title = body.title.strip()
    if body.category is not None:
        if body.category not in ai.KNOWLEDGE_CATEGORIES:
            raise HTTPException(status_code=400, detail="分类不合法")
        item.category = body.category
    if body.content is not None:
        item.content = body.content
    db.commit()
    db.refresh(item)
    try:
        _build_index(db, item, user.id)
    except Exception:  # noqa: BLE001 索引失败不阻塞编辑
        db.rollback()
    return _out(db, item)


@router.patch("/{item_id}/pin", response_model=KnowledgeOut)
def pin_knowledge(
    item_id: int,
    body: KnowledgePinIn,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """置顶/取消置顶：置顶条目在首页公告栏固定显示。"""
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    item.pinned = body.pinned
    db.commit()
    db.refresh(item)
    return _out(db, item)


@router.post("/{item_id}/reindex", response_model=KnowledgeOut)
def reindex_knowledge(
    item_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """手动重建 AI 索引（仅管理员）。"""
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    try:
        _build_index(db, item, user.id)
    except Exception as e:  # noqa: BLE001 显式重建失败需反馈
        db.rollback()
        raise HTTPException(status_code=500, detail=f"索引失败：{e}") from e
    return _out(db, item)


@router.delete("/{item_id}", status_code=204)
def delete_knowledge(
    item_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """删除知识条目（仅管理员）：级联删附件记录，随后清理物理文件。"""
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    stored_names = [f.stored_name for f in item.files]
    db.delete(item)
    db.commit()
    for name in stored_names:
        storage.remove_file(name)
    return Response(status_code=204)


def _question_tokens(question: str) -> list[str]:
    """问题切词：整段 + 2-gram 滑窗，去重取前 8 个，提升中文召回。"""
    segments = [s for s in re.split(_SPLIT_RE, question) if len(s) >= 2]
    tokens: list[str] = list(segments)
    for seg in segments:
        tokens.extend(seg[i : i + 2] for i in range(len(seg) - 1))
    seen: set[str] = set()
    unique = [t for t in tokens if not (t in seen or seen.add(t))]
    return unique[:8]


def _search_candidates(db: Session, question: str, limit: int = 5) -> list[KnowledgeItem]:
    """按命中词数打分取 top N 候选条目。"""
    scores: dict[int, int] = {}
    items_by_id: dict[int, KnowledgeItem] = {}
    for token in _question_tokens(question):
        for item in db.query(KnowledgeItem).filter(_search_condition(token)).all():
            scores[item.id] = scores.get(item.id, 0) + 1
            items_by_id[item.id] = item
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [items_by_id[i] for i, _ in ranked]
