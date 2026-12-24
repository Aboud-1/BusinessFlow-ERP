from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import User, RefreshSession
from ..schemas import UserCreate, UserUpdate
from ..deps import require, client_ip
from ..security import hash_password
from ..audit import audit
from ..serializers import row
from ..permissions import permissions_for
from datetime import datetime

router=APIRouter(prefix="/users",tags=["users"])
@router.get("")
def list_users(db: Session=Depends(get_db), user: User=Depends(require("users.read"))):
    return [row(u)|{"permissions":permissions_for(u.role)} for u in db.scalars(select(User).order_by(User.id)).all()]
@router.post("",status_code=201)
def create_user(data: UserCreate, request: Request, db: Session=Depends(get_db), user: User=Depends(require("users.write"))):
    if db.scalar(select(User).where(User.email==data.email.lower())): raise HTTPException(409,"Email already exists")
    u=User(email=data.email.lower(),name=data.name,password_hash=hash_password(data.password),role=data.role)
    db.add(u); db.flush(); audit(db,user,"user.created","user",u.id,{"role":u.role},client_ip(request)); db.commit(); return row(u)
@router.patch("/{user_id}")
def update_user(user_id: int, data: UserUpdate, request: Request, db: Session=Depends(get_db), user: User=Depends(require("users.write"))):
    u=db.get(User,user_id)
    if not u: raise HTTPException(404,"User not found")
    if u.id==user.id and (data.is_active is False or (data.role and data.role!="admin")): raise HTTPException(409,"Cannot deactivate or demote yourself")
    if u.role=="admin" and (data.is_active is False or (data.role and data.role!="admin")):
        admins=db.scalar(select(func.count()).select_from(User).where(User.role=="admin",User.is_active==True))
        if admins<=1: raise HTTPException(409,"Cannot remove last admin")
    changes={}
    for k,v in data.model_dump(exclude_unset=True).items():
        changes[k]={"old":getattr(u,k),"new":v}; setattr(u,k,v)
    if data.is_active is False or data.role:
        u.token_version+=1
        from sqlalchemy import update
        db.execute(update(RefreshSession).where(RefreshSession.user_id==u.id).values(revoked_at=datetime.utcnow()))
    audit(db,user,"user.updated","user",u.id,changes,client_ip(request)); db.commit(); return row(u)
