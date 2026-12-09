"""Sends one email. Reports what REALLY happened; never claims delivery.

Statuses:
  accepted_by_smtp        the SMTP server accepted the message (it can still bounce later; we cannot know)
  failed                  connection/authentication/refusal error (reason class is logged, never credentials)
  written_to_dev_outbox   EMAIL_MODE=console: saved as an .html file in DEV_OUTBOX_DIR, nothing was sent
"""
import logging
import re
import smtplib
import time
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path

from app.core.config import get_settings

log = logging.getLogger("onehop.email")


@dataclass
class SendResult:
    status: str
    detail: str = ""


def mask(addr: str) -> str:
    name, _, domain = addr.partition("@")
    return f"{name[:1]}***@{domain}"


def send(to: str, subject: str, text: str, html: str) -> SendResult:
    s = get_settings()
    if s.email_mode == "smtp" and s.smtp_host:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = s.email_from, to, subject
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
        try:
            smtp_cls = smtplib.SMTP_SSL if s.smtp_port == 465 else smtplib.SMTP
            with smtp_cls(s.smtp_host, s.smtp_port, timeout=10) as smtp:
                if s.smtp_port != 465:
                    smtp.starttls()
                if s.smtp_user:
                    smtp.login(s.smtp_user, s.smtp_password.get_secret_value())
                smtp.send_message(msg)
            result = SendResult("accepted_by_smtp")
        except Exception as exc:  # never include exc text: it can echo server banners or credentials
            result = SendResult("failed", type(exc).__name__)
    else:
        try:
            out = Path(s.dev_outbox_dir)
            out.mkdir(parents=True, exist_ok=True)
            slug = re.sub(r"[^a-z0-9]+", "-", subject.lower())[:40]
            f = out / f"{int(time.time() * 1000)}-{slug}.html"
            f.write_text(f"<!-- to: {to} | subject: {subject} -->\n{html}", encoding="utf-8")
            result = SendResult("written_to_dev_outbox", str(f))
        except OSError as exc:
            result = SendResult("failed", type(exc).__name__)
    log.info("email to=%s subject=%r status=%s%s", mask(to), subject, result.status, f" ({result.detail})" if result.status == "failed" else "")
    return result
