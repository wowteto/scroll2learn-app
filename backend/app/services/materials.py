"""Private textbook import, chapter splitting and lesson progress."""

from __future__ import annotations

import io
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AIPersona, LearningMaterial, MaterialLesson, Post, PostSource, User, UserProfile
from app.services.learning import record_event
from app.timeutils import iso_utc

MAX_BYTES = 5 * 1024 * 1024
MIN_CHARS = 50
MAX_CHARS = 200_000
MAX_LESSONS = 60
MAX_LESSON_CHARS = 1800

BOOK_GRADIENTS = [
    ["#4F46E5", "#0EA5E9"],
    ["#8B5CF6", "#EC4899"],
    ["#F59E0B", "#EF4444"],
    ["#0F9D74", "#84CC16"],
    ["#FF7A45", "#F59E0B"],
]

HEADING_RE = re.compile(
    r"(?m)^(?:#{1,4}[ \t]+[^\n]{1,80}|第[一二三四五六七八九十百0-9]+[章节][^\n]{0,80}|"
    r"Chapter[ \t]+[0-9]+[^\n]{0,80}|[0-9]+(?:\.[0-9]+)*[ \t]+[^\n]{2,80})$"
)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？.!?])\s*")


def decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is pinned
        raise ValueError("PDF 解析组件未安装") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except Exception as exc:  # pypdf raises several reader-specific errors
        raise ValueError("PDF 无法解析，请确认文件未损坏") from exc
    text = "\n\n".join(page for page in pages if page)
    if len(text.strip()) < MIN_CHARS:
        raise ValueError("这是扫描版或没有文本层，暂时无法提取文字")
    return text


def source_type_for(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return "pdf"
    if lower.endswith(".md"):
        return "md"
    if lower.endswith(".txt"):
        return "txt"
    raise ValueError("只支持 .txt / .md / .pdf")


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clean_title(value: str, fallback: str) -> str:
    title = re.sub(r"^[#\s]+", "", value).strip()
    title = re.sub(r"\s+", " ", title)
    return (title[:80] or fallback).strip()


def _summary(text: str) -> str:
    flat = re.sub(r"\s+", " ", text).strip()
    return flat[:140]


def _key_point(text: str, fallback: str) -> str:
    first = re.split(r"(?<=[。！？.!?])\s*", text.strip(), maxsplit=1)[0].strip()
    return (first or fallback)[:80]


def _split_long(text: str, limit: int = MAX_LESSON_CHARS) -> list[str]:
    sentences = [part.strip() for part in SENTENCE_SPLIT_RE.split(text) if part.strip()]
    if not sentences:
        sentences = [text]
    chunks: list[str] = []
    buffer = ""
    for sentence in sentences:
        while len(sentence) > limit:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.append(sentence[:limit])
            sentence = sentence[limit:]
        if len(buffer) + len(sentence) + 1 <= limit:
            buffer = f"{buffer}\n{sentence}".strip()
        else:
            if buffer:
                chunks.append(buffer)
            buffer = sentence
    if buffer:
        chunks.append(buffer)
    return chunks or [text]


def split_lessons(text: str, fallback_title: str) -> list[dict]:
    matches = list(HEADING_RE.finditer(text))
    sections: list[tuple[str, str]] = []
    if matches:
        for index, match in enumerate(matches):
            start = match.start()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            heading = match.group(0).strip()
            body = text[start + len(heading) : end].strip()
            if len(heading) + len(body) >= 20:
                sections.append((heading, body))
        # Text before the first heading is kept as a preface.
        preface = text[: matches[0].start()].strip()
        if len(preface) >= 100:
            sections.insert(0, (fallback_title, preface))

    if not sections:
        paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
        buffer = ""
        for paragraph in paragraphs:
            if len(buffer) + len(paragraph) + 2 <= MAX_LESSON_CHARS:
                buffer = f"{buffer}\n\n{paragraph}".strip()
            else:
                if buffer:
                    sections.append(("", buffer))
                buffer = paragraph
        if buffer:
            sections.append(("", buffer))

    lessons: list[dict] = []
    for heading, body in sections:
        for chunk_index, chunk in enumerate(_split_long(body)):
            title = _clean_title(
                heading,
                f"{fallback_title} · 第 {len(lessons) + 1} 节",
            )
            if chunk_index > 0:
                title = f"{title}（续 {chunk_index + 1}）"
            lessons.append({"title": title[:120], "content": chunk, "summary": _summary(chunk)})

    # Merge overflow into the final lesson instead of dropping content.
    if len(lessons) > MAX_LESSONS:
        head = lessons[: MAX_LESSONS - 1]
        tail = lessons[MAX_LESSONS - 1 :]
        merged_content = "\n\n".join(item["content"] for item in tail)
        head.append(
            {
                "title": tail[0]["title"][:120],
                "content": merged_content,
                "summary": _summary(merged_content),
            }
        )
        lessons = head
    return lessons


def _material_title(filename: str | None, provided: str | None, text: str) -> str:
    if provided and provided.strip():
        return provided.strip()[:200]
    if filename:
        name = filename.rsplit("/", 1)[-1].rsplit(".", 1)[0].strip()
        if name:
            return name[:200]
    for line in text.splitlines():
        candidate = re.sub(r"^[#\s]+", "", line).strip()
        if 2 <= len(candidate) <= 80:
            return candidate[:200]
    return "我的教材"


def create_material(
    db: Session,
    user: User,
    *,
    text: str,
    title: str | None = None,
    filename: str | None = None,
    source_type: str = "paste",
) -> LearningMaterial:
    cleaned = clean_text(text)
    if len(cleaned) < MIN_CHARS:
        raise ValueError("内容太短，至少需要 50 个字符")
    if len(cleaned) > MAX_CHARS:
        raise ValueError("文本超过 20 万字符，请拆分后导入")
    final_title = _material_title(filename, title, cleaned)
    lessons = split_lessons(cleaned, final_title)
    if not lessons:
        raise ValueError("没有可切分的学习内容")
    teacher = db.scalar(select(AIPersona).where(AIPersona.key == "teacher"))
    if teacher is None:
        raise ValueError("AI 整理员缺失")

    material = LearningMaterial(
        user_id=user.id,
        title=final_title,
        source_type=source_type,
        original_filename=(filename or "")[:255],
        char_count=len(cleaned),
        lesson_count=len(lessons),
        status="ready",
    )
    db.add(material)
    db.flush()
    topic = final_title[:64]
    published = datetime.now(timezone.utc)
    for position, item in enumerate(lessons):
        lesson = MaterialLesson(
            material_id=material.id,
            user_id=user.id,
            position=position,
            title=item["title"],
            content=item["content"],
            summary=item["summary"],
        )
        db.add(lesson)
        db.flush()
        # Each lesson becomes a private feed card, not a reader page.
        post = Post(
            author_persona_id=teacher.id,
            user_id=user.id,
            visibility="private",
            material_id=material.id,
            type="EXPLAIN",
            title=item["title"][:200],
            body=item["content"],
            summary=item["summary"][:200],
            cover={
                "emoji": "📖",
                "gradient": BOOK_GRADIENTS[position % len(BOOK_GRADIENTS)],
                "pattern": "waves",
                "label": "教材卡片",
            },
            topic=topic,
            domain="我的教材",
            difficulty=1 if len(item["content"]) < 900 else 2,
            learn_goal=f"读完这一节，能复述：{_key_point(item['content'], item['summary'])}",
            core_points=[_key_point(item["content"], item["summary"])],
            prerequisites=[],
            discussion_question="这一节和你已经知道的东西有什么冲突或联系？",
            ai_generated=False,
            provider="user-material",
            model="imported-text",
            quality_score=0.75,
            like_count_ai=0,
            comment_count_ai=0,
            status="published",
            published_at=published + timedelta(seconds=position),
        )
        db.add(post)
        db.flush()
        db.add(
            PostSource(
                post_id=post.id,
                title=final_title[:200],
                url="",
                publisher="你的教材",
                credibility="user-import",
                note=item["title"][:200],
            )
        )
    db.flush()
    return material


def _completed_count(db: Session, material_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(MaterialLesson.id)).where(
                MaterialLesson.material_id == material_id,
                MaterialLesson.completed_at.is_not(None),
            )
        )
        or 0
    )


def summary_dict(db: Session, material: LearningMaterial) -> dict:
    completed = _completed_count(db, material.id)
    total = max(1, material.lesson_count)
    card_count = int(
        db.scalar(
            select(func.count(Post.id)).where(
                Post.material_id == material.id,
                Post.user_id == material.user_id,
            )
        )
        or 0
    )
    return {
        "id": material.id,
        "title": material.title,
        "topic": material.title[:64],
        "source_type": material.source_type,
        "original_filename": material.original_filename,
        "char_count": material.char_count,
        "lesson_count": material.lesson_count,
        "card_count": card_count,
        "completed_lessons": completed,
        "progress": round(completed / total, 3),
        "status": material.status,
        "created_at": iso_utc(material.created_at),
    }


def list_materials(db: Session, user: User) -> list[dict]:
    rows = db.scalars(
        select(LearningMaterial)
        .where(LearningMaterial.user_id == user.id, LearningMaterial.status != "deleted")
        .order_by(LearningMaterial.created_at.desc())
    ).all()
    return [summary_dict(db, material) for material in rows]


def get_material(db: Session, user: User, material_id: str) -> LearningMaterial | None:
    material = db.get(LearningMaterial, material_id)
    if material is None or material.user_id != user.id or material.status == "deleted":
        return None
    return material


def detail_dict(db: Session, material: LearningMaterial) -> dict:
    lessons = list(
        db.scalars(
            select(MaterialLesson)
            .where(MaterialLesson.material_id == material.id)
            .order_by(MaterialLesson.position.asc())
        ).all()
    )
    return {
        **summary_dict(db, material),
        "lessons": [
            {
                "id": lesson.id,
                "position": lesson.position,
                "title": lesson.title,
                "content": lesson.content,
                "summary": lesson.summary,
                "completed": lesson.completed_at is not None,
                "completed_at": iso_utc(lesson.completed_at),
            }
            for lesson in lessons
        ],
    }


def complete_lesson(
    db: Session,
    user: User,
    profile: UserProfile,
    material: LearningMaterial,
    lesson_id: str,
) -> dict:
    lesson = db.get(MaterialLesson, lesson_id)
    if lesson is None or lesson.material_id != material.id or lesson.user_id != user.id:
        raise LookupError("课时不存在")
    marking = lesson.completed_at is None
    from app.services.learning import now_utc

    lesson.completed_at = now_utc() if marking else None
    if marking:
        record_event(
            db,
            user,
            profile,
            "material_lesson",
            payload={"material_id": material.id, "lesson_id": lesson.id, "title": lesson.title},
        )
    db.flush()
    completed = _completed_count(db, material.id)
    return {
        "lesson_id": lesson.id,
        "completed": lesson.completed_at is not None,
        "completed_lessons": completed,
        "progress": round(completed / max(1, material.lesson_count), 3),
        "mastery_note": "教材阅读只记进度，不直接增加知识掌握度。",
    }
