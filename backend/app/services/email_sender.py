"""
Email sender — sends a single email via SMTP (e.g. Gmail).

Pure stdlib (smtplib + email.message). Blocking by design; callers run it via
``asyncio.to_thread`` so the event loop is never blocked. Sending is gated by
``settings.EMAIL_SENDING_ENABLED`` and requires SMTP credentials.
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Optional

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def send_email(
    *,
    to_address: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> None:
    """Send one email via SMTP. Raises ConfigurationError if SMTP is unset.

    Runs synchronously (TLS handshake + login + send); call via a worker thread.
    """
    try:
        settings.require_smtp()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.email_from}>"
    message["To"] = to_address
    message.set_content(text_body)               # plain-text fallback
    if html_body:
        message.add_alternative(html_body, subtype="html")  # rich version

    context = ssl.create_default_context()
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
        server.starttls(context=context)        # upgrade to encrypted
        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(message)

    logger.info("Email sent to %s (subject=%s)", to_address, subject)
