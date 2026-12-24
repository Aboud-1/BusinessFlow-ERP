import hashlib, json
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .models import IdempotencyRecord

def payload_hash(payload) -> str:
    return hashlib.sha256(json.dumps(jsonable_encoder(payload), sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()).hexdigest()

def run_idempotent(db: Session, scope: str, key: str | None, payload, call):
    if not key:
        body, code = call()
        db.commit()
        return JSONResponse(status_code=code, content=jsonable_encoder(body))
    if len(key) > 120: raise HTTPException(400, "Idempotency key too long")
    h = payload_hash(payload)
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:v))"), {"v": scope + ":" + key})
    existing = db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope == scope, IdempotencyRecord.key == key))
    if existing:
        if existing.request_hash != h: raise HTTPException(409, "Idempotency key reused with different payload")
        return JSONResponse(status_code=existing.response_code, content=json.loads(existing.response_body), headers={"Idempotency-Replayed": "true"})
    body, code = call()
    encoded = jsonable_encoder(body)
    db.add(IdempotencyRecord(scope=scope, key=key, request_hash=h, response_code=code, response_body=json.dumps(encoded, ensure_ascii=False)))
    db.commit()
    return JSONResponse(status_code=code, content=encoded)
