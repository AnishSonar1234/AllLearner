"""Optional SMTP delivery for password reset messages."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import Settings

logger = logging.getLogger(__name__)


def _send_sync(settings: Settings, recipient: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from or settings.smtp_username or "no-reply@localhost"
    message["To"] = recipient
    message.set_content(body)

    if settings.smtp_use_ssl:
        client: smtplib.SMTP = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=20
        )
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)

    try:
        if settings.smtp_use_tls and not settings.smtp_use_ssl:
            client.starttls()
        if settings.smtp_username and settings.smtp_password:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)
    finally:
        try:
            client.quit()
        except smtplib.SMTPException:
            client.close()


async def send_password_reset_email(
    settings: Settings, recipient: str, reset_url: str
) -> bool:
    """Send a reset email when SMTP is configured. Never raises."""
    if not settings.smtp_configured:
        return False

    body = (
        "Someone requested a password reset for your AI Career Compass account.\n\n"
        f"Open this link to choose a new password:\n{reset_url}\n\n"
        f"The link expires in {settings.password_reset_expire_minutes} minutes. "
        "If you did not request it, you can ignore this email."
    )
    try:
        await asyncio.to_thread(
            _send_sync,
            settings,
            recipient,
            "Reset your AI Career Compass password",
            body,
        )
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not send a password reset email")
        return False
    return True
