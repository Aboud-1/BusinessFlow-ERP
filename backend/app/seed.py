from datetime import date, datetime
from decimal import Decimal as D
import calendar
from sqlalchemy import select
from .db import SessionLocal
from .config import settings
from .models import *
from .security import hash_password
from .audit import audit
from .services.accounting import create_journal
from .services import documents as docs
from .schemas import PurchaseInvoiceIn, PurchaseLine, SalesInvoiceIn, SalesLine, PaymentIn, ExpenseIn, IncomeIn

CHART = [
 ("1000","Cash","الصندوق","asset","debit"),
 ("1010","Bank","البنك","asset","debit"),
 ("1100","Accounts Receivable","العملاء - ذمم مدينة","asset","debit"),
 ("1200","Inventory","المخزون","asset","debit"),
 ("1300","Input Tax Recoverable","ضريبة مدخلات قابلة للاسترداد","asset","debit"),
 ("1500","Fixed Assets","أصول ثابتة","asset","debit"),
 ("2000","Accounts Payable","الموردون - ذمم دائنة","liability","credit"),
 ("2100","Output Tax Payable","ضريبة مخرجات مستحقة","liability","credit"),
 ("2200","Accrued Import Costs","تكاليف استيراد مستحقة","liability","credit"),
 ("3000","Owner Capital","رأس المال","equity","credit"),
 ("3100","Retained Earnings","أرباح محتجزة","equity","credit"),
 ("3200","Opening Balance Equity","أرصدة افتتاحية","equity","credit"),
 ("4000","Sales Revenue","إيرادات المبيعات","revenue","credit"),
 ("4100","Sales Returns","مردودات المبيعات","revenue","debit"),
 ("4200","Other Income","إيرادات أخرى","revenue","credit"),
 ("5000","Cost of Goods Sold","تكلفة البضاعة المباعة","cogs","debit"),
 ("5100","Inventory Adjustment","تسويات المخزون","expense","debit"),
 ("6000","Rent Expense","مصروف الإيجار","expense","debit"),
 ("6100","Salaries Expense","مصروف الرواتب","expense","debit"),
 ("6200","Utilities Expense","مصروف الخدمات","expense","debit"),
 ("6900","Miscellaneous Expense","مصروفات متنوعة","expense","debit"),
]
MAP = {"cash":"1000","bank":"1010","ar":"1100","inventory":"1200","input_tax":"1300","ap":"2000","output_tax":"2100","retained_earnings":"3100","opening_balance":"3200","accrued_import_costs":"2200","sales":"4000","sales_returns":"4100","other_income":"4200","cogs":"5000","inventory_adjustment":"5100","expense_default":"6900"}

def seed():
    db=SessionLocal()
    try:
        if db.scalar(select(Company).limit(1)):
            print("Seed already present; skipping."); return
        today=date.today(); y=today.year
        db.add(Company(id=1,name="BusinessFlow Demo Company",base_currency=settings.base_currency,default_tax_rate=D(0),address="Demo environment",phone=""))
        admin=User(email=settings.admin_email,name="System Administrator",password_hash=hash_password(settings.admin_password),role="admin",is_active=True)
        db.add(admin); db.flush()
        fy=FiscalYear(name=str(y),start_date=date(y,1,1),end_date=date(y,12,31),status="open"); db.add(fy); db.flush()
        for m in range(1,13):
            db.add(AccountingPeriod(fiscal_year_id=fy.id,name=f"{y}-{m:02d}",start_date=date(y,m,1),end_date=date(y,m,calendar.monthrange(y,m)[1]),status="open"))
        accounts={}
        for code,en,ar,typ,nb in CHART:
            a=Account(code=code,name_en=en,name_ar=ar,type=typ,normal_balance=nb,is_postable=True,is_active=True,is_system=True)
            db.add(a); db.flush(); accounts[code]=a
        for key,code in MAP.items(): db.add(AccountMapping(key=key,account_id=accounts[code].id,description=key))
        cat=Category(name="General"); db.add(cat); db.flush()
        wh=Warehouse(code="MAIN",name="Main Warehouse",location="Demo"); db.add(wh); db.flush()
        p1=Product(sku="SKU-001",name="Product A",description="Demo product",category_id=cat.id,unit="pcs",sale_price=D("100"),purchase_cost=D("50"),tax_rate=D(0),reorder_level=D(5))
        p2=Product(sku="SKU-002",name="Product B",description="Demo product",category_id=cat.id,unit="pcs",sale_price=D("75"),purchase_cost=D("35"),tax_rate=D(0),reorder_level=D(5))
        db.add_all([p1,p2]); db.flush()
        c=Customer(code="C-001",name="Demo Customer",email="customer@example.com"); s=Supplier(code="S-001",name="Demo Supplier",email="supplier@example.com")
        db.add_all([c,s]); db.flush()
        audit(db,admin,"seed","company",1,{"message":"Initial chart, periods, masters and demo data"})
        if settings.demo_mode:
            create_journal(db,admin,today,"Opening capital",[{"key":"bank","debit":D("10000")},{"account_id":accounts["3000"].id,"credit":D("10000")}],reference_type="opening",source_module="accounting")
            pi=docs.create_purchase(db,admin,PurchaseInvoiceIn(supplier_id=s.id,warehouse_id=wh.id,invoice_date=today,lines=[PurchaseLine(product_id=p1.id,quantity=D(20),unit_price=D(50),tax_rate=D(0))]))
            docs.post_purchase(db,admin,pi.id)
            docs.create_payment(db,admin,PaymentIn(party_type="supplier",party_id=s.id,kind="payment",method="bank",payment_date=today,amount=D(1000),allocations=[]))
            si=docs.create_sales(db,admin,SalesInvoiceIn(customer_id=c.id,warehouse_id=wh.id,invoice_date=today,lines=[SalesLine(product_id=p1.id,quantity=D(5),unit_price=D(100),discount_percent=D(0),tax_rate=D(0))]))
            docs.post_sales(db,admin,si.id)
            docs.create_payment(db,admin,PaymentIn(party_type="customer",party_id=c.id,kind="receipt",method="bank",payment_date=today,amount=D(300),allocations=[]))
            e=docs.create_expense(db,admin,ExpenseIn(expense_date=today,expense_account_id=accounts["6000"].id,description="Demo rent",amount=D(150),tax_rate=D(0),paid=True,method="bank"))
            docs.post_expense(db,admin,e.id)
            i=docs.create_income(db,admin,IncomeIn(income_date=today,income_account_id=accounts["4200"].id,description="Demo other income",amount=D(50),received=True,method="bank"))
            docs.post_income(db,admin,i.id)
        db.commit(); print("Seed completed.")
    except Exception:
        db.rollback(); raise
    finally: db.close()

if __name__ == "__main__": seed()
