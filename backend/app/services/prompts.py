"""Prompt template loading, rendering and versioned persistence."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PromptTemplate

PROMPT_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"


def _split_front_matter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, parts[2].strip()


def load_prompt_files() -> list[dict]:
    templates: list[dict] = []
    if not PROMPT_DIR.exists():
        return templates
    for path in sorted(PROMPT_DIR.glob("*.md")):
        meta, body = _split_front_matter(path.read_text(encoding="utf-8"))
        key = meta.get("key") or path.stem
        if not key or not body:
            continue
        variables = [item.strip() for item in meta.get("variables", "").split(",") if item.strip()]
        templates.append(
            {
                "key": key,
                "version": meta.get("version", "1.0.0"),
                "title": meta.get("title", key),
                "body": body,
                "variables": variables,
                "model_task": meta.get("task", "post"),
            }
        )
    return templates


def upsert_prompt_templates(db: Session) -> int:
    count = 0
    for item in load_prompt_files():
        existing = db.scalar(
            select(PromptTemplate).where(
                PromptTemplate.key == item["key"], PromptTemplate.version == item["version"]
            )
        )
        if existing:
            continue
        db.add(
            PromptTemplate(
                key=item["key"],
                version=item["version"],
                title=item["title"],
                body=item["body"],
                variables=item["variables"],
                model_task=item["model_task"],
                enabled=True,
            )
        )
        count += 1
    db.flush()
    return count


def get_prompt(db: Session, key: str) -> PromptTemplate | None:
    return db.scalar(
        select(PromptTemplate)
        .where(PromptTemplate.key == key, PromptTemplate.enabled.is_(True))
        .order_by(PromptTemplate.created_at.desc())
        .limit(1)
    )


def render_template(body: str, variables: dict[str, str]) -> str:
    rendered = body
    for key, value in variables.items():
        rendered = rendered.replace("{" + key + "}", str(value))
    return rendered
