from decimal import Decimal
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..models import *
from .accounting import account_balance, mapped_account
D=Decimal

def sums(db, account_id, start=None, end=None):
    q=select(func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0)).join(JournalEntry).where(JournalLine.account_id==account_id,JournalEntry.status.in_(["posted","reversed"]))
    if start: q=q.where(JournalEntry.posting_date>=start)
    if end: q=q.where(JournalEntry.posting_date<=end)
    r=db.execute(q).one(); return D(r[0]),D(r[1])

def trial_balance(db,start,end,active_only=False):
    accounts=db.scalars(select(Account).order_by(Account.code)).all(); rows=[]; totals={k:D(0) for k in ["opening_debit","opening_credit","period_debit","period_credit","ending_debit","ending_credit"]}
    for a in accounts:
        od,oc=sums(db,a.id,None,date.fromordinal(start.toordinal()-1))
        pd,pc=sums(db,a.id,start,end)
        ed,ec=od+pd,oc+pc
        net=ed-ec
        opening_net=od-oc
        r={"account_id":a.id,"code":a.code,"name_en":a.name_en,"name_ar":a.name_ar,"type":a.type,"opening_debit":max(opening_net,D(0)),"opening_credit":max(-opening_net,D(0)),"period_debit":pd,"period_credit":pc,"ending_debit":max(net,D(0)),"ending_credit":max(-net,D(0))}
        if active_only and pd==0 and pc==0 and opening_net==0: continue
        rows.append(r)
        for k in totals: totals[k]+=r[k]
    return {"start":start,"end":end,"rows":rows,"totals":totals,"balanced":totals["ending_debit"]==totals["ending_credit"] and totals["period_debit"]==totals["period_credit"]}

def account_type_balance(db,typ,start,end):
    total=D(0)
    for a in db.scalars(select(Account).where(Account.type==typ)).all():
        d,c=sums(db,a.id,start,end); total += d-c if a.normal_balance=="debit" else c-d
    return total

def income_statement(db,start,end):
    sales_a=mapped_account(db,"sales"); ret_a=mapped_account(db,"sales_returns")
    sd,sc=sums(db,sales_a.id,start,end); sales=sc-sd
    rd,rc=sums(db,ret_a.id,start,end); returns=rd-rc
    net_revenue=sales-returns
    cogs=account_type_balance(db,"cogs",start,end)
    gross=net_revenue-cogs
    expenses=account_type_balance(db,"expense",start,end)
    other=D(0)
    for a in db.scalars(select(Account).where(Account.type=="revenue",Account.id.not_in([sales_a.id,ret_a.id]))).all():
        d,c=sums(db,a.id,start,end); other+=c-d
    net=gross-expenses+other
    return {"start":start,"end":end,"sales":sales,"sales_returns":returns,"net_revenue":net_revenue,"cogs":cogs,"gross_profit":gross,"operating_expenses":expenses,"other_income":other,"net_profit":net}

def balance_sheet(db,as_of):
    assets=account_type_balance(db,"asset",None,as_of)
    liabilities=account_type_balance(db,"liability",None,as_of)
    equity=account_type_balance(db,"equity",None,as_of)
    fy=db.scalar(select(FiscalYear).where(FiscalYear.start_date<=as_of,FiscalYear.end_date>=as_of))
    start=fy.start_date if fy else date(as_of.year,1,1)
    profit=income_statement(db,start,as_of)["net_profit"]
    equity+=profit
    return {"as_of":as_of,"assets":assets,"liabilities":liabilities,"equity_accounts":equity-profit,"current_year_profit":profit,"equity":equity,"balanced":assets==liabilities+equity}

def cashflow(db,start,end):
    cash_ids=[mapped_account(db,"cash").id,mapped_account(db,"bank").id]
    opening=sum((account_balance(db,i,None,date.fromordinal(start.toordinal()-1)) for i in cash_ids),D(0))
    closing=sum((account_balance(db,i,None,end) for i in cash_ids),D(0))
    operating=investing=financing=D(0)
    jes=db.scalars(select(JournalEntry).where(JournalEntry.status.in_(["posted","reversed"]),JournalEntry.posting_date>=start,JournalEntry.posting_date<=end)).all()
    for je in jes:
        cash_delta=sum((D(l.debit)-D(l.credit) for l in je.lines if l.account_id in cash_ids),D(0))
        if cash_delta==0: continue
        contra=[l for l in je.lines if l.account_id not in cash_ids]
        types={db.get(Account,l.account_id).type for l in contra}
        codes={db.get(Account,l.account_id).code for l in contra}
        if "equity" in types: financing+=cash_delta
        elif any(c.startswith("15") for c in codes): investing+=cash_delta
        else: operating+=cash_delta
    return {"start":start,"end":end,"method":"direct-classified","opening_cash":opening,"operating":operating,"investing":investing,"financing":financing,"net_change":operating+investing+financing,"closing_cash":closing,"reconciled":opening+operating+investing+financing==closing}

def party_balances(db,party_type,as_of):
    out={}
    if party_type=="customer":
        parties=db.scalars(select(Customer)).all()
        for p in parties: out[p.id]={"id":p.id,"code":p.code,"name":p.name,"operational":D(0),"gl":D(0)}
        for si in db.scalars(select(SalesInvoice).where(SalesInvoice.status=="posted",SalesInvoice.invoice_date<=as_of)).all(): out[si.customer_id]["operational"]+=D(si.total)
        for sr in db.scalars(select(SalesReturn).join(SalesInvoice).where(SalesReturn.status=="posted",SalesReturn.return_date<=as_of)).all(): out[sr.invoice_id and db.get(SalesInvoice,sr.invoice_id).customer_id]["operational"]-=D(sr.total)
        for pay in db.scalars(select(Payment).where(Payment.party_type=="customer",Payment.status=="posted",Payment.payment_date<=as_of)).all():
            out[pay.party_id]["operational"] += -D(pay.amount) if pay.kind=="receipt" else D(pay.amount)
        for inc in db.scalars(select(OtherIncome).where(OtherIncome.status=="posted",OtherIncome.received==False,OtherIncome.income_date<=as_of)).all():
            if inc.customer_id: out[inc.customer_id]["operational"]+=D(inc.amount)
        ar=mapped_account(db,"ar")
        q=select(JournalLine.customer_id,func.sum(JournalLine.debit-JournalLine.credit)).join(JournalEntry).where(JournalLine.account_id==ar.id,JournalLine.customer_id.is_not(None),JournalEntry.status.in_(["posted","reversed"]),JournalEntry.posting_date<=as_of).group_by(JournalLine.customer_id)
        for cid,bal in db.execute(q).all():
            if cid in out: out[cid]["gl"]=D(bal)
    else:
        parties=db.scalars(select(Supplier)).all()
        for p in parties: out[p.id]={"id":p.id,"code":p.code,"name":p.name,"operational":D(0),"gl":D(0)}
        for pi in db.scalars(select(PurchaseInvoice).where(PurchaseInvoice.status=="posted",PurchaseInvoice.invoice_date<=as_of)).all(): out[pi.supplier_id]["operational"]+=D(pi.total)
        for pr in db.scalars(select(PurchaseReturn).join(PurchaseInvoice).where(PurchaseReturn.status=="posted",PurchaseReturn.return_date<=as_of)).all(): out[db.get(PurchaseInvoice,pr.invoice_id).supplier_id]["operational"]-=D(pr.total)
        for pay in db.scalars(select(Payment).where(Payment.party_type=="supplier",Payment.status=="posted",Payment.payment_date<=as_of)).all():
            out[pay.party_id]["operational"] += -D(pay.amount) if pay.kind=="payment" else D(pay.amount)
        for e in db.scalars(select(Expense).where(Expense.status=="posted",Expense.paid==False,Expense.expense_date<=as_of)).all():
            if e.supplier_id: out[e.supplier_id]["operational"]+=D(e.total)
        ap=mapped_account(db,"ap")
        q=select(JournalLine.supplier_id,func.sum(JournalLine.credit-JournalLine.debit)).join(JournalEntry).where(JournalLine.account_id==ap.id,JournalLine.supplier_id.is_not(None),JournalEntry.status.in_(["posted","reversed"]),JournalEntry.posting_date<=as_of).group_by(JournalLine.supplier_id)
        for sid,bal in db.execute(q).all():
            if sid in out: out[sid]["gl"]=D(bal)
    rows=[]
    for r in out.values():
        r["difference"]=r["operational"]-r["gl"]; rows.append(r)
    return rows

def reconciliation(db,as_of):
    customers=party_balances(db,"customer",as_of); suppliers=party_balances(db,"supplier",as_of)
    inv_gl=account_balance(db,mapped_account(db,"inventory").id,None,as_of)
    inv_sub=sum((D(b.total_value) for b in db.scalars(select(InventoryBalance)).all()),D(0))
    return {"as_of":as_of,"customers":customers,"suppliers":suppliers,"customer_difference":sum((r["difference"] for r in customers),D(0)),"supplier_difference":sum((r["difference"] for r in suppliers),D(0)),"inventory_gl":inv_gl,"inventory_subledger":inv_sub,"inventory_difference":inv_sub-inv_gl,"balanced":all(r["difference"]==0 for r in customers+suppliers) and inv_sub==inv_gl}

def aging(db,party_type,as_of):
    rows=[]
    names={p.id:p.name for p in db.scalars(select(Customer if party_type=="customer" else Supplier)).all()}
    if party_type=="customer":
        for si in db.scalars(select(SalesInvoice).where(SalesInvoice.status=="posted")).all():
            open_amt=D(si.total)-D(si.paid_amount)-D(si.returned_amount)
            if open_amt<=0: continue
            due=si.due_date or si.invoice_date; days=(as_of-due).days
            bucket="current" if days<=0 else "1-30" if days<=30 else "31-60" if days<=60 else "61-90" if days<=90 else "90+"
            rows.append({"number":si.number,"party_id":si.customer_id,"party_name":names.get(si.customer_id,""),"due_date":due,"open_amount":open_amt,"days_overdue":max(days,0),"bucket":bucket})
    else:
        for pi in db.scalars(select(PurchaseInvoice).where(PurchaseInvoice.status=="posted")).all():
            open_amt=D(pi.total)-D(pi.paid_amount)-D(pi.returned_amount)
            if open_amt<=0: continue
            due=pi.due_date or pi.invoice_date; days=(as_of-due).days
            bucket="current" if days<=0 else "1-30" if days<=30 else "31-60" if days<=60 else "61-90" if days<=90 else "90+"
            rows.append({"number":pi.number,"party_id":pi.supplier_id,"party_name":names.get(pi.supplier_id,""),"due_date":due,"open_amount":open_amt,"days_overdue":max(days,0),"bucket":bucket})
    return rows


def month_ranges(end: date, months: int):
    """Last `months` calendar months ending with the month of `end` (oldest first); the last range stops at `end`."""
    out = []; y, m = end.year, end.month
    for _ in range(months):
        start = date(y, m, 1)
        nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
        out.append((start, min(end, date.fromordinal(nxt.toordinal() - 1))))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return list(reversed(out))

def trends(db, end: date, months: int = 6):
    rows = []
    for s_, e_ in month_ranges(end, months):
        inc = income_statement(db, s_, e_)
        rows.append({"month": s_.strftime("%Y-%m"), "revenue": inc["net_revenue"], "cogs": inc["cogs"], "gross_profit": inc["gross_profit"],
                     "expenses": inc["operating_expenses"], "net_profit": inc["net_profit"]})
    return rows

def expense_breakdown(db, start: date, end: date, top: int = 6):
    items = []
    for a in db.scalars(select(Account).where(Account.type == "expense")).all():
        d, c = sums(db, a.id, start, end); bal = d - c if a.normal_balance == "debit" else c - d
        if bal > 0: items.append({"code": a.code, "name_en": a.name_en, "name_ar": a.name_ar, "amount": bal})
    items.sort(key=lambda r: r["amount"], reverse=True)
    head, tail = items[:top], items[top:]
    if tail: head.append({"code": "", "name_en": "Other", "name_ar": "أخرى", "amount": sum((r["amount"] for r in tail), D(0))})
    return head

def top_products(db, start: date, end: date, limit: int = 5):
    q = (select(SalesInvoiceLine.product_id, func.max(SalesInvoiceLine.product_name_snapshot), func.sum(SalesInvoiceLine.net_amount), func.sum(SalesInvoiceLine.quantity))
         .join(SalesInvoice, SalesInvoice.id == SalesInvoiceLine.invoice_id)
         .where(SalesInvoice.status == "posted", SalesInvoice.invoice_date >= start, SalesInvoice.invoice_date <= end)
         .group_by(SalesInvoiceLine.product_id).order_by(func.sum(SalesInvoiceLine.net_amount).desc()).limit(limit))
    return [{"product_id": pid, "name": name, "revenue": D(rev), "quantity": D(qt)} for pid, name, rev, qt in db.execute(q).all()]
