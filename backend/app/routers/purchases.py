from datetime import date
from fastapi import Query, APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import PurchaseInvoiceIn, PurchaseReturnIn, ReverseIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import invoice, row, rows
from ..services import documents as docs
from ..idempotency import run_idempotent

router=APIRouter(prefix="/purchases",tags=["purchases"])
@router.get("/register")
def register(start:date|None=None,end:date|None=None,supplier_id:int|None=None,imports_only:bool=False,q:str="",page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("purchases.read"))):
    """Purchases / imports register: who we bought from, supplier invoice, import document, items, totals, currency, receipt status and extra costs."""
    stmt=select(PurchaseInvoice,Supplier).join(Supplier,Supplier.id==PurchaseInvoice.supplier_id)
    if start: stmt=stmt.where(PurchaseInvoice.invoice_date>=start)
    if end: stmt=stmt.where(PurchaseInvoice.invoice_date<=end)
    if supplier_id: stmt=stmt.where(PurchaseInvoice.supplier_id==supplier_id)
    if imports_only: stmt=stmt.where(PurchaseInvoice.is_import.is_(True))
    if q: stmt=stmt.where(or_(Supplier.name.ilike(f"%{q}%"),PurchaseInvoice.number.ilike(f"%{q}%"),PurchaseInvoice.supplier_invoice_no.ilike(f"%{q}%"),PurchaseInvoice.import_number.ilike(f"%{q}%")))
    base=(db.get(Company,1).base_currency if db.get(Company,1) else "")
    out=[]
    for pi,sup in db.execute(stmt.order_by(PurchaseInvoice.id.desc()).offset((page-1)*page_size).limit(page_size)).all():
        out.append({"id":pi.id,"number":pi.number,"import_number":pi.import_number,"is_import":pi.is_import,"supplier_invoice_no":pi.supplier_invoice_no,"supplier_id":sup.id,"supplier_name":sup.name,"supplier_country":sup.country,
            "invoice_date":pi.invoice_date.isoformat(),"arrival_date":pi.arrival_date.isoformat() if pi.arrival_date else None,"status":pi.status,"receipt_status":{"posted":"received","draft":"pending","cancelled":"cancelled"}[pi.status],
            "currency":pi.currency or base,"exchange_rate":str(pi.exchange_rate),"foreign_total":str(pi.foreign_subtotal),"subtotal":str(pi.subtotal),"total":str(pi.total),"landed_cost_total":str(pi.landed_cost_total),
            "items":[{"name":l.product_name_snapshot,"quantity":str(l.quantity),"unit":l.unit_snapshot} for l in pi.lines]})
    return out
@router.get("/invoices")
def list_invoices(status:str|None=None,page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("purchases.read"))):
    stmt=select(PurchaseInvoice)
    if status: stmt=stmt.where(PurchaseInvoice.status==status)
    items=db.scalars(stmt.order_by(PurchaseInvoice.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return [invoice(i,lines=False)|{"supplier_name":db.get(Supplier,i.supplier_id).name,"open_amount":str(max(0,i.total-i.paid_amount-i.returned_amount))} for i in items]
@router.post("/invoices",status_code=201)
def create_invoice(data: PurchaseInvoiceIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("purchases.create")),idempotency_key:str|None=Header(None)):
    def call():
        pi=docs.create_purchase(db,user,data); audit(db,user,"purchases.created","purchase_invoice",pi.id,{"total":str(pi.total)},client_ip(request)); return invoice(pi),201
    return run_idempotent(db,f"purchases.create:{user.id}",idempotency_key,data,call)
@router.get("/invoices/{id}")
def get_invoice(id:int,db: Session=Depends(get_db),user: User=Depends(require("purchases.read"))):
    pi=db.get(PurchaseInvoice,id)
    if not pi: raise HTTPException(404,"Not found")
    sup=db.get(Supplier,pi.supplier_id)
    return invoice(pi)|{"supplier_name":sup.name,"supplier_country":sup.country,"costs":[row(c) for c in pi.costs]}
@router.post("/invoices/{id}/post")
def post_invoice(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("purchases.post")),idempotency_key:str|None=Header(None)):
    def call():
        pi=docs.post_purchase(db,user,id); audit(db,user,"purchases.posted","purchase_invoice",id,{"journal":pi.journal_entry_id},client_ip(request)); return invoice(pi),200
    return run_idempotent(db,f"purchases.post:{user.id}",idempotency_key,{"id":id},call)
@router.post("/invoices/{id}/cancel")
def cancel_invoice(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("purchases.post")),idempotency_key:str|None=Header(None)):
    def call():
        pi=docs.cancel_purchase(db,user,id,data.reversal_date,data.reason); audit(db,user,"purchases.cancelled","purchase_invoice",id,data.model_dump(mode="json"),client_ip(request)); return invoice(pi),200
    return run_idempotent(db,f"purchases.cancel:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
@router.get("/returns")
def list_returns(db: Session=Depends(get_db),user: User=Depends(require("returns.read"))):
    return [row(r) for r in db.scalars(select(PurchaseReturn).order_by(PurchaseReturn.id.desc())).all()]
@router.post("/returns",status_code=201)
def create_return(data: PurchaseReturnIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("returns.create")),idempotency_key:str|None=Header(None)):
    def call():
        pr=docs.create_purchase_return(db,user,data); audit(db,user,"purchase_return.created","purchase_return",pr.id,{},client_ip(request)); return row(pr)|{"lines":rows(pr.lines)},201
    return run_idempotent(db,f"purchase_return.create:{user.id}",idempotency_key,data,call)
@router.post("/returns/{id}/post")
def post_return(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("returns.post")),idempotency_key:str|None=Header(None)):
    def call():
        pr=docs.post_purchase_return(db,user,id); audit(db,user,"purchase_return.posted","purchase_return",id,{},client_ip(request)); return row(pr)|{"lines":rows(pr.lines)},200
    return run_idempotent(db,f"purchase_return.post:{user.id}",idempotency_key,{"id":id},call)
