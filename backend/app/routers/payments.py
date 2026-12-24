from fastapi import Query, APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import PaymentIn, ReverseIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import payment, row
from ..services import documents as docs
from ..idempotency import run_idempotent

router=APIRouter(prefix="/payments",tags=["payments"])
@router.get("")
def list_payments(page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("payments.read"))):
    items=db.scalars(select(Payment).order_by(Payment.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    cust_ids={p.party_id for p in items if p.party_type=="customer"}; sup_ids={p.party_id for p in items if p.party_type!="customer"}
    cust={c.id:c.name for c in db.scalars(select(Customer).where(Customer.id.in_(cust_ids))).all()} if cust_ids else {}
    sup={x.id:x.name for x in db.scalars(select(Supplier).where(Supplier.id.in_(sup_ids))).all()} if sup_ids else {}
    return [payment(p)|{"party_name":(cust if p.party_type=="customer" else sup).get(p.party_id,"")} for p in items]
@router.post("",status_code=201)
def create_payment(data: PaymentIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("payments.create")),idempotency_key:str|None=Header(None)):
    def call():
        p=docs.create_payment(db,user,data); audit(db,user,"payment.created","payment",p.id,{"amount":str(p.amount),"kind":p.kind},client_ip(request)); return payment(p),201
    return run_idempotent(db,f"payments.create:{user.id}",idempotency_key,data,call)
@router.post("/{id}/reverse")
def reverse_payment(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("payments.reverse")),idempotency_key:str|None=Header(None)):
    def call():
        p=docs.reverse_payment(db,user,id,data.reversal_date,data.reason); audit(db,user,"payment.reversed","payment",id,data.model_dump(mode="json"),client_ip(request)); return payment(p),200
    return run_idempotent(db,f"payments.reverse:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
