"""HTML + plain-text email templates. Every dynamic value is HTML-escaped (no injection through names or messages)."""
from html import escape as e

_BLUE, _DARK, _BG = "#3498DB", "#174A70", "#F3F9FE"


def _layout(title: str, body_html: str, button: tuple[str, str] | None = None, footer: str = "") -> str:
    btn = (f'<p style="margin:24px 0"><a href="{e(button[1], quote=True)}" style="background:{_BLUE};color:#fff;padding:12px 22px;'
           f'border-radius:10px;text-decoration:none;font-weight:600;display:inline-block">{e(button[0])}</a></p>') if button else ""
    return (f'<!doctype html><html><body style="margin:0;background:{_BG};font-family:Segoe UI,Arial,sans-serif;color:#172B3A">'
            f'<table width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 12px">'
            f'<table width="560" cellpadding="0" cellspacing="0" style="background:#fff;border:1px solid #E2EDF5;border-radius:16px">'
            f'<tr><td style="background:{_BLUE};color:#fff;padding:18px 28px;border-radius:16px 16px 0 0;font-size:20px;font-weight:700">OneHop</td></tr>'
            f'<tr><td style="padding:28px"><h2 style="margin:0 0 12px;color:{_DARK}">{e(title)}</h2>{body_html}{btn}'
            f'<p style="font-size:12px;color:#718096;margin-top:24px">{footer or "You are receiving this because of activity on your OneHop account."}</p>'
            f'</td></tr></table></td></tr></table></body></html>')


def _hi(name: str | None) -> str:
    return f"Hi {name}," if name else "Hi,"


def render(kind: str, **c) -> tuple[str, str, str]:
    """Returns (subject, plain_text, html)."""
    name, link = c.get("name"), c.get("link", "")
    if kind == "verify_email":
        subject = "Verify your OneHop email"
        text = f"{_hi(name)}\n\nConfirm your email address to finish setting up OneHop:\n{link}\n\nThe link works once and expires in 24 hours. If you did not sign up, ignore this email."
        html = _layout("Verify your email", f"<p>{e(_hi(name))}</p><p>Confirm your email address to finish setting up OneHop. The link works once and expires in 24 hours.</p>", ("Verify email", link),
                       "If you did not create a OneHop account, you can ignore this email.")
    elif kind == "reset_password":
        subject = "Reset your OneHop password"
        text = f"{_hi(name)}\n\nChoose a new password here:\n{link}\n\nThe link works once and expires in 1 hour. If you did not ask for this, ignore this email; your password stays the same."
        html = _layout("Reset your password", f"<p>{e(_hi(name))}</p><p>Use the button to choose a new password. The link works once and expires in 1 hour.</p>", ("Choose a new password", link),
                       "If you did not ask for this, ignore this email. Your password has not changed.")
    elif kind == "invitation":
        subject = f"{c['inviter']} invited you to {c['trip_name']} on OneHop"
        msg = f"\n\nMessage from {c['inviter']}: {c['message']}" if c.get("message") else ""
        text = f"{_hi(name)}\n\n{c['inviter']} invited you to join the trip \"{c['trip_name']}\" as {c['role']}.{msg}\n\nOpen OneHop to accept or decline:\n{link}"
        extra = f"<p style='background:{_BG};padding:12px;border-radius:10px'>&ldquo;{e(c['message'])}&rdquo;</p>" if c.get("message") else ""
        html = _layout("You are invited", f"<p>{e(_hi(name))}</p><p><b>{e(c['inviter'])}</b> invited you to join <b>{e(c['trip_name'])}</b> as <b>{e(c['role'])}</b>.</p>{extra}", ("View invitation", link))
    elif kind == "invitation_response":
        verb = "accepted" if c.get("accepted") else "declined"
        subject = f"{c['member']} {verb} your invitation to {c['trip_name']}"
        text = f"{_hi(name)}\n\n{c['member']} {verb} your invitation to \"{c['trip_name']}\".\n{link}"
        html = _layout(f"Invitation {verb}", f"<p>{e(_hi(name))}</p><p><b>{e(c['member'])}</b> {verb} your invitation to <b>{e(c['trip_name'])}</b>.</p>", ("Open trip", link))
    elif kind == "trip_update":
        subject = f"Update to {c['trip_name']}"
        text = f"{_hi(name)}\n\n{c['change']}\n{link}"
        html = _layout("Trip update", f"<p>{e(_hi(name))}</p><p>{e(c['change'])}</p>", ("Open trip", link))
    elif kind == "booking_update":
        subject = f"Booking update for {c['trip_name']}"
        text = f"{_hi(name)}\n\nThe booking record \"{c['booking_title']}\" is now marked {c['status']}.\nThis is a record kept by your group inside OneHop; it is not confirmation from the airline or hotel.\n{link}"
        html = _layout("Booking updated", f"<p>{e(_hi(name))}</p><p>The booking record <b>{e(c['booking_title'])}</b> is now marked <b>{e(c['status'])}</b>.</p>"
                       "<p style='font-size:13px;color:#718096'>This is a record kept by your group inside OneHop. It is not confirmation from the airline or hotel.</p>", ("Open bookings", link))
    else:
        raise ValueError(f"unknown email template: {kind}")
    return subject, text, html
