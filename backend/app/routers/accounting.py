from datetime import date, datetime
from decimal import Decimal as D
from fastapi import APIRouter, Depends, HTTPException, Request, Header, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import AccountIn, JournalIn, MappingIn, PeriodStatus, ReverseIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import row, rows, journal, clean
from ..services.accounting import create_journal, post_journal, reverse_journal, mapped_account, account_balance, period_for
from ..services import reports
from ..idempotency import run_idempotent

router=APIRouter(prefix="/accounting",tags=["accounting"])
@router.get("/accounts")
def accounts(db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))): return rows(db.scalars(select(Account).order_by(Account.code)).all())
@router.post("/accounts",status_code=201)
def create_account(data: AccountIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("accounting.write"))):
    nb="debit" if data.type in ("asset","expense","cogs") else "credit"
    a=Account(**data.model_dump(),normal_balance=nb,is_system=False); db.add(a); db.flush(); audit(db,user,"account.created","account",a.id,{},client_ip(request)); db.commit(); return row(a)
@router.patch("/accounts/{id}")
def update_account(id:int,data: AccountIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("accounting.write"))):
    a=db.get(Account,id)
    if not a: raise HTTPException(404,"Not found")
    used=db.scalar(select(JournalLine.id).where(JournalLine.account_id==id).limit(1))
    if used and (data.type!=a.type or data.code!=a.code): raise HTTPException(409,"Cannot change type/code of used account")
    for k,v in data.model_dump().items(): setattr(a,k,v)
    a.normal_balance="debit" if a.type in ("asset","expense","cogs") else "credit"
    audit(db,user,"account.updated","account",id,{},client_ip(request)); db.commit(); return row(a)
@router.get("/mappings")
def mappings(db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))):
    return [row(m)|{"account_code":db.get(Account,m.account_id).code,"account_name":db.get(Account,m.account_id).name_en} for m in db.scalars(select(AccountMapping).order_by(AccountMapping.key)).all()]
@router.put("/mappings/{key}")
def update_mapping(key:str,data: MappingIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("mappings.write"))):
    m=db.get(AccountMapping,key)
    if not m: raise HTTPException(404,"Mapping not found")
    a=db.get(Account,data.account_id)
    if not a or not a.is_active or not a.is_postable: raise HTTPException(400,"Account invalid")
    old=m.account_id; m.account_id=a.id; m.updated_at=datetime.utcnow()
    audit(db,user,"mapping.updated","account_mapping",key,{"old":old,"new":a.id},client_ip(request)); db.commit(); return row(m)
@router.get("/journals")
def journals(status:str|None=None,page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))):
    stmt=select(JournalEntry)
    if status: stmt=stmt.where(JournalEntry.status==status)
    items=db.scalars(stmt.order_by(JournalEntry.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return [journal(j) for j in items]
@router.post("/journals",status_code=201)
def create_je(data: JournalIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("accounting.write")),idempotency_key:str|None=Header(None)):
    def call():
        je=create_journal(db,user,data.entry_date,data.description,[l.model_dump() for l in data.lines],post=data.post)
        audit(db,user,"journal.created","journal_entry",je.id,{"status":je.status},client_ip(request)); return journal(je),201
    return run_idempotent(db,f"accounting.journal.create:{user.id}",idempotency_key,data,call)
@router.get("/journals/{id}")
def get_je(id:int,db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))):
    je=db.get(JournalEntry,id)
    if not je: raise HTTPException(404,"Not found")
    return journal(je)
@router.post("/journals/{id}/post")
def post_je(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("accounting.post")),idempotency_key:str|None=Header(None)):
    def call():
        je=db.get(JournalEntry,id)
        if not je: raise HTTPException(404,"Not found")
        post_journal(db,je,user); audit(db,user,"journal.posted","journal_entry",id,{},client_ip(request)); return journal(je),200
    return run_idempotent(db,f"accounting.journal.post:{user.id}",idempotency_key,{"id":id},call)
@router.post("/journals/{id}/reverse")
def reverse_je(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("accounting.reverse")),idempotency_key:str|None=Header(None)):
    def call():
        je=db.get(JournalEntry,id)
        if not je: raise HTTPException(404,"Not found")
        rev=reverse_journal(db,je,user,data.reversal_date,data.reason); audit(db,user,"journal.reversed","journal_entry",id,{"reversal":rev.id,"reason":data.reason},client_ip(request)); return journal(rev),201
    return run_idempotent(db,f"accounting.journal.reverse:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
@router.get("/fiscal-years")
def fiscal_years(db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))): return rows(db.scalars(select(FiscalYear).order_by(FiscalYear.start_date)).all())
@router.get("/periods")
def periods(db: Session=Depends(get_db),user: User=Depends(require("accounting.read"))): return rows(db.scalars(select(AccountingPeriod).order_by(AccountingPeriod.start_date)).all())
@router.patch("/periods/{id}")
def set_period(id:int,data: PeriodStatus,request: Request,db: Session=Depends(get_db),user: User=Depends(require("periods.manage"))):
    p=db.get(AccountingPeriod,id)
    if not p: raise HTTPException(404,"Not found")
    old=p.status; p.status=data.status
    if data.status=="closed": p.closed_by=user.id; p.closed_at=datetime.utcnow()
    else: p.closed_by=None; p.closed_at=None
    audit(db,user,"period.status_changed","accounting_period",id,{"old":old,"new":data.status,"reason":data.reason},client_ip(request)); db.commit(); return row(p)
@router.post("/fiscal-years/{id}/close")
def close_year(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("periods.manage")),idempotency_key:str|None=Header(None)):
    def call():
        fy=db.get(FiscalYear,id)
        if not fy or fy.status!="open": raise HTTPException(409,"Fiscal year not open")
        for model,field in [(SalesInvoice,"invoice_date"),(PurchaseInvoice,"invoice_date"),(Expense,"expense_date"),(OtherIncome,"income_date"),(SalesReturn,"return_date"),(PurchaseReturn,"return_date"),(JournalEntry,"entry_date")]:
            col=getattr(model,field)
            if db.scalar(select(model.id).where(model.status=="draft",col>=fy.start_date,col<=fy.end_date).limit(1)): raise HTTPException(409,"Draft documents exist in fiscal year")
        lines=[]; ret_debit=D(0); ret_credit=D(0)
        for a in db.scalars(select(Account).where(Account.type.in_(["revenue","expense","cogs"]))).all():
            d,c=reports.sums(db,a.id,fy.start_date,fy.end_date); bal=d-c
            if bal>0: lines.append({"account_id":a.id,"credit":bal}); ret_debit+=bal
            elif bal<0: lines.append({"account_id":a.id,"debit":-bal}); ret_credit+=-bal
        je=None
        if lines:
            if ret_debit>ret_credit: lines.append({"key":"retained_earnings","debit":ret_debit-ret_credit})
            elif ret_credit>ret_debit: lines.append({"key":"retained_earnings","credit":ret_credit-ret_debit})
            je=create_journal(db,user,fy.end_date,f"Year-end closing {fy.name}",lines,reference_type="year_end_close",reference_id=fy.id,source_module="accounting")
        for p in db.scalars(select(AccountingPeriod).where(AccountingPeriod.fiscal_year_id==fy.id)).all():
            p.status="closed"; p.closed_by=user.id; p.closed_at=datetime.utcnow()
        fy.status="closed"
        audit(db,user,"fiscal_year.closed","fiscal_year",id,{"closing_journal":je.id if je else None},client_ip(request))
        return {"fiscal_year":row(fy),"closing_journal":journal(je) if je else None},200
    return run_idempotent(db,f"accounting.year_close:{user.id}",idempotency_key,{"id":id},call)
@router.get("/reports/trial-balance")
def trial_balance(start:date,end:date,active_only:bool=False,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.trial_balance(db,start,end,active_only))
@router.get("/reports/income-statement")
def income_statement(start:date,end:date,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.income_statement(db,start,end))
@router.get("/reports/balance-sheet")
def balance_sheet(as_of:date,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.balance_sheet(db,as_of))
@router.get("/reports/cash-flow")
def cash_flow(start:date,end:date,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.cashflow(db,start,end))
@router.get("/reports/trends")
def report_trends(end:date,months:int=Query(6,ge=2,le=24),db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.trends(db,end,months))
@router.get("/reports/expense-breakdown")
def report_expense_breakdown(start:date,end:date,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.expense_breakdown(db,start,end))
@router.get("/reports/top-products")
def report_top_products(start:date,end:date,limit:int=Query(5,ge=1,le=20),db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.top_products(db,start,end,limit))
@router.get("/reports/general-ledger")
def general_ledger(start:date,end:date,account_id:int|None=None,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))):
    stmt=select(JournalLine,JournalEntry,Account).join(JournalEntry,JournalLine.entry_id==JournalEntry.id).join(Account,JournalLine.account_id==Account.id).where(JournalEntry.status.in_(["posted","reversed"]),JournalEntry.posting_date>=start,JournalEntry.posting_date<=end)
    if account_id: stmt=stmt.where(JournalLine.account_id==account_id)
    stmt=stmt.order_by(JournalEntry.posting_date,JournalEntry.id,JournalLine.id)
    running={}; out=[]
    for jl,je,a in db.execute(stmt).all():
        opening=account_balance(db,a.id,None,date.fromordinal(start.toordinal()-1)) if a.id not in running else running[a.id]
        if a.id not in running: running[a.id]=opening
        running[a.id]+=D(jl.debit)-D(jl.credit)
        out.append({"line_id":jl.id,"entry_id":je.id,"entry_number":je.number,"posting_date":je.posting_date,"account_id":a.id,"account_code":a.code,"account_name":a.name_en,"description":jl.description or je.description,"debit":jl.debit,"credit":jl.credit,"running_balance":running[a.id],"reference_type":je.reference_type,"reference_id":je.reference_id})
    return clean({"start":start,"end":end,"rows":out})
@router.get("/reports/aging")
def aging(party_type:str,as_of:date,db: Session=Depends(get_db),user: User=Depends(require("reports.read"))): return clean(reports.aging(db,party_type,as_of))
@router.get("/reports/inventory-valuation")
def inventory_valuation(db: Session=Depends(get_db),user: User=Depends(require("reports.read"))):
    out=[]
    for b in db.scalars(select(InventoryBalance).order_by(InventoryBalance.product_id)).all():
        p=db.get(Product,b.product_id); out.append({"product_id":p.id,"sku":p.sku,"name":p.name,"quantity":b.quantity,"average_cost":b.average_cost,"total_value":b.total_value})
    return clean(out)
@router.get("/reconciliation")
def reconciliation(as_of:date,db: Session=Depends(get_db),user: User=Depends(require("reconciliation.read"))): return clean(reports.reconciliation(db,as_of))
