"""company profile, party fields, barcode, foreign currency + import documents + landed costs, attachments, opening-balance accounts
Revision ID: a3f1c9d2e7b4
Revises: 8411edfc7091
"""
from alembic import op
import sqlalchemy as sa

revision = 'a3f1c9d2e7b4'
down_revision = '8411edfc7091'
branch_labels = None
depends_on = None

def _s(name, n, default="''"):
    return sa.Column(name, sa.String(n), nullable=False, server_default=sa.text(default))

def upgrade():
    # company profile
    for c in (_s('trade_name',200), _s('commercial_registration',60), _s('tax_number',60), _s('country',80), _s('city',80), _s('email',255)):
        op.add_column('companies', c)
    op.add_column('companies', sa.Column('logo_data', sa.Text(), nullable=False, server_default=sa.text("''")))
    # customers
    op.add_column('customers', _s('tax_number',60))
    op.add_column('customers', sa.Column('credit_limit', sa.Numeric(18,2), nullable=False, server_default=sa.text('0')))
    op.add_column('customers', sa.Column('payment_terms_days', sa.Integer(), nullable=False, server_default=sa.text('0')))
    # suppliers
    op.add_column('suppliers', _s('supplier_type',10,"'local'"))
    for c in (_s('country',80), _s('city',80), _s('tax_number',60), _s('default_currency',3)):
        op.add_column('suppliers', c)
    op.add_column('suppliers', sa.Column('payment_terms_days', sa.Integer(), nullable=False, server_default=sa.text('0')))
    op.create_check_constraint('ck_suppliers_type','suppliers',"supplier_type in ('local','foreign')")
    # product barcode
    op.add_column('products', sa.Column('barcode', sa.String(64), nullable=True))
    op.create_unique_constraint('uq_products_barcode','products',['barcode'])
    # purchase invoice: foreign currency + import details
    pi='purchase_invoices'
    op.add_column(pi, _s('currency',3))
    op.add_column(pi, sa.Column('exchange_rate', sa.Numeric(18,8), nullable=False, server_default=sa.text('1')))
    op.add_column(pi, sa.Column('foreign_subtotal', sa.Numeric(18,2), nullable=False, server_default=sa.text('0')))
    op.add_column(pi, _s('supplier_invoice_no',60))
    op.add_column(pi, sa.Column('is_import', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column(pi, sa.Column('import_number', sa.String(40), nullable=True))
    for n,l in (('origin_country',80),('shipping_country',80),('loading_port',120),('discharge_port',120),('shipping_company',120),('bill_of_lading',60),('container_no',60),('customs_declaration_no',60)):
        op.add_column(pi, _s(n,l))
    op.add_column(pi, sa.Column('shipping_date', sa.Date(), nullable=True))
    op.add_column(pi, sa.Column('arrival_date', sa.Date(), nullable=True))
    op.add_column(pi, sa.Column('landed_cost_total', sa.Numeric(18,2), nullable=False, server_default=sa.text('0')))
    op.create_unique_constraint('uq_pi_import_number', pi, ['import_number'])
    op.create_check_constraint('ck_pi_rate_positive', pi, 'exchange_rate > 0')
    op.create_index('uq_pi_supplier_invoice_no', pi, ['supplier_id','supplier_invoice_no'], unique=True,
                    postgresql_where=sa.text("supplier_invoice_no <> '' and status <> 'cancelled'"))
    # purchase lines
    op.add_column('purchase_invoice_lines', sa.Column('foreign_unit_price', sa.Numeric(18,6), nullable=True))
    op.add_column('purchase_invoice_lines', sa.Column('landed_cost', sa.Numeric(18,2), nullable=False, server_default=sa.text('0')))
    # landed cost lines
    op.create_table('purchase_invoice_costs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('invoice_id', sa.Integer(), sa.ForeignKey('purchase_invoices.id'), nullable=False),
        sa.Column('cost_type', sa.String(20), nullable=False),
        sa.Column('description', sa.String(200), nullable=False, server_default=sa.text("''")),
        sa.Column('amount_original', sa.Numeric(18,2), nullable=False),
        sa.Column('in_base_currency', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('amount_base', sa.Numeric(18,2), nullable=False),
        sa.Column('paid_from', sa.String(10), nullable=False, server_default=sa.text("'accrued'")),
        sa.CheckConstraint('amount_original >= 0 and amount_base >= 0', name='ck_pic_nonneg'),
        sa.CheckConstraint("cost_type in ('freight','insurance','customs','clearance','other')", name='ck_pic_type'),
        sa.CheckConstraint("paid_from in ('cash','bank','accrued')", name='ck_pic_paid_from'))
    op.create_index('ix_purchase_invoice_costs_invoice', 'purchase_invoice_costs', ['invoice_id'])
    # attachments
    op.create_table('attachments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('owner_type', sa.String(30), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('content_type', sa.String(100), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('uploaded_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.CheckConstraint('size > 0', name='ck_att_size'))
    op.create_index('ix_attachments_owner', 'attachments', ['owner_type','owner_id'])
    # system accounts + mappings for existing databases (idempotent)
    for code, en, ar, typ, nb in (('2200','Accrued Import Costs','تكاليف استيراد مستحقة','liability','credit'), ('3200','Opening Balance Equity','أرصدة افتتاحية','equity','credit')):
        op.execute(sa.text("INSERT INTO accounts (code,name_en,name_ar,type,normal_balance,is_postable,is_active,is_system,created_at) "
                           "SELECT :c,:e,:a,:t,:n,true,true,true,now() WHERE NOT EXISTS (SELECT 1 FROM accounts WHERE code=:c)").bindparams(c=code,e=en,a=ar,t=typ,n=nb))
    for key, code in (('accrued_import_costs','2200'), ('opening_balance','3200')):
        op.execute(sa.text("INSERT INTO account_mappings (key,account_id,description,updated_at) "
                           "SELECT :k,(SELECT id FROM accounts WHERE code=:c),:k,now() WHERE NOT EXISTS (SELECT 1 FROM account_mappings WHERE key=:k)").bindparams(k=key,c=code))

def downgrade():
    op.drop_table('attachments'); op.drop_table('purchase_invoice_costs')
    op.drop_column('purchase_invoice_lines','landed_cost'); op.drop_column('purchase_invoice_lines','foreign_unit_price')
    op.drop_index('uq_pi_supplier_invoice_no', table_name='purchase_invoices')
    op.drop_constraint('ck_pi_rate_positive','purchase_invoices'); op.drop_constraint('uq_pi_import_number','purchase_invoices')
    for c in ('arrival_date','shipping_date','customs_declaration_no','container_no','bill_of_lading','shipping_company','discharge_port','loading_port','shipping_country','origin_country','import_number','is_import','supplier_invoice_no','foreign_subtotal','exchange_rate','currency','landed_cost_total'):
        op.drop_column('purchase_invoices', c)
    op.drop_constraint('uq_products_barcode','products'); op.drop_column('products','barcode')
    op.drop_constraint('ck_suppliers_type','suppliers')
    for c in ('payment_terms_days','default_currency','tax_number','city','country','supplier_type'): op.drop_column('suppliers', c)
    for c in ('payment_terms_days','credit_limit','tax_number'): op.drop_column('customers', c)
    for c in ('logo_data','email','city','country','tax_number','commercial_registration','trade_name'): op.drop_column('companies', c)
