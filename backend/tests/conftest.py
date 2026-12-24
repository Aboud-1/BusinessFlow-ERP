import os, subprocess, sys
from datetime import date, datetime
from decimal import Decimal as D
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.config import settings
from app.db import Base, get_db
from app.main import app
from app.models import *
from app.security import hash_password
from app.seed import CHART, MAP
from app.routers.auth import _attempts

OWNER_URL=settings.test_database_url
from sqlalchemy.engine import make_url
# Safety guard: the fixtures below DROP SCHEMA public CASCADE. Never run against a non-test database.
_test_db=make_url(OWNER_URL).database or ""
assert _test_db.endswith("_test") and _test_db!=(make_url(settings.database_url).database or ""), \
    f"TEST_DATABASE_URL must point to a dedicated database whose name ends with '_test' (got {_test_db!r})"
APP_URL=str(make_url(OWNER_URL).set(username='bf_app', password=make_url(settings.database_url).password))
owner_engine=create_engine(OWNER_URL,future=True)
app_engine=create_engine(APP_URL,future=True)
TestSession=sessionmaker(bind=app_engine,future=True)
OwnerSession=sessionmaker(bind=owner_engine,future=True)

def run_migrations():
    env=os.environ.copy(); env['MIGRATION_DATABASE_URL']=OWNER_URL
    subprocess.run([sys.executable,'-m','alembic','upgrade','head'],env=env,check=True,capture_output=True)

@pytest.fixture(scope='session',autouse=True)
def setup_db():
    with owner_engine.begin() as c:
        c.execute(text('DROP SCHEMA IF EXISTS public CASCADE')); c.execute(text('CREATE SCHEMA public'))
    run_migrations(); yield
    owner_engine.dispose(); app_engine.dispose()

@pytest.fixture()
def db():
    with owner_engine.begin() as c:
        c.execute(text("TRUNCATE TABLE payment_allocations, payments, sales_return_lines, sales_returns, purchase_return_lines, purchase_returns, stock_movements, journal_lines, journal_entries, sales_invoice_lines, sales_invoices, purchase_invoice_lines, purchase_invoices, expenses, other_income, inventory_balances, warehouse_stocks, account_mappings, accounting_periods, fiscal_years, accounts, products, categories, warehouses, customers, suppliers, refresh_sessions, audit_logs, idempotency_records, users, companies RESTART IDENTITY CASCADE"))
        c.execute(text('ALTER SEQUENCE document_number_seq RESTART WITH 1'))
    s=TestSession(); today=date.today(); y=today.year
    s.add(Company(id=1,name='Test Co',base_currency='USD',default_tax_rate=D(0)))
    admin=User(email='admin@example.com',name='Admin',password_hash=hash_password('AdminPass123!'),role='admin'); s.add(admin); s.flush()
    fy=FiscalYear(name=str(y),start_date=date(y,1,1),end_date=date(y,12,31),status='open'); s.add(fy); s.flush()
    import calendar
    for m in range(1,13): s.add(AccountingPeriod(fiscal_year_id=fy.id,name=f'{y}-{m:02d}',start_date=date(y,m,1),end_date=date(y,m,calendar.monthrange(y,m)[1]),status='open'))
    acc={}
    for code,en,ar,typ,nb in CHART:
        a=Account(code=code,name_en=en,name_ar=ar,type=typ,normal_balance=nb,is_postable=True,is_active=True,is_system=True); s.add(a); s.flush(); acc[code]=a
    for k,code in MAP.items(): s.add(AccountMapping(key=k,account_id=acc[code].id))
    w1=Warehouse(code='W1',name='Main'); w2=Warehouse(code='W2',name='Second'); s.add_all([w1,w2]); s.flush()
    p=Product(sku='P1',name='Product 1',unit='pcs',sale_price=D(100),purchase_cost=D(50),tax_rate=D(0),reorder_level=D(0)); s.add(p); s.flush(); s.add(InventoryBalance(product_id=p.id,quantity=0,total_value=0,average_cost=0))
    c=Customer(code='C1',name='Customer'); sup=Supplier(code='S1',name='Supplier'); s.add_all([c,sup]); s.flush()
    ids={'admin':admin.id,'product':p.id,'warehouse':w1.id,'warehouse2':w2.id,'customer':c.id,'supplier':sup.id,'accounts':{k:a.id for k,a in acc.items()},'period':s.scalar(__import__('sqlalchemy').select(AccountingPeriod.id).where(AccountingPeriod.start_date<=today,AccountingPeriod.end_date>=today))}
    s.commit(); s.close()
    def override():
        d=TestSession()
        try: yield d
        finally: d.close()
    app.dependency_overrides[get_db]=override
    _attempts.clear()
    yield ids
    app.dependency_overrides.clear()

@pytest.fixture()
def client(db):
    with TestClient(app) as c: yield c

@pytest.fixture()
def auth(client):
    r=client.post('/api/v1/auth/login',json={'email':'admin@example.com','password':'AdminPass123!'})
    assert r.status_code==200, r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}

def today(): return date.today().isoformat()
