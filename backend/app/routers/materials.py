from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User, UserPreference, UserProfile
from app.services import materials

router = APIRouter(prefix="/materials", tags=["materials"])


@router.post("/import")
async def import_material(
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    title: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    filename = file.filename if file is not None else ""
    source_type = "paste"
    content = ""

    if file is not None and file.filename:
        raw = await file.read()
        if len(raw) > materials.MAX_BYTES:
            raise HTTPException(status_code=413, detail="文件超过 5 MB，请拆分后导入")
        try:
            source_type = materials.source_type_for(file.filename)
            content = materials.extract_pdf(raw) if source_type == "pdf" else materials.decode_text(raw)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif text:
        content = text
    else:
        raise HTTPException(status_code=400, detail="请选择文件或粘贴教材文本")

    try:
        material = materials.create_material(
            db,
            user,
            text=content,
            title=title,
            filename=filename or None,
            source_type=source_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    prefs = db.get(UserPreference, user.id)
    topic = material.title[:64]
    if prefs is not None:
        prefs.active_topic = topic
        prefs.topics = list(dict.fromkeys([*(prefs.topics or []), topic]))
    detail = materials.detail_dict(db, material)
    db.commit()
    return detail


@router.get("")
def list_materials(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"items": materials.list_materials(db, user)}


@router.get("/{material_id}")
def get_material(
    material_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    material = materials.get_material(db, user, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail="教材不存在")
    return materials.detail_dict(db, material)


@router.post("/{material_id}/lessons/{lesson_id}/complete")
def complete_lesson(
    material_id: str,
    lesson_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    material = materials.get_material(db, user, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail="教材不存在")
    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    try:
        result = materials.complete_lesson(db, user, profile, material, lesson_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    db.commit()
    return result


@router.delete("/{material_id}")
def delete_material(
    material_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    material = materials.get_material(db, user, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail="教材不存在")
    material.status = "deleted"
    db.commit()
    return {"ok": True}
