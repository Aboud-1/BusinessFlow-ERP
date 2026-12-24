from datetime import date
from tests.conftest import today
from app.services.reports import month_ranges

def test_month_ranges_boundaries():
    assert month_ranges(date(2026,1,15),3)==[(date(2025,11,1),date(2025,11,30)),(date(2025,12,1),date(2025,12,31)),(date(2026,1,1),date(2026,1,15))]
    assert month_ranges(date(2024,3,31),2)[0]==(date(2024,2,1),date(2024,2,29))   # leap year

def test_chart_endpoints_shape(client,auth,db):
    r=client.get(f'/api/v1/accounting/reports/trends?end={today()}&months=3',headers=auth); assert r.status_code==200
    rows=r.json(); assert len(rows)==3 and {'month','revenue','cogs','gross_profit','expenses','net_profit'}<=set(rows[0])
    r=client.get(f'/api/v1/accounting/reports/expense-breakdown?start={today()[:8]}01&end={today()}',headers=auth); assert r.status_code==200 and isinstance(r.json(),list)
    r=client.get(f'/api/v1/accounting/reports/top-products?start={today()[:8]}01&end={today()}&limit=3',headers=auth); assert r.status_code==200 and isinstance(r.json(),list)

def test_chart_endpoints_validation_and_auth(client,auth,db):
    assert client.get(f'/api/v1/accounting/reports/trends?end={today()}&months=1',headers=auth).status_code==422
    assert client.get(f'/api/v1/accounting/reports/trends?end={today()}&months=6').status_code==401
