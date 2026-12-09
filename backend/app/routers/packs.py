"""Persona / topic pack endpoints.

Export is read-only. Import writes content, so it follows the same local-owner rule
as provider setup (loopback, or a real admin token).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_local_owner
from app.services import packs

router = APIRouter(prefix="/packs", tags=["packs"])


@router.get("")
def pack_home(db: Session = Depends(get_db)) -> dict:
    return {
        "format": packs.FORMAT,
        "version": packs.VERSION,
        "kinds": sorted(packs.KINDS),
        "stats": packs.pack_stats(db),
        "note": "包是纯 JSON：可以放进 git、论坛或分享链接；不含任何本机 Key。",
    }


@router.get("/catalog")
def pack_catalog() -> dict:
    return {"items": packs.catalog_items()}


@router.get("/catalog/{item_id}")
def pack_catalog_item(item_id: str) -> dict:
    try:
        return packs.catalog_pack(item_id)
    except packs.PackError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/export")
def export_pack(
    kind: str = Query(default="persona", pattern="^(persona|topic)$"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    if kind == "persona":
        return packs.export_persona_pack(db)
    return packs.export_topic_pack(db, limit=limit)


@router.post("/import")
def import_pack(
    payload: dict,
    request: Request,
    overwrite: bool = Query(default=False),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    db: Session = Depends(get_db),
) -> dict:
    require_local_owner(request, x_admin_token)
    try:
        summary = packs.import_pack(db, payload, overwrite=overwrite)
    except packs.PackError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return {"ok": True, **summary, "stats": packs.pack_stats(db)}
