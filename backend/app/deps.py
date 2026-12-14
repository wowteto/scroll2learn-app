from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.rls import set_admin_context, set_user_context
from app.security import decode_access_token

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)


def _user_from_credentials(credentials: HTTPAuthorizationCredentials | None, db: Session) -> User | None:
    if credentials is None:
        return None
    user_id = decode_access_token(credentials.credentials)
    user = db.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
    set_user_context(db, user.id)
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    user = _user_from_credentials(credentials, db)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="需要登录")
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    return _user_from_credentials(credentials, db)


def require_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Admin access via env token or a user whose role is admin."""
    token = (x_admin_token or "").strip()
    configured = active_admin_token()
    if token and configured and configured not in PLACEHOLDER_TOKENS and token == configured:
        set_admin_context(db)
        return None
    user = _user_from_credentials(credentials, db)
    if user is not None and user.role == "admin":
        set_admin_context(db)
        return user
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")


LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
PLACEHOLDER_TOKENS = {"dev-admin-token", "change-me-admin", "change-me-admin-token", ""}
OWNER_TOKEN_FILE = Path(__file__).resolve().parent.parent / "owner_token.txt"


def active_admin_token() -> str:
    """Owner token set from the UI wins over the env default."""
    try:
        value = OWNER_TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        value = ""
    return value or (settings.admin_token or "").strip()


def is_loopback(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOCAL_HOSTS


def require_local_owner(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """Provider setup writes a credential, so it is local-only by default.

    Remote callers must present a real (non-placeholder) admin token; this keeps a
    docker deployment usable while refusing the shipped development default.
    """
    if settings.allow_remote_setup:
        return
    host = request.client.host if request.client else ""
    if host in LOCAL_HOSTS:
        return
    token = (x_admin_token or "").strip()
    configured = active_admin_token()
    if token and configured and configured not in PLACEHOLDER_TOKENS:
        if secrets.compare_digest(token, configured):
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只允许本机操作，或使用真实的管理令牌")
