from decimal import Decimal as D
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import text
from app.services.documents import line_calc
from app.services.accounting import money
from tests.conftest import app_engine, today
import uuid

def test_money_and_line_calc():
    assert money(D('1.005'))==D('1.01')
    q,net,tax,total,disc=line_calc(D(3),D('100'),D(10),D(15))
    assert net==D('270.00') and tax==D('40.50') and total==D('310.50') and disc==D('30.00')

def test_auth_and_refresh_reuse(client):
    r=client.post('/api/v1/auth/login',json={'email':'admin@example.com','password':'AdminPass123!'})
    assert r.status_code==200
    old=client.cookies.get('bf_refresh')
    r2=client.post('/api/v1/auth/refresh',headers={'X-Requested-With':'XMLHttpRequest'})
    assert r2.status_code==200
    client.cookies.set('bf_refresh',old)
    r3=client.post('/api/v1/auth/refresh',headers={'X-Requested-With':'XMLHttpRequest'})
    assert r3.status_code==401

def test_rbac(client,auth,db):
    client.post('/api/v1/users',json={'email':'sales@example.com','name':'Sales','password':'SalesPass123!','role':'sales'},headers=auth)
    r=client.post('/api/v1/auth/login',json={'email':'sales@example.com','password':'SalesPass123!'})
    h={'Authorization':'Bearer '+r.json()['access_token']}
    assert client.get('/api/v1/accounting/accounts',headers=h).status_code==403
    assert client.get('/api/v1/sales/invoices',headers=h).status_code==200

def post_purchase(client,auth,db,qty=10,price=50,tax=0):
    r=client.post('/api/v1/purchases/invoices',json={'supplier_id':db['supplier'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':qty,'unit_price':price,'tax_rate':tax}]},headers=auth)
    assert r.status_code==201, r.text
    pid=r.json()['id']
    p=client.post(f'/api/v1/purchases/invoices/{pid}/post',headers=auth); assert p.status_code==200,p.text
    return pid

def post_sale(client,auth,db,qty=4,price=100,tax=15):
    r=client.post('/api/v1/sales/invoices',json={'customer_id':db['customer'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':qty,'unit_price':price,'discount_percent':0,'tax_rate':tax}]},headers=auth)
    assert r.status_code==201,r.text
    sid=r.json()['id']
    p=client.post(f'/api/v1/sales/invoices/{sid}/post',headers=auth); assert p.status_code==200,p.text
    return sid

def test_full_cycle_numeric(client,auth,db):
    client.post('/api/v1/accounting/journals',json={'entry_date':today(),'description':'Opening','post':True,'lines':[{'account_id':db['accounts']['1010'],'debit':10000,'credit':0},{'account_id':db['accounts']['3000'],'debit':0,'credit':10000}]},headers=auth)
    post_purchase(client,auth,db,10,50,0)
    client.post('/api/v1/payments',json={'party_type':'supplier','party_id':db['supplier'],'kind':'payment','method':'bank','payment_date':today(),'amount':500,'allocations':[]},headers=auth)
    sid=post_sale(client,auth,db,4,100,15)
    client.post('/api/v1/payments',json={'party_type':'customer','party_id':db['customer'],'kind':'receipt','method':'bank','payment_date':today(),'amount':460,'allocations':[]},headers=auth)
    inv=client.get(f'/api/v1/sales/invoices/{sid}',headers=auth).json()
    rr=client.post('/api/v1/sales/returns',json={'invoice_id':sid,'return_date':today(),'reason':'return','lines':[{'invoice_line_id':inv['lines'][0]['id'],'quantity':1,'restock':True}]},headers=auth); assert rr.status_code==201,rr.text
    rid=rr.json()['id']; assert client.post(f'/api/v1/sales/returns/{rid}/post',headers=auth).status_code==200
    client.post('/api/v1/payments',json={'party_type':'customer','party_id':db['customer'],'kind':'customer_refund','method':'bank','payment_date':today(),'amount':115,'allocations':[]},headers=auth)
    bal=client.get('/api/v1/inventory/balances',headers=auth).json()[0]
    assert D(bal['quantity'])==D(7) and D(bal['total_value'])==D(350)
    tb=client.get('/api/v1/accounting/reports/trial-balance',params={'start':today()[:4]+'-01-01','end':today()},headers=auth).json(); assert tb['balanced']
    is_=client.get('/api/v1/accounting/reports/income-statement',params={'start':today()[:4]+'-01-01','end':today()},headers=auth).json()
    assert D(is_['net_revenue'])==D(300) and D(is_['cogs'])==D(150) and D(is_['net_profit'])==D(150)
    bs=client.get('/api/v1/accounting/reports/balance-sheet',params={'as_of':today()},headers=auth).json(); assert bs['balanced'] and D(bs['assets'])==D(10195)
    rec=client.get('/api/v1/accounting/reconciliation',params={'as_of':today()},headers=auth).json(); assert rec['balanced']

def test_duplicate_post_idempotent(client,auth,db):
    post_purchase(client,auth,db,10,50)
    r=client.post('/api/v1/sales/invoices',json={'customer_id':db['customer'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':2,'unit_price':100,'tax_rate':0}]},headers=auth)
    sid=r.json()['id']; key=str(uuid.uuid4())
    a=client.post(f'/api/v1/sales/invoices/{sid}/post',headers={**auth,'Idempotency-Key':key}); b=client.post(f'/api/v1/sales/invoices/{sid}/post',headers={**auth,'Idempotency-Key':key})
    assert a.status_code==b.status_code==200
    bal=client.get('/api/v1/inventory/balances',headers=auth).json()[0]; assert D(bal['quantity'])==D(8)

def test_duplicate_payment_idempotent(client,auth,db):
    key=str(uuid.uuid4()); body={'party_type':'customer','party_id':db['customer'],'kind':'receipt','method':'bank','payment_date':today(),'amount':100,'allocations':[]}
    a=client.post('/api/v1/payments',json=body,headers={**auth,'Idempotency-Key':key}); b=client.post('/api/v1/payments',json=body,headers={**auth,'Idempotency-Key':key})
    assert a.status_code==201 and b.status_code==201 and a.json()['id']==b.json()['id']
    assert len(client.get('/api/v1/payments',headers=auth).json())==1

def test_concurrent_stock_out(client,auth,db):
    post_purchase(client,auth,db,10,50)
    def make_sale(i):
        r=client.post('/api/v1/sales/invoices',json={'customer_id':db['customer'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':8,'unit_price':100,'tax_rate':0}]},headers=auth)
        sid=r.json()['id']; return client.post(f'/api/v1/sales/invoices/{sid}/post',headers={**auth,'Idempotency-Key':str(uuid.uuid4())}).status_code
    with ThreadPoolExecutor(max_workers=2) as ex: codes=list(ex.map(make_sale,[1,2]))
    assert sorted(codes)==[200,409]
    bal=client.get('/api/v1/inventory/balances',headers=auth).json()[0]; assert D(bal['quantity'])==D(2)

def test_concurrent_payment_allocation(client,auth,db):
    post_purchase(client,auth,db,10,50)
    sid=post_sale(client,auth,db,1,100,0)
    def pay(i):
        return client.post('/api/v1/payments',json={'party_type':'customer','party_id':db['customer'],'kind':'receipt','method':'bank','payment_date':today(),'amount':100,'allocations':[{'target_type':'sales_invoice','target_id':sid,'amount':100}]},headers={**auth,'Idempotency-Key':str(uuid.uuid4())}).status_code
    with ThreadPoolExecutor(max_workers=2) as ex: codes=list(ex.map(pay,[1,2]))
    assert sorted(codes)==[201,409]

def test_db_immutability_and_audit(client,auth,db):
    post_purchase(client,auth,db,1,50)
    with app_engine.begin() as c:
        je=c.execute(text("SELECT id FROM journal_entries WHERE status='posted' LIMIT 1")).scalar()
        try:
            c.execute(text('UPDATE journal_entries SET description=:d WHERE id=:id'),{'d':'hack','id':je}); raise AssertionError('should fail')
        except Exception as e: assert 'immutable' in str(e) or 'invalid journal transition' in str(e)
    with app_engine.begin() as c:
        try:
            c.execute(text('DELETE FROM audit_logs')); raise AssertionError('should fail')
        except Exception as e: assert 'append-only' in str(e)

def test_closed_period_rejects(client,auth,db):
    pid=db['period']
    assert client.patch(f'/api/v1/accounting/periods/{pid}',json={'status':'closed','reason':'test'},headers=auth).status_code==200
    r=client.post('/api/v1/accounting/journals',json={'entry_date':today(),'description':'x','post':True,'lines':[{'account_id':db['accounts']['1000'],'debit':1,'credit':0},{'account_id':db['accounts']['3000'],'debit':0,'credit':1}]},headers=auth)
    assert r.status_code==409
    assert client.patch(f'/api/v1/accounting/periods/{pid}',json={'status':'open','reason':'test'},headers=auth).status_code==200

def test_unbalanced_journal_rejected(client,auth,db):
    r=client.post('/api/v1/accounting/journals',json={'entry_date':today(),'description':'x','post':True,'lines':[{'account_id':db['accounts']['1000'],'debit':10,'credit':0},{'account_id':db['accounts']['3000'],'debit':0,'credit':9}]},headers=auth)
    assert r.status_code==400

def test_transfer_no_gl(client,auth,db):
    post_purchase(client,auth,db,10,50)
    before=client.get('/api/v1/accounting/reports/inventory-valuation',headers=auth).json()[0]['total_value']
    r=client.post('/api/v1/inventory/transfers',json={'product_id':db['product'],'from_warehouse_id':db['warehouse'],'to_warehouse_id':db['warehouse2'],'quantity':5},headers=auth); assert r.status_code==201
    after=client.get('/api/v1/accounting/reports/inventory-valuation',headers=auth).json()[0]['total_value']
    assert D(before)==D(after)==D(500)

def test_year_end_close(client,auth,db):
    post_purchase(client,auth,db,10,50); post_sale(client,auth,db,2,100,0)
    fy=client.get('/api/v1/accounting/fiscal-years',headers=auth).json()[0]
    r=client.post(f'/api/v1/accounting/fiscal-years/{fy["id"]}/close',headers=auth); assert r.status_code==200,r.text
    tb=client.get('/api/v1/accounting/reports/trial-balance',params={'start':today()[:4]+'-01-01','end':today()},headers=auth).json(); assert tb['balanced']
    bs=client.get('/api/v1/accounting/reports/balance-sheet',params={'as_of':today()},headers=auth).json(); assert bs['balanced']

def test_search_sql_injection_safe(client,auth,db):
    r=client.get('/api/v1/products',params={'q':"' OR 1=1 --"},headers=auth); assert r.status_code==200
