import json
from sqlalchemy.orm import Session
from .models import AuditLog, User

def audit(db: Session, user: User | None, action: str, entity_type: str, entity_id: str | int = "", details: dict | None = None, ip: str = ""):
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity_type=entity_type, entity_id=str(entity_id), details=json.dumps(details or {}, default=str, ensure_ascii=False), ip=ip))
