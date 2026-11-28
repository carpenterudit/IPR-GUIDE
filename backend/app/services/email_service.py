"""Transactional SMTP email delivery service for password recovery (M10)."""

from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import quote

from app.core.config import Settings, get_settings
from app.core.logging import redact_sensitive_text

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailDeliveryResult:
    """Structured outcome of attempting transactional email dispatch."""

    sent: bool
    mode: str  # "smtp" | "disabled" | "misconfigured" | "failed"
    detail: str


def build_password_reset_link(raw_token: str, settings: Settings | None = None) -> str:
    """Build the frontend /reset-password link embedding the opaque reset token safely."""
    cfg = settings or get_settings()
    base = cfg.frontend_base_url.rstrip("/")
    return f"{base}/reset-password?token={quote(raw_token, safe='')}"


def build_password_reset_message(
    recipient_email: str,
    reset_url: str,
    settings: Settings | None = None,
) -> EmailMessage:
    """Construct a plain-text and HTML password-reset email message."""
    cfg = settings or get_settings()
    expiry_minutes = cfg.password_reset_expire_minutes

    msg = EmailMessage()
    msg["Subject"] = f"{cfg.app_name} — Password Reset Instructions"
    msg["From"] = formataddr((cfg.smtp_from_name, cfg.smtp_from_email))
    msg["To"] = recipient_email

    text_body = (
        f"You requested a password reset for your {cfg.app_name} account.\n\n"
        f"Open the link below within {expiry_minutes} minutes to choose a new password:\n"
        f"{reset_url}\n\n"
        "This link can only be used once. If you did not request a password reset, "
        "you may safely ignore this message.\n\n"
        f"— {cfg.app_name} Security\n"
        "Preliminary IPR Research Assistant (not legal advice)."
    )

    html_body = (
        "<html><body style=\"font-family: Arial, sans-serif; color: #1e293b; line-height: 1.5;\">"
        f"<h2>{cfg.app_name} Password Reset</h2>"
        f"<p>A single-use password reset was requested for your account (valid for {expiry_minutes} minutes).</p>"
        f"<p><a href=\"{reset_url}\" style=\"display:inline-block;padding:10px 18px;"
        "background:#4f46e5;color:#ffffff;text-decoration:none;border-radius:6px;font-weight:bold;\">"
        "Reset Password</a></p>"
        "<p style=\"font-size: 13px; color: #475569;\">If you did not request this reset, you can safely ignore this email.</p>"
        "</body></html>"
    )

    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    return msg


def send_password_reset_email(
    recipient_email: str,
    raw_token: str,
    settings: Settings | None = None,
) -> EmailDeliveryResult:
    """Send password-reset email via configured SMTP server with safe timeout and error handling."""
    cfg = settings or get_settings()
    if not cfg.smtp_enabled:
        return EmailDeliveryResult(
            sent=False,
            mode="disabled",
            detail="SMTP email delivery is disabled (SMTP_ENABLED=false).",
        )

    host = cfg.smtp_host.strip()
    if not host:
        logger.warning("SMTP_ENABLED is true but SMTP_HOST is empty; skipping email dispatch.")
        return EmailDeliveryResult(
            sent=False,
            mode="misconfigured",
            detail="SMTP delivery enabled without a configured SMTP_HOST.",
        )

    reset_url = build_password_reset_link(raw_token=raw_token, settings=cfg)
    message = build_password_reset_message(
        recipient_email=recipient_email,
        reset_url=reset_url,
        settings=cfg,
    )

    try:
        tls_context = ssl.create_default_context()
        if cfg.smtp_use_ssl:
            with smtplib.SMTP_SSL(
                host=host,
                port=cfg.smtp_port,
                timeout=cfg.smtp_timeout_seconds,
                context=tls_context,
            ) as client:
                if cfg.smtp_username.strip():
                    client.login(cfg.smtp_username.strip(), cfg.smtp_password)
                client.send_message(message)
        else:
            with smtplib.SMTP(
                host=host,
                port=cfg.smtp_port,
                timeout=cfg.smtp_timeout_seconds,
            ) as client:
                client.ehlo()
                if cfg.smtp_use_tls:
                    client.starttls(context=tls_context)
                    client.ehlo()
                if cfg.smtp_username.strip():
                    client.login(cfg.smtp_username.strip(), cfg.smtp_password)
                client.send_message(message)

        logger.info("Dispatched password reset email via SMTP server %s:%s.", host, cfg.smtp_port)
        return EmailDeliveryResult(
            sent=True,
            mode="smtp",
            detail=f"Password reset email delivered via {host}:{cfg.smtp_port}.",
        )
    except (smtplib.SMTPException, OSError, TimeoutError, ssl.SSLError) as exc:
        safe_err = redact_sensitive_text(f"{type(exc).__name__}: {exc}")
        logger.warning("SMTP password reset delivery failed (%s).", safe_err)
        return EmailDeliveryResult(
            sent=False,
            mode="failed",
            detail=f"SMTP delivery failed ({type(exc).__name__}).",
        )
