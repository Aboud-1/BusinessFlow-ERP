from decimal import Decimal
from datetime import datetime, date, timedelta
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..models import *
from .accounting import money, qty, cost, create_journal, reverse_journal, mapped_account, period_for
from . import inventory as inv

D = Decimal

def lock(db, model, id):
    obj = db.scalar(select(model).where(model.id==id).with_for_update())
    if not obj: raise HTTPException(404, f"{model.__tablename__} not found")
    return obj

def line_calc(quantity, price, discount, tax):
    q = qty(quantity); p = D(str(price)); disc = D(str(discount)); tr = D(str(tax))
    gross = q*p
    discount_amount = money(gross*disc/D(100))
    net = money(gross-discount_amount)
    tax_amount = money(net*tr/D(100))
    return q, net, tax_amount, money(net+tax_amount), discount_amount

def create_sales(db: Session, user: User, data) -> SalesInvoice:
    c = db.get(Customer, data.customer_id); w = db.get(Warehouse, data.warehouse_id)
    if not c or not c.is_active: raise HTTPException(409, "Customer invalid")
    if not w or not w.is_active: raise HTTPException(409, "Warehouse invalid")
    period_for(db, data.invoice_date, require_open=False)
    from .accounting import next_number
    due = data.due_date or (data.invoice_date + timedelta(days=c.payment_terms_days) if c.payment_terms_days else None)
    si = SalesInvoice(number=next_number(db,"INV"), customer_id=c.id, warehouse_id=w.id, invoice_date=data.invoice_date, due_date=due, note=data.note, created_by=user.id)
    db.add(si); db.flush()
    sub=tax=disc=D(0)
    for l in data.lines:
        p = db.get(Product, l.product_id)
        if not p or not p.is_active: raise HTTPException(409, "Product invalid")
        q, net, ta, total, da = line_calc(l.quantity,l.unit_price,l.discount_percent,l.tax_rate)
        db.add(SalesInvoiceLine(invoice_id=si.id, product_id=p.id, product_name_snapshot=p.name, unit_snapshot=p.unit, quantity=q, unit_price=money(l.unit_price), discount_percent=l.discount_percent, tax_rate=l.tax_rate, net_amount=net, tax_amount=ta, total_amount=total))
        sub+=net; tax+=ta; disc+=da
    si.subtotal=sub; si.tax_total=tax; si.discount_total=disc; si.total=money(sub+tax)
    db.flush(); return si

def post_sales(db: Session, user: User, invoice_id: int) -> SalesInvoice:
    si = lock(db, SalesInvoice, invoice_id)
    if si.status != "draft": raise HTTPException(409, "Invoice already posted or cancelled")
    period_for(db, si.invoice_date)
    cust = db.get(Customer, si.customer_id)
    if cust and D(cust.credit_limit or 0) > 0:
        outstanding = D(db.scalar(select(func.coalesce(func.sum(SalesInvoice.total - SalesInvoice.paid_amount - SalesInvoice.returned_amount), 0)).where(SalesInvoice.customer_id == si.customer_id, SalesInvoice.status == "posted")) or 0)
        if outstanding + D(si.total) > D(cust.credit_limit): raise HTTPException(409, f"Credit limit exceeded (limit {cust.credit_limit}, outstanding {outstanding}, this invoice {si.total})")
    cogs = D(0)
    for l in si.lines:
        b = inv.balance(db,l.product_id,lock=True)
        if D(b.quantity) < D(l.quantity): raise HTTPException(409, f"Insufficient stock for product {l.product_id}")
        uc = D(b.average_cost)
        lc = money(D(l.quantity)*uc)
        if D(b.quantity)==D(l.quantity): lc = D(b.total_value)
        l.unit_cost_snapshot=uc; l.cogs_amount=lc; cogs+=lc
    ar = create_journal(db,user,si.invoice_date,f"Sales invoice {si.number}",[
        {"key":"ar","debit":si.total,"customer_id":si.customer_id},
        {"key":"sales","credit":si.subtotal},
        *([{"key":"output_tax","credit":si.tax_total}] if si.tax_total>0 else [])
    ],reference_type="sales_invoice",reference_id=si.id,source_module="sales")
    cj = None
    if cogs>0:
        cj = create_journal(db,user,si.invoice_date,f"COGS for {si.number}",[{"key":"cogs","debit":cogs},{"key":"inventory","credit":cogs}],reference_type="sales_invoice",reference_id=si.id,source_module="sales")
    for l in si.lines:
        inv.stock_out(db,user,l.product_id,si.warehouse_id,l.quantity,"sales_invoice",si.id,cj.id if cj else ar.id,si.number)
    si.journal_entry_id=ar.id; si.cogs_journal_entry_id=cj.id if cj else None; si.cogs_total=cogs; si.status="posted"; si.posted_at=datetime.utcnow()
    db.flush(); return si

def base_currency(db) -> str:
    c = db.get(Company, 1)
    return (c.base_currency if c else "USD").upper()

def line_stock_cost(l) -> Decimal:
    """Per-unit inventory cost of a purchase line = goods price + allocated landed cost."""
    if D(l.landed_cost or 0) > 0: return cost((D(l.net_amount) + D(l.landed_cost)) / D(l.quantity))
    return D(l.unit_price)

def create_purchase(db: Session, user: User, data) -> PurchaseInvoice:
    s = db.get(Supplier,data.supplier_id); w = db.get(Warehouse,data.warehouse_id)
    if not s or not s.is_active: raise HTTPException(409, "Supplier invalid")
    if not w or not w.is_active: raise HTTPException(409, "Warehouse invalid")
    base = base_currency(db); cur = (data.currency or base).upper()
    rate = D(1) if cur == base else D(str(data.exchange_rate))
    sin = (data.supplier_invoice_no or "").strip()
    if sin and db.scalar(select(PurchaseInvoice.id).where(PurchaseInvoice.supplier_id==s.id, PurchaseInvoice.supplier_invoice_no==sin, PurchaseInvoice.status!="cancelled")):
        raise HTTPException(409, "Supplier invoice number already recorded for this supplier")
    period_for(db,data.invoice_date,require_open=False)
    from .accounting import next_number
    due = data.due_date or (data.invoice_date + timedelta(days=s.payment_terms_days) if s.payment_terms_days else None)
    info = data.import_info
    pi = PurchaseInvoice(number=next_number(db,"BILL"), supplier_id=s.id, warehouse_id=w.id, invoice_date=data.invoice_date, due_date=due, note=data.note, created_by=user.id,
                         currency=cur, exchange_rate=rate, supplier_invoice_no=sin, is_import=bool(info),
                         import_number=next_number(db,"IMP") if info else None)
    if info:
        for k in ("origin_country","shipping_country","loading_port","discharge_port","shipping_company","bill_of_lading","container_no","customs_declaration_no","shipping_date","arrival_date"): setattr(pi,k,getattr(info,k))
    db.add(pi); db.flush()
    sub=tax=fsub=D(0); made=[]
    for l in data.lines:
        p = db.get(Product,l.product_id)
        if not p or not p.is_active: raise HTTPException(409, "Product invalid")
        base_price = cost(D(str(l.unit_price)) * rate)
        q, net, ta, total, _ = line_calc(l.quantity,base_price,0,l.tax_rate)
        ln = PurchaseInvoiceLine(invoice_id=pi.id, product_id=p.id, product_name_snapshot=p.name, unit_snapshot=p.unit, quantity=q, unit_price=base_price, foreign_unit_price=(l.unit_price if cur != base else None), tax_rate=l.tax_rate, net_amount=net, tax_amount=ta, total_amount=total)
        db.add(ln); made.append(ln); sub+=net; tax+=ta; fsub+=money(q*D(str(l.unit_price)))
    # landed costs: converted to company currency and allocated to lines by value (quantity if all goods are free)
    landed = D(0)
    for c in data.costs:
        amt = money(c.amount) if c.in_base_currency else money(D(str(c.amount)) * rate)
        db.add(PurchaseInvoiceCost(invoice_id=pi.id, cost_type=c.cost_type, description=c.description, amount_original=money(c.amount), in_base_currency=c.in_base_currency, amount_base=amt, paid_from=c.paid_from))
        landed += amt
    if landed > 0:
        weights = [D(l.net_amount) for l in made]
        if sum(weights, D(0)) == 0: weights = [D(l.quantity) for l in made]
        wsum = sum(weights, D(0)); left = landed
        for i, (l, wt) in enumerate(zip(made, weights)):
            share = left if i == len(made)-1 else money(landed*wt/wsum)
            l.landed_cost = share; left -= share
    pi.subtotal=sub; pi.tax_total=tax; pi.total=money(sub+tax); pi.foreign_subtotal=fsub; pi.landed_cost_total=landed
    db.flush(); return pi

def post_purchase(db: Session, user: User, invoice_id: int) -> PurchaseInvoice:
    pi = lock(db,PurchaseInvoice,invoice_id)
    if pi.status != "draft": raise HTTPException(409, "Invoice already posted or cancelled")
    period_for(db,pi.invoice_date)
    landed = D(pi.landed_cost_total or 0)
    by_key = {}
    for c in pi.costs:
        key = {"cash":"cash","bank":"bank","accrued":"accrued_import_costs"}[c.paid_from]
        by_key[key] = by_key.get(key, D(0)) + D(c.amount_base)
    je = create_journal(db,user,pi.invoice_date,f"Purchase invoice {pi.number}",[
        {"key":"inventory","debit":D(pi.subtotal)+landed},
        *([{"key":"input_tax","debit":pi.tax_total}] if pi.tax_total>0 else []),
        {"key":"ap","credit":pi.total,"supplier_id":pi.supplier_id},
        *[{"key":k,"credit":v} for k,v in by_key.items() if v>0]
    ],reference_type="purchase_invoice",reference_id=pi.id,source_module="purchases")
    for l in pi.lines:
        inv.stock_in(db,user,l.product_id,pi.warehouse_id,l.quantity,line_stock_cost(l),"purchase_invoice",pi.id,je.id,pi.number)
    pi.journal_entry_id=je.id; pi.status="posted"; pi.posted_at=datetime.utcnow(); db.flush(); return pi

def cancel_sales(db,user,invoice_id,reversal_date,reason):
    si=lock(db,SalesInvoice,invoice_id)
    if si.status!="posted": raise HTTPException(409,"Only posted invoices can be cancelled")
    if si.paid_amount>0 or si.returned_amount>0: raise HTTPException(409,"Invoice has payments or returns; use credit/return workflow")
    period_for(db,reversal_date)
    reverse_journal(db,db.get(JournalEntry,si.journal_entry_id),user,reversal_date,reason)
    if si.cogs_journal_entry_id: reverse_journal(db,db.get(JournalEntry,si.cogs_journal_entry_id),user,reversal_date,reason)
    for l in si.lines:
        inv.stock_in(db,user,l.product_id,si.warehouse_id,l.quantity,l.unit_cost_snapshot,"sales_cancel",si.id,si.journal_entry_id,reason)
    si.status="cancelled"; db.flush(); return si

def cancel_purchase(db,user,invoice_id,reversal_date,reason):
    pi=lock(db,PurchaseInvoice,invoice_id)
    if pi.status!="posted": raise HTTPException(409,"Only posted invoices can be cancelled")
    if pi.paid_amount>0 or pi.returned_amount>0: raise HTTPException(409,"Invoice has payments or returns")
    period_for(db,reversal_date)
    reverse_journal(db,db.get(JournalEntry,pi.journal_entry_id),user,reversal_date,reason)
    for l in pi.lines:
        inv.stock_out(db,user,l.product_id,pi.warehouse_id,l.quantity,"purchase_cancel",pi.id,pi.journal_entry_id,reason,unit_cost_override=line_stock_cost(l))
    pi.status="cancelled"; db.flush(); return pi

def create_sales_return(db,user,data):
    si=db.get(SalesInvoice,data.invoice_id)
    if not si or si.status!="posted": raise HTTPException(409,"Original sales invoice must be posted")
    period_for(db,data.return_date,require_open=False)
    from .accounting import next_number
    sr=SalesReturn(number=next_number(db,"SR"),invoice_id=si.id,return_date=data.return_date,reason=data.reason,created_by=user.id)
    db.add(sr); db.flush(); sub=tax=cogs=D(0)
    for l in data.lines:
        ol=db.get(SalesInvoiceLine,l.invoice_line_id)
        if not ol or ol.invoice_id!=si.id: raise HTTPException(400,"Return line does not belong to invoice")
        q=qty(l.quantity)
        if q<=0 or D(ol.returned_quantity)+q>D(ol.quantity): raise HTTPException(409,"Return exceeds remaining quantity")
        net=money(D(ol.net_amount)*q/D(ol.quantity)); ta=money(D(ol.tax_amount)*q/D(ol.quantity)); total=money(net+ta); cg=money(D(ol.cogs_amount)*q/D(ol.quantity)) if l.restock else D(0)
        db.add(SalesReturnLine(return_id=sr.id,invoice_line_id=ol.id,product_id=ol.product_id,product_name_snapshot=ol.product_name_snapshot,unit_snapshot=ol.unit_snapshot,quantity=q,unit_price=ol.unit_price,tax_rate=ol.tax_rate,net_amount=net,tax_amount=ta,total_amount=total,cogs_amount=cg,restock=l.restock))
        sub+=net; tax+=ta; cogs+=cg
    sr.subtotal=sub; sr.tax_total=tax; sr.total=money(sub+tax); sr.cogs_total=cogs; db.flush(); return sr

def post_sales_return(db,user,return_id):
    sr=lock(db,SalesReturn,return_id)
    if sr.status!="draft": raise HTTPException(409,"Return already posted")
    si=db.get(SalesInvoice,sr.invoice_id); period_for(db,sr.return_date)
    je=create_journal(db,user,sr.return_date,f"Sales return {sr.number}",[
        {"key":"sales_returns","debit":sr.subtotal},
        *([{"key":"output_tax","debit":sr.tax_total}] if sr.tax_total>0 else []),
        {"key":"ar","credit":sr.total,"customer_id":si.customer_id}
    ],reference_type="sales_return",reference_id=sr.id,source_module="sales")
    cj=None
    if sr.cogs_total>0:
        cj=create_journal(db,user,sr.return_date,f"Restock {sr.number}",[{"key":"inventory","debit":sr.cogs_total},{"key":"cogs","credit":sr.cogs_total}],reference_type="sales_return",reference_id=sr.id,source_module="sales")
    for l in sr.lines:
        ol=db.get(SalesInvoiceLine,l.invoice_line_id)
        if l.restock:
            inv.stock_in(db,user,l.product_id,si.warehouse_id,l.quantity,ol.unit_cost_snapshot,"sales_return",sr.id,cj.id if cj else je.id,sr.number)
        ol.returned_quantity=D(ol.returned_quantity)+D(l.quantity)
    si.returned_amount=D(si.returned_amount)+D(sr.total)
    sr.journal_entry_id=je.id; sr.status="posted"; db.flush(); return sr

def create_purchase_return(db,user,data):
    pi=db.get(PurchaseInvoice,data.invoice_id)
    if not pi or pi.status!="posted": raise HTTPException(409,"Original purchase invoice must be posted")
    period_for(db,data.return_date,require_open=False)
    from .accounting import next_number
    pr=PurchaseReturn(number=next_number(db,"PR"),invoice_id=pi.id,return_date=data.return_date,reason=data.reason,created_by=user.id)
    db.add(pr); db.flush(); sub=tax=D(0)
    for l in data.lines:
        ol=db.get(PurchaseInvoiceLine,l.invoice_line_id)
        if not ol or ol.invoice_id!=pi.id: raise HTTPException(400,"Return line does not belong to invoice")
        q=qty(l.quantity)
        if q<=0 or D(ol.returned_quantity)+q>D(ol.quantity): raise HTTPException(409,"Return exceeds remaining quantity")
        net=money(D(ol.net_amount)*q/D(ol.quantity)); ta=money(D(ol.tax_amount)*q/D(ol.quantity)); total=money(net+ta)
        db.add(PurchaseReturnLine(return_id=pr.id,invoice_line_id=ol.id,product_id=ol.product_id,product_name_snapshot=ol.product_name_snapshot,unit_snapshot=ol.unit_snapshot,quantity=q,unit_price=ol.unit_price,tax_rate=ol.tax_rate,net_amount=net,tax_amount=ta,total_amount=total))
        sub+=net; tax+=ta
    pr.subtotal=sub; pr.tax_total=tax; pr.total=money(sub+tax); db.flush(); return pr

def post_purchase_return(db,user,return_id):
    pr=lock(db,PurchaseReturn,return_id)
    if pr.status!="draft": raise HTTPException(409,"Return already posted")
    pi=db.get(PurchaseInvoice,pr.invoice_id); period_for(db,pr.return_date)
    shares={}; extra=D(0)
    for l in pr.lines:
        ol=db.get(PurchaseInvoiceLine,l.invoice_line_id)
        sh=money(D(ol.landed_cost or 0)*D(l.quantity)/D(ol.quantity)) if D(ol.landed_cost or 0)>0 else D(0)
        shares[l.id]=sh; extra+=sh
    je=create_journal(db,user,pr.return_date,f"Purchase return {pr.number}",[
        {"key":"ap","debit":pr.total,"supplier_id":pi.supplier_id},
        *([{"key":"inventory_adjustment","debit":extra}] if extra>0 else []),
        {"key":"inventory","credit":D(pr.subtotal)+extra},
        *([{"key":"input_tax","credit":pr.tax_total}] if pr.tax_total>0 else [])
    ],reference_type="purchase_return",reference_id=pr.id,source_module="purchases")
    for l in pr.lines:
        ol=db.get(PurchaseInvoiceLine,l.invoice_line_id)
        unit=cost((D(l.net_amount)+shares[l.id])/D(l.quantity)) if shares[l.id]>0 else D(l.unit_price)
        inv.stock_out(db,user,l.product_id,pi.warehouse_id,l.quantity,"purchase_return",pr.id,je.id,pr.number,unit_cost_override=unit)
        ol.returned_quantity=D(ol.returned_quantity)+D(l.quantity)
    pi.returned_amount=D(pi.returned_amount)+D(pr.total)
    pr.journal_entry_id=je.id; pr.status="posted"; db.flush(); return pr

def party_exists(db, party_type, party_id):
    obj = db.get(Customer,party_id) if party_type=="customer" else db.get(Supplier,party_id)
    if not obj or not obj.is_active: raise HTTPException(409,"Party invalid")
    return obj

def open_amount(db, target_type, target_id, party_type, party_id):
    if target_type=="sales_invoice":
        o=lock(db,SalesInvoice,target_id)
        if not o or o.status!="posted" or o.customer_id!=party_id or party_type!="customer": raise HTTPException(400,"Invalid allocation target")
        return D(o.total)-D(o.paid_amount)-D(o.returned_amount), o
    if target_type=="purchase_invoice":
        o=lock(db,PurchaseInvoice,target_id)
        if not o or o.status!="posted" or o.supplier_id!=party_id or party_type!="supplier": raise HTTPException(400,"Invalid allocation target")
        return D(o.total)-D(o.paid_amount)-D(o.returned_amount), o
    if target_type=="expense":
        o=lock(db,Expense,target_id)
        if not o or o.status!="posted" or o.paid or o.supplier_id!=party_id or party_type!="supplier": raise HTTPException(400,"Invalid allocation target")
        return D(o.total)-D(o.paid_amount), o
    raise HTTPException(400,"Invalid target type")

def create_payment(db,user,data):
    party_exists(db,data.party_type,data.party_id)
    period_for(db,data.payment_date)
    if data.party_type=="customer" and data.kind not in ("receipt","customer_refund"): raise HTTPException(400,"Invalid payment kind")
    if data.party_type=="supplier" and data.kind not in ("payment","supplier_refund"): raise HTTPException(400,"Invalid payment kind")
    if data.kind in ("customer_refund","supplier_refund") and data.allocations: raise HTTPException(400,"Refunds cannot have allocations")
    from .accounting import next_number
    pay=Payment(number=next_number(db,"PAY"),party_type=data.party_type,party_id=data.party_id,kind=data.kind,method=data.method,payment_date=data.payment_date,amount=money(data.amount),note=data.note,created_by=user.id,status="posted")
    db.add(pay); db.flush(); allocated=D(0)
    for a in data.allocations:
        amt=money(a.amount)
        open_amt, obj = open_amount(db,a.target_type,a.target_id,data.party_type,data.party_id)
        if amt>open_amt: raise HTTPException(409,"Allocation exceeds open amount")
        db.add(PaymentAllocation(payment_id=pay.id,target_type=a.target_type,target_id=a.target_id,amount=amt))
        obj.paid_amount=D(obj.paid_amount)+amt; allocated+=amt
    if allocated>pay.amount: raise HTTPException(409,"Allocations exceed payment amount")
    pay.allocated_amount=allocated
    cash_key=data.method
    if data.kind=="receipt": lines=[{"key":cash_key,"debit":pay.amount},{"key":"ar","credit":pay.amount,"customer_id":pay.party_id}]
    elif data.kind=="customer_refund": lines=[{"key":"ar","debit":pay.amount,"customer_id":pay.party_id},{"key":cash_key,"credit":pay.amount}]
    elif data.kind=="payment": lines=[{"key":"ap","debit":pay.amount,"supplier_id":pay.party_id},{"key":cash_key,"credit":pay.amount}]
    else: lines=[{"key":cash_key,"debit":pay.amount},{"key":"ap","credit":pay.amount,"supplier_id":pay.party_id}]
    je=create_journal(db,user,data.payment_date,f"Payment {pay.number}",lines,reference_type="payment",reference_id=pay.id,source_module="payments")
    pay.journal_entry_id=je.id; db.flush(); return pay

def reverse_payment(db,user,payment_id,reversal_date,reason):
    pay=lock(db,Payment,payment_id)
    if pay.status!="posted": raise HTTPException(409,"Payment already reversed")
    period_for(db,reversal_date)
    reverse_journal(db,db.get(JournalEntry,pay.journal_entry_id),user,reversal_date,reason)
    for a in pay.allocations:
        _,obj=open_amount(db,a.target_type,a.target_id,pay.party_type,pay.party_id)
        obj.paid_amount=D(obj.paid_amount)-D(a.amount)
    pay.status="reversed"; db.flush(); return pay

def create_expense(db,user,data):
    a=db.get(Account,data.expense_account_id)
    if not a or a.type!="expense" or not a.is_postable or not a.is_active: raise HTTPException(400,"Expense account invalid")
    if not data.paid and not data.supplier_id: raise HTTPException(400,"Accrued expense requires supplier")
    if data.supplier_id: party_exists(db,"supplier",data.supplier_id)
    period_for(db,data.expense_date,require_open=False)
    from .accounting import next_number
    tax=money(D(data.amount)*D(data.tax_rate)/D(100)); total=money(D(data.amount)+tax)
    e=Expense(number=next_number(db,"EXP"),expense_date=data.expense_date,expense_account_id=a.id,supplier_id=data.supplier_id,description=data.description,amount=money(data.amount),tax_rate=data.tax_rate,tax_amount=tax,total=total,paid=data.paid,method=data.method,paid_amount=total if data.paid else D(0),created_by=user.id)
    db.add(e); db.flush(); return e

def post_expense(db,user,expense_id):
    e=lock(db,Expense,expense_id)
    if e.status!="draft": raise HTTPException(409,"Expense already posted")
    period_for(db,e.expense_date)
    lines=[{"account_id":e.expense_account_id,"debit":e.amount}]
    if e.tax_amount>0: lines.append({"key":"input_tax","debit":e.tax_amount})
    if e.paid: lines.append({"key":e.method,"credit":e.total})
    else: lines.append({"key":"ap","credit":e.total,"supplier_id":e.supplier_id})
    je=create_journal(db,user,e.expense_date,f"Expense {e.number}: {e.description}",lines,reference_type="expense",reference_id=e.id,source_module="expenses")
    e.journal_entry_id=je.id; e.status="posted"; db.flush(); return e

def reverse_expense(db,user,expense_id,reversal_date,reason):
    e=lock(db,Expense,expense_id)
    if e.status!="posted": raise HTTPException(409,"Expense not posted")
    if not e.paid and e.paid_amount>0: raise HTTPException(409,"Expense has settlements")
    reverse_journal(db,db.get(JournalEntry,e.journal_entry_id),user,reversal_date,reason)
    e.status="reversed"; db.flush(); return e

def create_income(db,user,data):
    a=db.get(Account,data.income_account_id)
    if not a or a.type!="revenue" or not a.is_postable or not a.is_active: raise HTTPException(400,"Income account invalid")
    if not data.received and not data.customer_id: raise HTTPException(400,"Accrued income requires customer")
    if data.customer_id: party_exists(db,"customer",data.customer_id)
    period_for(db,data.income_date,require_open=False)
    from .accounting import next_number
    i=OtherIncome(number=next_number(db,"INC"),income_date=data.income_date,income_account_id=a.id,customer_id=data.customer_id,description=data.description,amount=money(data.amount),received=data.received,method=data.method,created_by=user.id)
    db.add(i); db.flush(); return i

def post_income(db,user,income_id):
    i=lock(db,OtherIncome,income_id)
    if i.status!="draft": raise HTTPException(409,"Income already posted")
    period_for(db,i.income_date)
    debit={"key":i.method,"debit":i.amount} if i.received else {"key":"ar","debit":i.amount,"customer_id":i.customer_id}
    je=create_journal(db,user,i.income_date,f"Other income {i.number}: {i.description}",[debit,{"account_id":i.income_account_id,"credit":i.amount}],reference_type="other_income",reference_id=i.id,source_module="income")
    i.journal_entry_id=je.id; i.status="posted"; db.flush(); return i

def reverse_income(db,user,income_id,reversal_date,reason):
    i=lock(db,OtherIncome,income_id)
    if i.status!="posted": raise HTTPException(409,"Income not posted")
    reverse_journal(db,db.get(JournalEntry,i.journal_entry_id),user,reversal_date,reason)
    i.status="reversed"; db.flush(); return i

def opening_stock(db, user, data):
    """Opening inventory document: Dr Inventory / Cr Opening Balance Equity. Only for items with no stock history in the warehouse,
    so inventory can never be created twice (opening document + purchase invoice)."""
    w = db.get(Warehouse, data.warehouse_id)
    if not w or not w.is_active: raise HTTPException(409, "Warehouse invalid")
    period_for(db, data.entry_date)
    ids = [l.product_id for l in data.lines]
    if len(ids) != len(set(ids)): raise HTTPException(400, "Duplicate product in opening lines")
    from .accounting import next_number
    ref = (data.reference or "").strip() or next_number(db, "OPEN")
    total = D(0); items = []
    for l in data.lines:
        p = db.get(Product, l.product_id)
        if not p or not p.is_active: raise HTTPException(409, "Product invalid")
        if db.scalar(select(StockMovement.id).where(StockMovement.product_id == p.id, StockMovement.warehouse_id == w.id).limit(1)):
            raise HTTPException(409, f"Product {p.sku} already has stock history in this warehouse; use an adjustment instead")
        q = qty(l.quantity); uc = cost(l.unit_cost); total += money(q*uc); items.append((p, q, uc))
    if total <= 0: raise HTTPException(400, "Opening value must be positive")
    je = create_journal(db, user, data.entry_date, f"Opening stock {ref}", [{"key":"inventory","debit":total},{"key":"opening_balance","credit":total}], reference_type="opening_stock", source_module="inventory")
    for p, q, uc in items: inv.stock_in(db, user, p.id, w.id, q, uc, "opening_stock", je.id, je.id, ref)
    db.flush(); return {"reference": ref, "journal_entry_id": je.id, "total": str(total), "lines": len(items)}
