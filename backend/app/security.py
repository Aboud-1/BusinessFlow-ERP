import hashlib, secrets
from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from .config import settings

pwd = PasswordHash.recommended()
ALGO = "HS256"

def hash_password(p: str) -> str: return pwd.hash(p)
def verify_password(p: str, h: str) -> bool:
    try: return pwd.verify(p, h)
    except Exception: return False
def hash_token(t: str) -> str: return hashlib.sha256(t.encode()).hexdigest()
def new_token() -> str: return secrets.token_urlsafe(48)
def access_token(user_id: int, session_id: int, version: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode({"sub": str(user_id), "sid": session_id, "ver": version, "exp": exp, "iat": datetime.now(timezone.utc), "typ": "access"}, settings.jwt_secret, algorithm=ALGO)
def decode_access(t: str) -> dict:
    return jwt.decode(t, settings.jwt_secret, algorithms=[ALGO], options={"require": ["exp","sub","sid","ver","typ"]})
