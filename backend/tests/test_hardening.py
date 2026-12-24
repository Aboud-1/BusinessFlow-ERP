import uuid
import pytest
from decimal import Decimal as D
from sqlalchemy import text
from tests.conftest import app_engine, today
from app.routers.auth import _attempts

LOGIN='/api/v1/auth/login'
ADMIN={'email':'admin@example.com','password':'AdminPass123!'}

def test_pagination_bounds_enforced(client,auth):
    assert client.get('/api/v1/products?page=0',headers=auth).status_code==422
    assert client.get('/api/v1/products?page_size=100000',headers=auth).status_code==422
    assert client.get('/api/v1/products?page_size=200',headers=auth).status_code==200
    assert client.get('/api/v1/payments?page=-1',headers=auth).status_code==422

def test_idempotency_scoped_per_user(client,auth,db):
    client.post('/api/v1/users',json={'email':'mgr@example.com','name':'Mgr','password':'ManagerPass123!','role':'manager'},headers=auth)
    r=client.post(LOGIN,json={'email':'mgr@example.com','password':'ManagerPass123!'}); assert r.status_code==200
    mgr={'Authorization':'Bearer '+r.json()['access_token']}
    key=str(uuid.uuid4())
    body={'party_type':'customer','party_id':db['customer'],'kind':'receipt','method':'bank','payment_date':today(),'amount':100,'allocations':[]}
    a=client.post('/api/v1/payments',json=body,headers={**auth,'Idempotency-Key':key})
    b=client.post('/api/v1/payments',json=body,headers={**mgr,'Idempotency-Key':key})
    assert a.status_code==b.status_code==201
    assert a.json()['id']!=b.json()['id']   # a different user must NOT receive the first user's cached response
    assert 'Idempotency-Replayed' not in b.headers

def test_login_rate_limit_counts_only_failures(client,db):
    for _ in range(15):                       # successful logins never lock anyone out
        assert client.post(LOGIN,json=ADMIN).status_code==200
    for _ in range(10):
        assert client.post(LOGIN,json={'email':'victim@example.com','password':'wrong'}).status_code==401
    assert client.post(LOGIN,json={'email':'victim@example.com','password':'wrong'}).status_code==429
    assert client.post(LOGIN,json=ADMIN).status_code==200   # other accounts unaffected

def test_successful_login_resets_account_counter(client,db):
    for _ in range(5): client.post(LOGIN,json={**ADMIN,'password':'wrong'})
    assert client.post(LOGIN,json=ADMIN).status_code==200
    assert 'acct:admin@example.com' not in _attempts

def test_unknown_user_and_wrong_password_same_response(client,db):
    a=client.post(LOGIN,json={'email':'nobody@example.com','password':'x'})
    b=client.post(LOGIN,json={**ADMIN,'password':'x'})
    assert a.status_code==b.status_code==401 and a.json()==b.json()

def test_refresh_links_replaced_session(client,db):
    client.post(LOGIN,json=ADMIN)
    r=client.post('/api/v1/auth/refresh',headers={'X-Requested-With':'XMLHttpRequest'}); assert r.status_code==200
    with app_engine.connect() as c:
        rows=c.execute(text('SELECT id,revoked_at,replaced_by_id FROM refresh_sessions ORDER BY id')).all()
    assert len(rows)==2 and rows[0].revoked_at is not None and rows[0].replaced_by_id==rows[1].id

def test_security_headers_present(client):
    r=client.get('/api/v1/health')
    assert r.headers['x-content-type-options']=='nosniff' and r.headers['x-frame-options']=='DENY'
    assert "frame-ancestors 'none'" in r.headers['content-security-policy']

def test_cors_rejects_unlisted_origin(client):
    r=client.options('/api/v1/health',headers={'Origin':'https://evil.example.app','Access-Control-Request-Method':'GET'})
    assert 'access-control-allow-origin' not in r.headers

def test_production_config_guard():
    from app.config import Settings
    base=dict(_env_file=None,database_url='postgresql://x/y',environment='production',admin_password='a-long-admin-password',jwt_secret='s'*40)
    Settings(**base)
    for bad in ({'jwt_secret':'short'},{'demo_mode':True},{'admin_password':'short'},{'cors_origin_regex':'.*'},{'cookie_secure':False}):
        with pytest.raises(Exception): Settings(**{**base,**bad})
