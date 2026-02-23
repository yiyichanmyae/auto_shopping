from datetime import datetime
import smtplib
from email.mime.text import MIMEText

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import EmailNotification, User
from app.services.llm_service import llm_service


async def queue_email_if_needed(
    db: Session,
    user_id: int,
    subject: str,
    body: str,
    trigger_context: str,
):
    user = db.get(User, user_id)
    if not user:
        return None

    profile = f"email={user.email}; active={user.is_active};"
    should_send = await llm_service.should_send_email(trigger_context, profile)
    if not should_send:
        return None

    notification = EmailNotification(
        user_id=user_id,
        subject=subject,
        body=body,
        trigger_context=trigger_context,
        sent=False,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def flush_email_queue(db: Session):
    pending = db.query(EmailNotification).filter(EmailNotification.sent == False).all()  # noqa: E712

    if not settings.smtp_host:
        for e in pending:
            e.sent = True
            e.sent_at = datetime.utcnow()
        db.commit()
        return {"sent": len(pending), "mode": "mock"}

    sent_count = 0
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        for e in pending:
            user = db.get(User, e.user_id)
            if not user:
                continue
            msg = MIMEText(e.body)
            msg["Subject"] = e.subject
            msg["From"] = settings.smtp_sender
            msg["To"] = user.email

            server.sendmail(settings.smtp_sender, [user.email], msg.as_string())
            e.sent = True
            e.sent_at = datetime.utcnow()
            sent_count += 1

    db.commit()
    return {"sent": sent_count, "mode": "smtp"}
