from datetime import datetime, timedelta
from collections import defaultdict, deque
import time
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import User, RefreshSession, Company
from ..schemas import Login, PasswordChange
from ..security import verify_password, hash_password, new_token, hash_token, access_token
from ..config import settings
from ..deps import current_user, client_ip
from ..permissions import permissions_for
from ..audit import audit

router=APIRouter(prefix="/auth",tags=["auth"])
_attempts=defaultdict(deque)  # key -> timestamps of FAILED logins (in-process; use a shared store when running several workers)
_GC_THRESHOLD=10000
_DUMMY_HASH=hash_password("timing-equalisation-dummy")

def _prune(q,now,window):
    while q and now-q[0]>window: q.popleft()

def _gc(now,window):
    if len(_attempts)<_GC_THRESHOLD: return
    for k in [k for k,q in _attempts.items() if not q or now-q[-1]>window]: _attempts.pop(k,None)

def check_login_limits(ip:str,email:str):
    now=time.time(); w=settings.login_window_seconds; _gc(now,w)
    for key,limit in ((f"ip:{ip}",settings.login_max_failures_per_ip),(f"acct:{email}",settings.login_max_failures_per_account)):
        q=_attempts[key]; _prune(q,now,w)
        if len(q)>=limit: raise HTTPException(429,"Too many login attempts")

def record_login_failure(ip:str,email:str):
    now=time.time()
    _attempts[f"ip:{ip}"].append(now); _attempts[f"acct:{email}"].append(now)

def set_cookie(resp, token):
    resp.set_cookie("bf_refresh", token, httponly=True, samesite="lax", secure=settings.secure_cookie, max_age=settings.refresh_token_days*86400, path="/api/v1/auth")

def issue(db, resp, user, request, family=None, replaces=None):
    raw=new_token(); fam=family or new_token()
    sess=RefreshSession(user_id=user.id, token_hash=hash_token(raw), family_id=fam, expires_at=datetime.utcnow()+timedelta(days=settings.refresh_token_days), user_agent=request.headers.get("user-agent","")[:300], ip=client_ip(request))
    db.add(sess); db.flush()
    if replaces is not None: replaces.replaced_by_id=sess.id
    set_cookie(resp, raw)
    return {"access_token":access_token(user.id,sess.id,user.token_version),"token_type":"bearer","user":{"id":user.id,"email":user.email,"name":user.name,"role":user.role,"permissions":permissions_for(user.role)}}

@router.post("/login")
def login(data: Login, request: Request, response: Response, db: Session=Depends(get_db)):
    ip=client_ip(request); email=data.email.lower()
    check_login_limits(ip,email)
    user=db.scalar(select(User).where(User.email==email))
    ok=verify_password(data.password, user.password_hash if user else _DUMMY_HASH)  # constant work whether or not the account exists
    if not user or not user.is_active or not ok:
        record_login_failure(ip,email)
        audit(db,None,"login.failed","user",email,{},ip); db.commit(); raise HTTPException(401,"Invalid credentials")
    _attempts.pop(f"acct:{email}",None)
    out=issue(db,response,user,request)
    audit(db,user,"login.success","user",user.id,{},ip); db.commit(); return out

@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session=Depends(get_db)):
    if request.headers.get("x-requested-with")!="XMLHttpRequest": raise HTTPException(400,"Missing request header")
    raw=request.cookies.get("bf_refresh")
    if not raw: raise HTTPException(401,"No refresh token")
    sess=db.scalar(select(RefreshSession).where(RefreshSession.token_hash==hash_token(raw)).with_for_update())
    if not sess: raise HTTPException(401,"Invalid refresh token")
    if sess.revoked_at:
        db.execute(update(RefreshSession).where(RefreshSession.family_id==sess.family_id).values(revoked_at=datetime.utcnow()))
        audit(db,None,"refresh.reuse_detected","session",sess.id,{},client_ip(request)); db.commit(); raise HTTPException(401,"Refresh token reuse detected")
    if sess.expires_at<datetime.utcnow(): raise HTTPException(401,"Refresh token expired")
    user=db.get(User,sess.user_id)
    if not user or not user.is_active: raise HTTPException(401,"User inactive")
    sess.revoked_at=datetime.utcnow()
    out=issue(db,response,user,request,family=sess.family_id,replaces=sess)
    audit(db,user,"refresh.rotated","session",sess.id,{},client_ip(request)); db.commit(); return out

@router.post("/logout")
def logout(request: Request, response: Response, db: Session=Depends(get_db), user: User=Depends(current_user)):
    raw=request.cookies.get("bf_refresh")
    if raw:
        sess=db.scalar(select(RefreshSession).where(RefreshSession.token_hash==hash_token(raw)))
        if sess: sess.revoked_at=datetime.utcnow()
    response.delete_cookie("bf_refresh",path="/api/v1/auth")
    audit(db,user,"logout","user",user.id,{},client_ip(request)); db.commit(); return {"ok":True}

@router.get("/me")
def me(user: User=Depends(current_user), db: Session=Depends(get_db)):
    c=db.get(Company,1)
    return {"id":user.id,"email":user.email,"name":user.name,"role":user.role,"permissions":permissions_for(user.role),"company":{"name":c.name if c else "","trade_name":c.trade_name if c else "","base_currency":c.base_currency if c else settings.base_currency,"country":c.country if c else "","city":c.city if c else ""}}

@router.post("/change-password")
def change_password(data: PasswordChange, request: Request, response: Response, db: Session=Depends(get_db), user: User=Depends(current_user)):
    if not verify_password(data.current_password,user.password_hash): raise HTTPException(400,"Current password incorrect")
    user.password_hash=hash_password(data.new_password); user.token_version+=1
    db.execute(update(RefreshSession).where(RefreshSession.user_id==user.id,RefreshSession.revoked_at.is_(None)).values(revoked_at=datetime.utcnow()))
    response.delete_cookie("bf_refresh",path="/api/v1/auth")
    audit(db,user,"password.changed","user",user.id,{},client_ip(request)); db.commit(); return {"ok":True}
