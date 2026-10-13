"""知识附件存储：落盘、类型/大小校验、文本抽取、物理文件清理。

设计要点：
- 服务端生成随机文件名，杜绝路径穿越；原始文件名仅存 DB
- 扩展名白名单 + 单文件 10MB / 单条 5 个附件
- pdf/docx/txt/md 抽取文本供 AI 索引与问答；其余类型仅存档
- 抽取失败不阻塞上传（返回空串）
"""
import logging
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings

logger = logging.getLogger("storage")

MAX_FILE_SIZE = 10 * 1024 * 1024  # 单文件 10MB
MAX_FILES_PER_ITEM = 5  # 单条知识附件上限
MAX_EXTRACT_CHARS = 8000  # 入库抽取文本截断

ALLOWED_EXTS = {
    ".pdf", ".docx", ".xlsx", ".xls", ".pptx", ".ppt",
    ".txt", ".md", ".png", ".jpg", ".jpeg", ".gif", ".webp",
}


def upload_dir() -> Path:
    d = Path(get_settings().KNOWLEDGE_UPLOAD_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def clean_filename(name: str) -> str:
    """只保留文件名部分，防路径穿越与超长。"""
    return Path(name or "未命名").name[-200:]


def check_extension(filename: str) -> str:
    """校验扩展名白名单，返回小写扩展名；不合法抛 ValueError。"""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise ValueError(f"不支持的文件类型：{ext or '（无扩展名）'}")
    return ext


async def save_upload(file: UploadFile) -> tuple[Path, str, int, str]:
    """保存单个上传文件，返回 (物理路径, 原始文件名, 大小, 抽取文本)。

    先读长度校验大小，再分块落盘；抽取失败返回空串不阻塞。
    """
    original = clean_filename(file.filename or "未命名")
    ext = check_extension(original)
    size = file.file.seek(0, 2)  # 移到末尾读长度
    file.file.seek(0)
    if size > MAX_FILE_SIZE:
        raise ValueError(f"「{original}」超过 10MB 限制")

    stored = f"{uuid.uuid4().hex[:16]}{ext}"
    path = upload_dir() / stored
    with path.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    text = ""
    try:
        text = extract_text(path, ext)
    except Exception:  # noqa: BLE001 抽取失败不影响上传
        logger.exception("附件文本抽取失败：%s", original)
    return path, original, size, text[:MAX_EXTRACT_CHARS]


def extract_text(path: Path, ext: str) -> str:
    """按类型抽取文本；不支持抽取的类型返回空串。"""
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if ext == ".docx":
        import docx  # python-docx

        document = docx.Document(str(path))
        parts = [p.text for p in document.paragraphs]
        parts += [cell.text for table in document.tables for row in table.rows for cell in row.cells]
        return "\n".join(parts)
    if ext in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore")
    return ""


def remove_file(stored_name: str) -> None:
    """删除物理文件；失败仅记日志（孤儿文件无害）。"""
    try:
        path = upload_dir() / stored_name
        if path.is_file():
            path.unlink()
    except Exception:  # noqa: BLE001
        logger.exception("附件物理文件删除失败：%s", stored_name)
