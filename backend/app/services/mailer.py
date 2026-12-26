import logging
import smtplib
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("navisense.mail")
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mail")


def is_configured() -> bool:
    return bool(get_settings().smtp_host)


def send(to: str, subject: str, body: str) -> str:
    """Returns what really happened: sent, failed or not_configured."""
    s = get_settings()
    if not is_configured():
        return "not_configured"
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = s.smtp_from, to, subject.replace("\n", " ")
    message.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as server:
            if s.smtp_port != 1025:  # 1025 is the usual port of a local test mail server
                server.starttls()
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password)
            server.send_message(message)
        return "sent"
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("Email could not be sent: %s", exc)
        return "failed"


def send_later(to: str, subject: str, body: str) -> None:
    _pool.submit(send, to, subject, body)
