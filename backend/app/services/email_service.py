"""Public email API for the rest of the app. `outbox` records what we tried to send (used by tests)."""
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.events import after_commit
from app.integrations.email import sender, templates

outbox: list[dict] = []
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mail")


def _deliver(entry: dict) -> None:
    result = sender.send(entry["to"], entry["subject"], entry["body"], entry["html"])
    entry["status"], entry["detail"] = result.status, result.detail


def send_template(kind: str, to: str, **ctx) -> dict:
    """Render and send. SMTP runs in a background thread so a slow mail server never slows an API request."""
    subject, text, html = templates.render(kind, **ctx)
    entry = {"kind": kind, "to": to, "subject": subject, "body": text, "html": html, "status": "queued", "detail": ""}
    outbox.append(entry)
    if get_settings().email_mode == "smtp":
        _pool.submit(_deliver, entry)
    else:
        _deliver(entry)
    return entry


def queue_template(db: Session, kind: str, to: str, **ctx) -> None:
    """Send only after the surrounding database transaction commits."""
    after_commit(db, lambda: send_template(kind, to, **ctx))
