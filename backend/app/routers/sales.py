from fastapi import Query, APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import SalesInvoiceIn, SalesReturnIn, ReverseIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import invoice, row, rows
from ..services import documents as docs
from ..idempotency import run_idempotent

router=APIRouter(prefix="/sales",tags=["sales"])
@router.get("/invoices")
def list_invoices(status:str|None=None,page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("sales.read"))):
    stmt=select(SalesInvoice)
    if status: stmt=stmt.where(SalesInvoice.status==status)
    items=db.scalars(stmt.order_by(SalesInvoice.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return [invoice(i,lines=False)|{"customer_name":db.get(Customer,i.customer_id).name,"open_amount":str(max(0,i.total-i.paid_amount-i.returned_amount))} for i in items]
@router.post("/invoices",status_code=201)
def create_invoice(data: SalesInvoiceIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("sales.create")),idempotency_key:str|None=Header(None)):
    def call():
        si=docs.create_sales(db,user,data); audit(db,user,"sales.created","sales_invoice",si.id,{"total":str(si.total)},client_ip(request)); return invoice(si),201
    return run_idempotent(db,f"sales.create:{user.id}",idempotency_key,data,call)
@router.get("/invoices/{id}")
def get_invoice(id:int,db: Session=Depends(get_db),user: User=Depends(require("sales.read"))):
    si=db.get(SalesInvoice,id)
    if not si: raise HTTPException(404,"Not found")
    return invoice(si)|{"customer_name":db.get(Customer,si.customer_id).name}
@router.post("/invoices/{id}/post")
def post_invoice(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("sales.post")),idempotency_key:str|None=Header(None)):
    def call():
        si=docs.post_sales(db,user,id); audit(db,user,"sales.posted","sales_invoice",id,{"journal":si.journal_entry_id},client_ip(request)); return invoice(si),200
    return run_idempotent(db,f"sales.post:{user.id}",idempotency_key,{"id":id},call)
@router.post("/invoices/{id}/cancel")
def cancel_invoice(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("sales.post")),idempotency_key:str|None=Header(None)):
    def call():
        si=docs.cancel_sales(db,user,id,data.reversal_date,data.reason); audit(db,user,"sales.cancelled","sales_invoice",id,data.model_dump(mode="json"),client_ip(request)); return invoice(si),200
    return run_idempotent(db,f"sales.cancel:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
@router.get("/returns")
def list_returns(db: Session=Depends(get_db),user: User=Depends(require("returns.read"))):
    return [row(r) for r in db.scalars(select(SalesReturn).order_by(SalesReturn.id.desc())).all()]
@router.post("/returns",status_code=201)
def create_return(data: SalesReturnIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("returns.create")),idempotency_key:str|None=Header(None)):
    def call():
        sr=docs.create_sales_return(db,user,data); audit(db,user,"sales_return.created","sales_return",sr.id,{},client_ip(request)); return row(sr)|{"lines":rows(sr.lines)},201
    return run_idempotent(db,f"sales_return.create:{user.id}",idempotency_key,data,call)
@router.post("/returns/{id}/post")
def post_return(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("returns.post")),idempotency_key:str|None=Header(None)):
    def call():
        sr=docs.post_sales_return(db,user,id); audit(db,user,"sales_return.posted","sales_return",id,{},client_ip(request)); return row(sr)|{"lines":rows(sr.lines)},200
    return run_idempotent(db,f"sales_return.post:{user.id}",idempotency_key,{"id":id},call)
