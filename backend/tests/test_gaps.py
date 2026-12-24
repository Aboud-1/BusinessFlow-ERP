"""Covers the gaps found against the acceptance plan: company profile/currency, import documents with landed cost,
foreign currency, credit limit, barcode, opening stock, attachments, purchasing role."""
import base64
from decimal import Decimal as D
from tests.conftest import today
from tests.test_erp import post_purchase, post_sale

V='/api/v1'
def mk_product(client,auth,sku,**kw):
    return client.post(f'{V}/products',json={'sku':sku,'name':sku,'sale_price':100,'purchase_cost':50,**kw},headers=auth)
def valuation_total(client,auth):
    rows=client.get(f'{V}/accounting/reports/inventory-valuation',headers=auth).json()
    return sum(D(r['total_value']) for r in rows)

def import_body(db,ids,**over):
    body={'supplier_id':db['supplier'],'warehouse_id':db['warehouse'],'invoice_date':today(),'currency':'USD','exchange_rate':530,'supplier_invoice_no':'EXP-2026-001',
          'import_info':{'origin_country':'China','shipping_country':'China','loading_port':'Guangzhou','discharge_port':'Aden','bill_of_lading':'BL-001','customs_declaration_no':'CUS-001','shipping_company':'Horizon Shipping'},
          'costs':[{'cost_type':'freight','amount':300},{'cost_type':'insurance','amount':50},{'cost_type':'customs','amount':200},{'cost_type':'clearance','amount':50}],
          'lines':[{'product_id':ids[0],'quantity':10,'unit_price':300},{'product_id':ids[1],'quantity':20,'unit_price':100},{'product_id':ids[2],'quantity':30,'unit_price':20}]}
    body.update(over); return body

def setup_three(client,auth):
    return [mk_product(client,auth,s).json()['id'] for s in ('PRD-001','PRD-002','PRD-003')]

def test_import_landed_cost_matches_acceptance_plan(client,auth,db):
    assert client.put(f'{V}/settings/company',json={'name':'Al-Khazzan','base_currency':'YER','default_tax_rate':0},headers=auth).status_code==200
    ids=setup_three(client,auth)
    r=client.post(f'{V}/purchases/invoices',json=import_body(db,ids),headers=auth); assert r.status_code==201,r.text
    inv=r.json(); assert inv['import_number'].startswith('IMP-') and inv['is_import'] and inv['currency']=='USD'
    assert D(inv['subtotal'])==D('2968000.00') and D(inv['landed_cost_total'])==D('318000.00') and D(inv['foreign_subtotal'])==D('5600.00')
    assert client.post(f'{V}/purchases/invoices/{inv["id"]}/post',headers=auth).status_code==200
    assert abs(valuation_total(client,auth)-D('3286000'))<D('0.05')          # 6,200 USD x 530
    reg=client.get(f'{V}/purchases/register?imports_only=true&q=Supplier',headers=auth).json()
    assert len(reg)==1 and reg[0]['supplier_name']=='Supplier' and reg[0]['supplier_invoice_no']=='EXP-2026-001' and reg[0]['receipt_status']=='received' and len(reg[0]['items'])==3
    detail=client.get(f'{V}/purchases/invoices/{inv["id"]}',headers=auth).json(); assert len(detail['costs'])==4 and detail['discharge_port']=='Aden'

def test_duplicate_supplier_invoice_and_import_reference_required(client,auth,db):
    ids=setup_three(client,auth)
    assert client.post(f'{V}/purchases/invoices',json=import_body(db,ids),headers=auth).status_code==201
    assert client.post(f'{V}/purchases/invoices',json=import_body(db,ids),headers=auth).status_code==409
    assert client.post(f'{V}/purchases/invoices',json=import_body(db,ids,supplier_invoice_no=''),headers=auth).status_code==422

def test_import_return_releases_landed_share(client,auth,db):
    ids=setup_three(client,auth)
    inv=client.post(f'{V}/purchases/invoices',json=import_body(db,ids,currency='',exchange_rate=1),headers=auth).json()
    client.post(f'{V}/purchases/invoices/{inv["id"]}/post',headers=auth)
    before=valuation_total(client,auth)
    line=client.get(f'{V}/purchases/invoices/{inv["id"]}',headers=auth).json()['lines'][0]
    r=client.post(f'{V}/purchases/returns',json={'invoice_id':inv['id'],'return_date':today(),'reason':'defect','lines':[{'invoice_line_id':line['id'],'quantity':1}]},headers=auth); assert r.status_code==201,r.text
    assert client.post(f'{V}/purchases/returns/{r.json()["id"]}/post',headers=auth).status_code==200
    unit=(D(line['net_amount'])+D(client.get(f'{V}/purchases/invoices/{inv["id"]}',headers=auth).json()['lines'][0]['landed_cost']))/D(line['quantity'])
    assert abs((before-valuation_total(client,auth))-unit)<D('0.05')

def test_foreign_currency_converts_prices_to_company_currency(client,auth,db):
    r=client.post(f'{V}/purchases/invoices',json={'supplier_id':db['supplier'],'warehouse_id':db['warehouse'],'invoice_date':today(),'currency':'EUR','exchange_rate':2,'lines':[{'product_id':db['product'],'quantity':5,'unit_price':10}]},headers=auth)
    assert r.status_code==201 and D(r.json()['subtotal'])==D('100.00') and D(r.json()['foreign_subtotal'])==D('50.00')

def test_credit_limit_enforced_on_posting(client,auth,db):
    post_purchase(client,auth,db,50,50,0)
    c=client.post(f'{V}/customers',json={'code':'CL1','name':'Limited','credit_limit':1000,'payment_terms_days':30},headers=auth).json()
    def sale(q):
        r=client.post(f'{V}/sales/invoices',json={'customer_id':c['id'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':q,'unit_price':100,'discount_percent':0,'tax_rate':0}]},headers=auth).json()
        return r, client.post(f'{V}/sales/invoices/{r["id"]}/post',headers=auth)
    r1,p1=sale(5); assert p1.status_code==200 and r1['due_date'] is not None      # 500 <= 1000, due date from payment terms
    _,p2=sale(10); assert p2.status_code==409 and 'Credit limit' in p2.text      # 500 + 1000 > 1000

def test_barcode_unique_but_blank_allowed(client,auth,db):
    assert mk_product(client,auth,'B1',barcode='6281000000001').status_code==201
    assert mk_product(client,auth,'B2',barcode='6281000000001').status_code==409
    assert mk_product(client,auth,'B3',barcode='').status_code==201 and mk_product(client,auth,'B4',barcode='').status_code==201

def test_opening_stock_once_per_item_and_warehouse(client,auth,db):
    body={'warehouse_id':db['warehouse2'],'entry_date':today(),'reference':'OB-1','lines':[{'product_id':db['product'],'quantity':10,'unit_cost':300}]}
    r=client.post(f'{V}/inventory/opening-stock',json=body,headers=auth); assert r.status_code==201 and D(r.json()['total'])==D('3000')
    assert valuation_total(client,auth)==D('3000')
    assert client.post(f'{V}/inventory/opening-stock',json=body,headers=auth).status_code==409           # inventory can never be created twice
    tb=client.get(f'{V}/accounting/reports/trial-balance?start={today()[:4]}-01-01&end={today()}',headers=auth).json()
    assert tb['balanced'] is True

def test_company_currency_change_needs_confirmation_once_data_exists(client,auth,db):
    post_purchase(client,auth,db,2,50,0)
    body={'name':'Co','base_currency':'YER','default_tax_rate':0}
    assert client.put(f'{V}/settings/company',json=body,headers=auth).status_code==409
    assert client.put(f'{V}/settings/company',json={**body,'confirm_currency_change':True},headers=auth).status_code==200
    assert client.get(f'{V}/auth/me',headers=auth).json()['company']['base_currency']=='YER'
    assert client.put(f'{V}/settings/company',json={**body,'base_currency':'US'},headers=auth).status_code==422
    assert client.put(f'{V}/settings/company',json={**body,'logo_data':'javascript:alert(1)'},headers=auth).status_code==422

def test_company_profile_fields_roundtrip(client,auth,db):
    body={'name':'Al-Khazzan Trading','trade_name':'Khazzan','commercial_registration':'123456','tax_number':'987654','country':'Yemen','city':'Sanaa','address':'Hadda St','phone':'777000000','email':'info@example.com','base_currency':'YER','default_tax_rate':0}
    assert client.put(f'{V}/settings/company',json=body,headers=auth).status_code==200
    prof=client.get(f'{V}/company/profile',headers=auth).json()
    assert prof['trade_name']=='Khazzan' and prof['tax_number']=='987654' and prof['city']=='Sanaa'

def test_attachments_validate_content_and_roundtrip(client,auth,db):
    pid=post_purchase(client,auth,db,1,50,0)
    pdf=b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF'
    up=lambda data,ct='application/pdf': client.post(f'{V}/attachments',json={'owner_type':'purchase_invoice','owner_id':pid,'filename':'bill.pdf','content_type':ct,'data_base64':base64.b64encode(data).decode()},headers=auth)
    r=up(pdf); assert r.status_code==201,r.text
    assert client.get(f'{V}/attachments?owner_type=purchase_invoice&owner_id={pid}',headers=auth).json()[0]['filename']=='bill.pdf'
    d=client.get(f'{V}/attachments/{r.json()["id"]}/download',headers=auth); assert d.status_code==200 and d.content==pdf
    assert up(b'MZ not a pdf').status_code==400                      # declared PDF, content is not
    assert up(b'\x89PNG\r\n\x1a\n'+b'0'*10,'application/pdf').status_code==400
    assert client.delete(f'{V}/attachments/{r.json()["id"]}',headers=auth).status_code==204

def test_purchasing_role_boundaries(client,auth,db):
    client.post(f'{V}/users',json={'email':'buyer@example.com','name':'Buyer','password':'BuyerPass123!','role':'purchasing'},headers=auth)
    tok=client.post(f'{V}/auth/login',json={'email':'buyer@example.com','password':'BuyerPass123!'}).json()['access_token']; h={'Authorization':'Bearer '+tok}
    body={'supplier_id':db['supplier'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':1,'unit_price':5}]}
    assert client.post(f'{V}/purchases/invoices',json=body,headers=h).status_code==201
    assert client.post(f'{V}/sales/invoices',json={'customer_id':db['customer'],'warehouse_id':db['warehouse'],'invoice_date':today(),'lines':[{'product_id':db['product'],'quantity':1,'unit_price':5,'discount_percent':0,'tax_rate':0}]},headers=h).status_code==403
    assert client.post(f'{V}/accounting/accounts',json={'code':'9999','name_en':'x','name_ar':'x','type':'asset'},headers=h).status_code==403
