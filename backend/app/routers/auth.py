from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, is_loopback
from app.email_service import send_code, smtp_configured
from app.legal import acceptance_payload
from app.models import (
    LearningEvent,
    PostReaction,
    User,
    UserMastery,
    UserPreference,
    UserProfile,
    new_id,
)
from app.passwords import hash_password, verify_password
from app.security import create_access_token
from app.rls import set_user_context

router = APIRouter(prefix="/auth", tags=["auth"])
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
HANDLE_RE = re.compile(r"^[a-z0-9_]{3,20}$")
CODE_TTL_MINUTES = 15


def normalize_email(value: str) -> str:
    return value.strip().lower()


def valid_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value)) and len(value) <= 255


def legal_ok(payload: BaseModel, fields: list[str]) -> bool:
    return all(bool(getattr(payload, field, False)) for field in fields)


def _code_hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _issue_code(db: Session, user: User, purpose: str) -> tuple[str, bool]:
    code = f"{secrets.randbelow(10**6):06d}"
    user.email_code_hash = _code_hash(code)
    user.email_code_purpose = purpose
    user.email_code_expires = datetime.now(timezone.utc) + timedelta(minutes=CODE_TTL_MINUTES)
    try:
        sent = send_code(user.email or "", code, purpose)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.flush()
    return code, sent


def _dev_code(code: str, sent: bool) -> dict:
    if not sent and not smtp_configured():
        return {"dev_code": code, "dev_mode": True}
    return {}


def _verify_code(user: User, code: str, purpose: str) -> bool:
    if user.email_code_hash is None or user.email_code_purpose != purpose:
        return False
    if user.email_code_expires is None:
        return False
    expires = user.email_code_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        return False
    return hmac.compare_digest(user.email_code_hash, _code_hash(code.strip()))


def _clear_code(user: User) -> None:
    user.email_code_hash = None
    user.email_code_purpose = ""
    user.email_code_expires = None


class RegisterIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=72)
    display_name: str = Field(min_length=1, max_length=40)
    accept_privacy: bool = False
    accept_terms: bool = False
    accept_refund: bool = False


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=72)


class LocalRegisterIn(BaseModel):
    handle: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=72)
    display_name: str = Field(min_length=1, max_length=40)
    accept_privacy: bool = False
    accept_terms: bool = False
    accept_refund: bool = False


class LocalLoginIn(BaseModel):
    handle: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=1, max_length=72)


class UpgradeIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=72)
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    accept_privacy: bool = False
    accept_terms: bool = False
    accept_refund: bool = False


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class ResetRequestIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ResetConfirmIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=72)


class PreferencesUpdate(BaseModel):
    topics: list[str] | None = None
    persona_settings: dict | None = None
    notification_settings: dict | None = None
    theme: Literal["light", "dark", "system"] | None = None
    active_topic: str | None = None


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    goal: str | None = Field(default=None, max_length=200)
    avatar_seed: str | None = Field(default=None, max_length=20)
    ai_tone: Literal["mix", "gentle", "direct", "playful"] | None = None
    text_scale: int | None = Field(default=None, ge=85, le=130)
    pace_mode: Literal["normal", "slow"] | None = None
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    onboarded: bool | None = None


def profile_payload(db: Session, user: User) -> dict:
    profile = db.get(UserProfile, user.id)
    prefs = db.get(UserPreference, user.id)
    if profile is None or prefs is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    mastery_count = db.scalar(
        select(func.count(UserMastery.id)).where(UserMastery.user_id == user.id, UserMastery.score > 0)
    )
    event_count = db.scalar(
        select(func.count(LearningEvent.id)).where(LearningEvent.user_id == user.id)
    )
    return {
        "id": user.id,
        "handle": user.handle,
        "role": user.role,
        "is_anonymous": user.is_anonymous,
        "email": user.email,
        "account_type": user.account_type,
        "email_verified": user.email_verified,
        "legal_acceptances": user.legal_acceptances or {},
        "profile": {
            "display_name": profile.display_name,
            "avatar_seed": profile.avatar_seed,
            "goal": profile.goal,
            "level": profile.level,
            "ai_tone": profile.ai_tone,
            "text_scale": profile.text_scale,
            "pace_mode": profile.pace_mode,
            "onboarded": profile.onboarded,
            "streak_days": profile.streak_days,
            "last_active_date": profile.last_active_date.isoformat() if profile.last_active_date else None,
        },
        "preferences": {
            "topics": prefs.topics or [],
            "persona_settings": prefs.persona_settings or {},
            "notification_settings": prefs.notification_settings or {},
            "theme": prefs.theme,
            "active_topic": prefs.active_topic,
        },
        "stats": {
            "active_nodes": int(mastery_count or 0),
            "events": int(event_count or 0),
        },
    }


def ensure_user_bundle(db: Session, user: User, display_name: str | None = None) -> None:
    if db.get(UserProfile, user.id) is None:
        db.add(
            UserProfile(
                user_id=user.id,
                display_name=display_name or "学习者" + user.id[-4:].upper(),
                avatar_seed="spark",
            )
        )
    if db.get(UserPreference, user.id) is None:
        db.add(
            UserPreference(
                user_id=user.id,
                topics=[],
                persona_settings={"beginner": {"enabled": True}, "expert": {"enabled": True}, "skeptic": {"enabled": True}, "teacher": {"enabled": True}, "practitioner": {"enabled": True}},
                notification_settings={"ai_reply": True, "review": True},
                theme="system",
            )
        )
    db.flush()


@router.post("/anonymous")
def anonymous_login(db: Session = Depends(get_db)) -> dict:
    user_id = new_id()
    user = User(
        id=user_id,
        handle="learner-" + uuid.uuid4().hex[:8],
        role="user",
        is_anonymous=True,
        account_type="anonymous",
        legal_acceptances={},
        status="active",
    )
    db.add(user)
    db.flush()
    set_user_context(db, user.id)
    ensure_user_bundle(db, user)
    token = create_access_token(user.id)
    payload = profile_payload(db, user)
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": payload}


@router.post("/register")
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="密码至少 8 位")
    if not valid_email(email):
        raise HTTPException(status_code=400, detail="邮箱格式不正确")
    if not legal_ok(payload, ["accept_privacy", "accept_terms", "accept_refund"]):
        raise HTTPException(status_code=400, detail="必须接受隐私通知、服务条款和退款条款")
    if db.scalar(select(User).where(func.lower(User.email) == email)) is not None:
        raise HTTPException(status_code=409, detail="这个邮箱已经注册过了")

    user = User(
        handle="user-" + uuid.uuid4().hex[:8],
        email=email,
        password_hash=hash_password(payload.password),
        email_verified=False,
        account_type="email",
        is_anonymous=False,
        legal_acceptances=acceptance_payload(),
        role="user",
        status="active",
    )
    db.add(user)
    db.flush()
    set_user_context(db, user.id)
    ensure_user_bundle(db, user, payload.display_name.strip())
    code, sent = _issue_code(db, user, "verify_email")
    token = create_access_token(user.id)
    result = profile_payload(db, user)
    verification = {"required": True, **_dev_code(code, sent)}
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": result, "verification": verification}


@router.post("/login")
def login(payload: LoginIn, db: Session = Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码不正确")
    set_user_context(db, user.id)
    ensure_user_bundle(db, user)
    token = create_access_token(user.id)
    result = profile_payload(db, user)
    verification = {"required": bool(user.account_type == "email" and not user.email_verified)}
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": result, "verification": verification}


@router.post("/local/register")
def local_register(
    payload: LocalRegisterIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """本机账户：不需要邮箱。只允许回环地址（本机运行）。"""
    if not is_loopback(request):
        raise HTTPException(status_code=403, detail="本机账户只允许在本机创建；远程请用邮箱注册")
    handle = payload.handle.strip().lower()
    if not HANDLE_RE.match(handle):
        raise HTTPException(status_code=400, detail="用户名只能是 3-20 位小写字母、数字或下划线")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="密码至少 8 位")
    if not legal_ok(payload, ["accept_privacy", "accept_terms", "accept_refund"]):
        raise HTTPException(status_code=400, detail="必须接受隐私通知、服务条款和退款条款")
    exists = db.scalar(select(User).where(func.lower(User.handle) == handle))
    if exists is not None:
        raise HTTPException(status_code=409, detail="这个用户名已经有人用了")

    user = User(
        handle=handle,
        email=None,
        password_hash=hash_password(payload.password),
        email_verified=True,
        account_type="local",
        is_anonymous=False,
        legal_acceptances=acceptance_payload(),
        role="user",
        status="active",
    )
    db.add(user)
    db.flush()
    set_user_context(db, user.id)
    ensure_user_bundle(db, user, payload.display_name.strip())
    token = create_access_token(user.id)
    result = profile_payload(db, user)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": result,
        "verification": {"required": False, "local_account": True},
    }


@router.post("/local/login")
def local_login(payload: LocalLoginIn, db: Session = Depends(get_db)) -> dict:
    handle = payload.handle.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.handle) == handle))
    if user is None or user.account_type != "local" or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码不正确")
    set_user_context(db, user.id)
    ensure_user_bundle(db, user)
    token = create_access_token(user.id)
    result = profile_payload(db, user)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": result,
        "verification": {"required": False, "local_account": True},
    }


@router.post("/local-auto")
def local_auto(request: Request, db: Session = Depends(get_db)) -> dict:
    """本机默认账户：打开即用，不需要注册。只允许本机回环地址。"""
    if not is_loopback(request):
        raise HTTPException(status_code=403, detail="默认账户只允许在本机使用")
    user = db.scalar(select(User).where(User.handle == "owner"))
    if user is None:
        user = User(
            handle="owner",
            email=None,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            email_verified=True,
            account_type="local",
            is_anonymous=False,
            legal_acceptances=acceptance_payload(),
            role="admin",
            status="active",
        )
        db.add(user)
        db.flush()
        set_user_context(db, user.id)
        ensure_user_bundle(db, user, "本机用户")
    else:
        set_user_context(db, user.id)
        ensure_user_bundle(db, user)
    token = create_access_token(user.id)
    result = profile_payload(db, user)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": result,
        "verification": {"required": False, "local_account": True},
    }


@router.post("/upgrade")
def upgrade_anonymous(
    payload: UpgradeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.account_type == "email":
        raise HTTPException(status_code=400, detail="这个账户已经绑定了邮箱")
    email = normalize_email(payload.email)
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="密码至少 8 位")
    if not valid_email(email):
        raise HTTPException(status_code=400, detail="邮箱格式不正确")
    if not legal_ok(payload, ["accept_privacy", "accept_terms", "accept_refund"]):
        raise HTTPException(status_code=400, detail="必须接受隐私通知、服务条款和退款条款")
    if db.scalar(select(User).where(func.lower(User.email) == email)) is not None:
        raise HTTPException(status_code=409, detail="这个邮箱已经注册过了")

    user.email = email
    user.password_hash = hash_password(payload.password)
    user.account_type = "email"
    user.is_anonymous = False
    user.email_verified = False
    user.legal_acceptances = acceptance_payload()
    if payload.display_name:
        profile = db.get(UserProfile, user.id)
        if profile is not None:
            profile.display_name = payload.display_name.strip()
    db.flush()
    code, sent = _issue_code(db, user, "verify_email")
    result = profile_payload(db, user)
    verification = {"required": True, **_dev_code(code, sent)}
    db.commit()
    return {"user": result, "verification": verification}


@router.delete("/me")
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    db.delete(user)
    db.commit()
    return {"ok": True, "note": "账户及其私人数据已删除"}


@router.post("/verify/request")
def request_verification(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not user.email or user.account_type != "email":
        raise HTTPException(status_code=400, detail="当前账户没有邮箱")
    if user.email_verified:
        raise HTTPException(status_code=400, detail="邮箱已经验证过了")
    code, sent = _issue_code(db, user, "verify_email")
    db.commit()
    return {
        "sent": sent,
        "message": "验证码已发送" if sent else "开发模式：验证码显示在页面上",
        **_dev_code(code, sent),
    }


@router.post("/verify/confirm")
def confirm_verification(
    payload: CodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not _verify_code(user, payload.code, "verify_email"):
        raise HTTPException(status_code=400, detail="验证码无效或已过期")
    user.email_verified = True
    _clear_code(user)
    db.commit()
    return {"ok": True, "email_verified": True}


@router.post("/password-reset/request")
def request_password_reset(payload: ResetRequestIn, db: Session = Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(func.lower(User.email) == email)) if valid_email(email) else None
    generic = {"ok": True, "message": "如果这个邮箱存在，我们已经发送了重置验证码"}
    if user is None or user.account_type != "email":
        return generic
    code, sent = _issue_code(db, user, "reset_password")
    db.commit()
    return {**generic, "sent": sent, **_dev_code(code, sent)}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: ResetConfirmIn, db: Session = Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not _verify_code(user, payload.code, "reset_password"):
        raise HTTPException(status_code=400, detail="验证码无效或已过期")
    user.password_hash = hash_password(payload.new_password)
    user.email_verified = True
    _clear_code(user)
    db.commit()
    return {"ok": True, "message": "密码已重置，请用新密码登录"}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    ensure_user_bundle(db, user)
    payload = profile_payload(db, user)
    db.commit()
    return payload


@router.patch("/me")
def update_me(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ensure_user_bundle(db, user)
    profile = db.get(UserProfile, user.id)
    prefs = db.get(UserPreference, user.id)
    if profile is None or prefs is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    data = payload.model_dump(exclude_unset=True)
    for key in ["display_name", "goal", "avatar_seed", "ai_tone", "text_scale", "pace_mode", "level", "onboarded"]:
        if key in data and data[key] is not None:
            setattr(profile, key, data[key])
    if "goal" in data and data["goal"]:
        from app.services.learning import offline_goal_plan  # local import avoids cycle
        from app.models import KnowledgeNode

        nodes = list(db.scalars(select(KnowledgeNode)).all())
        domains = sorted({node.domain for node in nodes})
        plan = offline_goal_plan(data["goal"], nodes, domains)
        if plan.get("covered"):
            merged = list(dict.fromkeys([*(prefs.topics or []), plan["domain"]]))
            prefs.topics = merged
            prefs.active_topic = plan["domain"]
    db.flush()
    payload = profile_payload(db, user)
    db.commit()
    return payload


@router.put("/preferences")
def update_preferences(
    payload: PreferencesUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ensure_user_bundle(db, user)
    prefs = db.get(UserPreference, user.id)
    if prefs is None:
        raise HTTPException(status_code=500, detail="偏好缺失")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key == "active_topic":
            prefs.active_topic = value
            continue
        if value is not None:
            setattr(prefs, key, value)
    db.flush()
    payload = profile_payload(db, user)
    db.commit()
    return payload
