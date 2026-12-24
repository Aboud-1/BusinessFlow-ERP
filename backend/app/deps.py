from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt
from .db import get_db
from .models import User, RefreshSession
from .security import decode_access
from .permissions import has_permission

bearer = HTTPBearer(auto_error=False)

def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds: raise HTTPException(401, "Authentication required")
    try: payload = decode_access(creds.credentials)
    except jwt.PyJWTError: raise HTTPException(401, "Invalid or expired token")
    if payload.get("typ") != "access": raise HTTPException(401, "Invalid token type")
    user = db.get(User, int(payload["sub"]))
    sess = db.get(RefreshSession, int(payload["sid"]))
    if not user or not user.is_active or user.token_version != payload.get("ver") or not sess or sess.revoked_at or sess.user_id != user.id:
        raise HTTPException(401, "Session revoked or user inactive")
    return user

def require(perm: str):
    def dep(user: User = Depends(current_user)):
        if not has_permission(user.role, perm): raise HTTPException(403, "Permission denied")
        return user
    return dep

def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""
