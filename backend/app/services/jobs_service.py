from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from typing import Optional

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.entities import User
from app.services.email_service import flush_email_queue
from app.services.ncf_service import train_ncf_model
from app.services.recommendation_service import refresh_recommendations_for_all_users

scheduler: Optional[AsyncIOScheduler] = None


async def _job_refresh_recommendations():
    # Use a short-lived DB session per job run to avoid leaking connections.
    db = SessionLocal()
    try:
        await refresh_recommendations_for_all_users(db, top_k=10, queue_email=True)
    finally:
        db.close()


def _job_train_ncf():
    db = SessionLocal()
    try:
        train_ncf_model(db)
    finally:
        db.close()


def _job_flush_notifications():
    db = SessionLocal()
    try:
        flush_email_queue(db)
    finally:
        db.close()


def start_scheduler():
    global scheduler
    if scheduler is not None:
        return scheduler

    # Job IDs are stable so repeated startup calls replace existing definitions safely.
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(_job_train_ncf, "interval", minutes=settings.ncf_train_interval_minutes, id="train_ncf", replace_existing=True)
    scheduler.add_job(
        _job_refresh_recommendations,
        "interval",
        minutes=settings.recommendation_refresh_interval_minutes,
        id="refresh_recommendations",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_flush_notifications,
        "interval",
        minutes=settings.email_flush_interval_minutes,
        id="flush_notifications",
        replace_existing=True,
    )
    scheduler.start()
    return scheduler


def stop_scheduler():
    global scheduler
    if scheduler:
        scheduler.shutdown(wait=False)
        scheduler = None


async def run_job_now(job_name: str):
    if job_name == "train_ncf":
        _job_train_ncf()
        return {"ok": True, "job": job_name}
    if job_name == "refresh_recommendations":
        await _job_refresh_recommendations()
        return {"ok": True, "job": job_name}
    if job_name == "flush_notifications":
        _job_flush_notifications()
        return {"ok": True, "job": job_name}

    return {"ok": False, "error": f"Unknown job: {job_name}"}


def scheduler_status():
    global scheduler
    if not scheduler:
        return {"running": False, "jobs": []}

    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({"id": job.id, "next_run_time": str(job.next_run_time)})
    return {"running": scheduler.running, "jobs": jobs}


def active_user_count():
    db = SessionLocal()
    try:
        return len(db.scalars(select(User.id).where(User.is_active == True)).all())  # noqa: E712
    finally:
        db.close()
