from datetime import date
from decimal import Decimal as D
from fastapi import Query, APIRouter, Depends, Request, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import CompanyIn
from ..deps import require, current_user, client_ip
from ..audit import audit
from ..serializers import row, rows, journal, clean
from ..services.accounting import account_balance, mapped_account
from ..services import reports

router=APIRouter(tags=["dashboard-audit-settings"])
@router.get("/dashboard")
def dashboard(db: Session=Depends(get_db),user: User=Depends(require("dashboard.read"))):
    t=date.today(); start=date(t.year,t.month,1)
    sales=sum((D(i.total) for i in db.scalars(select(SalesInvoice).where(SalesInvoice.status=="posted",SalesInvoice.invoice_date>=start,SalesInvoice.invoice_date<=t)).all()),D(0))
    purchases=sum((D(i.total) for i in db.scalars(select(PurchaseInvoice).where(PurchaseInvoice.status=="posted",PurchaseInvoice.invoice_date>=start,PurchaseInvoice.invoice_date<=t)).all()),D(0))
    inv=sum((D(b.total_value) for b in db.scalars(select(InventoryBalance)).all()),D(0))
    ar=account_balance(db,mapped_account(db,"ar").id,None,t); ap=-account_balance(db,mapped_account(db,"ap").id,None,t)
    inc=reports.income_statement(db,start,t)
    low=db.scalar(select(func.count()).select_from(Product).join(InventoryBalance,InventoryBalance.product_id==Product.id).where(Product.is_active==True,InventoryBalance.quantity<=Product.reorder_level))
    recent=db.scalars(select(JournalEntry).order_by(JournalEntry.id.desc()).limit(8)).all()
    return clean({"period_start":start,"as_of":t,"sales":sales,"purchases":purchases,"inventory_value":inv,"accounts_receivable":ar,"accounts_payable":ap,"expenses":inc["operating_expenses"],"net_profit":inc["net_profit"],"low_stock_count":low,"recent_journals":[journal(j) for j in recent],"counts":{"products":db.scalar(select(func.count()).select_from(Product)),"customers":db.scalar(select(func.count()).select_from(Customer)),"suppliers":db.scalar(select(func.count()).select_from(Supplier)),"invoices":db.scalar(select(func.count()).select_from(SalesInvoice))}})
@router.get("/audit")
def audit_logs(page:int=Query(1,ge=1,le=100000),page_size:int=Query(100,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("audit.read"))):
    items=db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return [row(a)|{"user_name":db.get(User,a.user_id).name if a.user_id else "system"} for a in items]
@router.get("/settings/company")
def get_company(db: Session=Depends(get_db),user: User=Depends(require("settings.read"))): return row(db.get(Company,1))
@router.get("/company/profile")
def company_profile(db: Session=Depends(get_db),user: User=Depends(current_user)):
    """Company identity for every authenticated user (print headers, document titles, currency)."""
    c=db.get(Company,1)
    return {k:v for k,v in row(c).items() if k!="id"} if c else {}
@router.put("/settings/company")
def update_company(data: CompanyIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("settings.write"))):
    c=db.get(Company,1)
    if not c: raise HTTPException(404,"Not found")
    payload=data.model_dump(); confirm=payload.pop("confirm_currency_change")
    old_cur=c.base_currency
    if payload["base_currency"]!=old_cur:
        posted=db.scalar(select(JournalEntry.id).where(JournalEntry.status=="posted").limit(1))
        if posted and not confirm: raise HTTPException(409,"Changing the company currency does not convert existing amounts: every document and report will be relabelled. Confirm to proceed.")
    for k,v in payload.items(): setattr(c,k,v)
    audit(db,user,"settings.updated","company",1,{k:v for k,v in data.model_dump(mode="json").items() if k!="logo_data"}|{"previous_currency":old_cur},client_ip(request)); db.commit(); return row(c)
