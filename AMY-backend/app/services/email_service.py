"""Outgoing e-mail (invitations, approval notifications). SMTP when configured, otherwise skipped."""

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _send_sync(message: EmailMessage) -> None:
    settings = get_settings()
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


async def send_invitation(*, to: str, workspace_name: str, inviter: str, link: str) -> bool:
    """Returns True when the e-mail was handed to the SMTP server."""

    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from:
        return False
    message = EmailMessage()
    message["Subject"] = f"{inviter} invited you to {workspace_name} on AMY"
    message["From"] = settings.smtp_from
    message["To"] = to
    message.set_content(
        f"{inviter} invited you to join {workspace_name} on AMY.\n\n"
        f"Accept the invitation: {link}\n\n"
        "The link expires in 7 days. If you did not expect this e-mail you can ignore it."
    )
    try:
        await asyncio.to_thread(_send_sync, message)
        return True
    except Exception as exc:  # pragma: no cover - needs SMTP
        logger.warning("Invitation e-mail failed: %s", type(exc).__name__)
        return False


async def send_notification(*, to: str, subject: str, body: str, link: str) -> bool:
    """Short notification e-mail: title, one line and a link (no post text)."""

    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from:
        return False
    message = EmailMessage()
    message["Subject"] = f"AMY: {subject}"[:200]
    message["From"] = settings.smtp_from
    message["To"] = to
    message.set_content(f"{body}\n\nOpen AMY: {link}\n".lstrip())
    try:
        await asyncio.to_thread(_send_sync, message)
        return True
    except Exception as exc:  # pragma: no cover - needs SMTP
        logger.warning("Notification e-mail failed: %s", type(exc).__name__)
        return False
