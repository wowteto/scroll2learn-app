"""Email delivery adapter.

Development without SMTP returns the code to the caller so the UI can show it.
Production must configure SMTP; otherwise the API refuses to pretend it sent.
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.config import get_settings

settings = get_settings()
PURPOSE_LABELS = {"verify_email": "验证邮箱", "reset_password": "重置密码"}


def smtp_configured() -> bool:
    return bool(settings.smtp_host and settings.smtp_from)


def send_code(email: str, code: str, purpose: str) -> bool:
    """Return True when actually sent; False in development fallback."""
    if not smtp_configured():
        if settings.environment == "production":
            raise RuntimeError("生产环境未配置 SMTP，无法发送验证码")
        return False

    label = PURPOSE_LABELS.get(purpose, "验证")
    message = EmailMessage()
    message["Subject"] = f"刷学 · {label}验证码"
    message["From"] = settings.smtp_from
    message["To"] = email
    message.set_content(
        f"你的刷学{label}验证码是：{code}\n\n15 分钟内有效。\n如果这不是你本人操作，请忽略这封邮件。"
    )

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        if settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)
    return True
