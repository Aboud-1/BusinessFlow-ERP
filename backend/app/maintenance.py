"""Housekeeping job. Run periodically (cron / scheduler):  python -m app.maintenance
Removes expired idempotency records and long-expired refresh sessions."""
from datetime import datetime, timedelta
from sqlalchemy import delete
from .db import SessionLocal
from .models import IdempotencyRecord, RefreshSession

def run(idempotency_days: int = 7, session_grace_days: int = 30) -> dict:
    now = datetime.utcnow()
    with SessionLocal() as db:
        a = db.execute(delete(IdempotencyRecord).where(IdempotencyRecord.created_at < now - timedelta(days=idempotency_days))).rowcount
        b = db.execute(delete(RefreshSession).where(RefreshSession.expires_at < now - timedelta(days=session_grace_days))).rowcount
        db.commit()
    return {"idempotency_records_deleted": a, "refresh_sessions_deleted": b}

if __name__ == "__main__":
    print(run())
