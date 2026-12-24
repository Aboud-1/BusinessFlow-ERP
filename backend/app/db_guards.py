from alembic import op

SEQUENCE = "CREATE SEQUENCE IF NOT EXISTS document_number_seq START 1;"

FUNCTIONS = r"""
CREATE OR REPLACE FUNCTION bf_protect_journal() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.status IN ('posted','reversed') THEN RAISE EXCEPTION 'posted/reversed journal cannot be deleted'; END IF;
    RETURN OLD;
  END IF;
  IF OLD.status = 'draft' THEN RETURN NEW; END IF;
  IF OLD.status = 'posted' AND NEW.status = 'reversed' THEN
    IF ROW(NEW.number,NEW.entry_date,NEW.posting_date,NEW.period_id,NEW.description,NEW.reference_type,NEW.reference_id,NEW.source_module,NEW.created_by,NEW.posted_by,NEW.posted_at,NEW.reversal_of_id,NEW.idempotency_key,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.number,OLD.entry_date,OLD.posting_date,OLD.period_id,OLD.description,OLD.reference_type,OLD.reference_id,OLD.source_module,OLD.created_by,OLD.posted_by,OLD.posted_at,OLD.reversal_of_id,OLD.idempotency_key,OLD.created_at) THEN
      RAISE EXCEPTION 'posted journal financial fields are immutable';
    END IF;
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'invalid journal transition';
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_validate_journal_post() RETURNS trigger AS $$
DECLARE td numeric; tc numeric; cnt int; p_status text; fy_status text; bad int;
BEGIN
  IF NEW.status <> 'posted' THEN RETURN NEW; END IF;
  SELECT ap.status, fy.status INTO p_status, fy_status FROM accounting_periods ap JOIN fiscal_years fy ON fy.id=ap.fiscal_year_id WHERE ap.id=NEW.period_id;
  IF p_status IS NULL OR p_status <> 'open' OR fy_status <> 'open' THEN RAISE EXCEPTION 'cannot post to closed/missing period'; END IF;
  SELECT count(*), coalesce(sum(debit),0), coalesce(sum(credit),0) INTO cnt,td,tc FROM journal_lines WHERE entry_id=NEW.id;
  IF cnt < 2 OR td <> tc OR td <= 0 THEN RAISE EXCEPTION 'journal must have >=2 balanced positive lines'; END IF;
  SELECT count(*) INTO bad FROM journal_lines jl JOIN accounts a ON a.id=jl.account_id WHERE jl.entry_id=NEW.id AND (a.is_active=false OR a.is_postable=false);
  IF bad > 0 THEN RAISE EXCEPTION 'journal uses inactive/non-postable account'; END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_protect_journal_lines() RETURNS trigger AS $$
DECLARE s text; eid int;
BEGIN
  eid := CASE WHEN TG_OP='DELETE' THEN OLD.entry_id ELSE NEW.entry_id END;
  SELECT status INTO s FROM journal_entries WHERE id=eid;
  IF s IN ('posted','reversed') THEN RAISE EXCEPTION 'posted/reversed journal lines are immutable'; END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_append_only() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_protect_payment() RETURNS trigger AS $$
BEGIN
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'payments cannot be deleted'; END IF;
  IF OLD.status='posted' AND NEW.status='posted' AND OLD.journal_entry_id IS NULL AND NEW.journal_entry_id IS NOT NULL THEN
    IF ROW(NEW.number,NEW.party_type,NEW.party_id,NEW.kind,NEW.method,NEW.payment_date,NEW.amount,NEW.allocated_amount,NEW.reversal_of_id,NEW.idempotency_key,NEW.note,NEW.created_by,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.number,OLD.party_type,OLD.party_id,OLD.kind,OLD.method,OLD.payment_date,OLD.amount,OLD.allocated_amount,OLD.reversal_of_id,OLD.idempotency_key,OLD.note,OLD.created_by,OLD.created_at) THEN
      RAISE EXCEPTION 'payment financial fields are immutable';
    END IF;
    RETURN NEW;
  END IF;
  IF OLD.status='posted' AND NEW.status='reversed' THEN
    IF ROW(NEW.number,NEW.party_type,NEW.party_id,NEW.kind,NEW.method,NEW.payment_date,NEW.amount,NEW.allocated_amount,NEW.journal_entry_id,NEW.reversal_of_id,NEW.idempotency_key,NEW.note,NEW.created_by,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.number,OLD.party_type,OLD.party_id,OLD.kind,OLD.method,OLD.payment_date,OLD.amount,OLD.allocated_amount,OLD.journal_entry_id,OLD.reversal_of_id,OLD.idempotency_key,OLD.note,OLD.created_by,OLD.created_at) THEN
      RAISE EXCEPTION 'payment financial fields are immutable';
    END IF;
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'invalid payment transition';
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_protect_sales_invoice() RETURNS trigger AS $$
BEGIN
  IF TG_OP='DELETE' THEN IF OLD.status<>'draft' THEN RAISE EXCEPTION 'posted invoice cannot be deleted'; END IF; RETURN OLD; END IF;
  IF OLD.status='draft' THEN RETURN NEW; END IF;
  IF OLD.status='posted' AND NEW.status IN ('posted','cancelled') THEN
    IF ROW(NEW.number,NEW.customer_id,NEW.warehouse_id,NEW.invoice_date,NEW.due_date,NEW.subtotal,NEW.discount_total,NEW.tax_total,NEW.total,NEW.cogs_total,NEW.journal_entry_id,NEW.cogs_journal_entry_id,NEW.note,NEW.created_by,NEW.created_at,NEW.posted_at)
       IS DISTINCT FROM ROW(OLD.number,OLD.customer_id,OLD.warehouse_id,OLD.invoice_date,OLD.due_date,OLD.subtotal,OLD.discount_total,OLD.tax_total,OLD.total,OLD.cogs_total,OLD.journal_entry_id,OLD.cogs_journal_entry_id,OLD.note,OLD.created_by,OLD.created_at,OLD.posted_at) THEN
      RAISE EXCEPTION 'posted invoice financial fields are immutable';
    END IF;
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'invalid sales invoice transition';
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_protect_purchase_invoice() RETURNS trigger AS $$
BEGIN
  IF TG_OP='DELETE' THEN IF OLD.status<>'draft' THEN RAISE EXCEPTION 'posted invoice cannot be deleted'; END IF; RETURN OLD; END IF;
  IF OLD.status='draft' THEN RETURN NEW; END IF;
  IF OLD.status='posted' AND NEW.status IN ('posted','cancelled') THEN
    IF ROW(NEW.number,NEW.supplier_id,NEW.warehouse_id,NEW.invoice_date,NEW.due_date,NEW.subtotal,NEW.tax_total,NEW.total,NEW.journal_entry_id,NEW.note,NEW.created_by,NEW.created_at,NEW.posted_at)
       IS DISTINCT FROM ROW(OLD.number,OLD.supplier_id,OLD.warehouse_id,OLD.invoice_date,OLD.due_date,OLD.subtotal,OLD.tax_total,OLD.total,OLD.journal_entry_id,OLD.note,OLD.created_by,OLD.created_at,OLD.posted_at) THEN
      RAISE EXCEPTION 'posted invoice financial fields are immutable';
    END IF;
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'invalid purchase invoice transition';
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_period_overlap() RETURNS trigger AS $$
DECLARE fy_start date; fy_end date;
BEGIN
  SELECT start_date,end_date INTO fy_start,fy_end FROM fiscal_years WHERE id=NEW.fiscal_year_id;
  IF NEW.start_date < fy_start OR NEW.end_date > fy_end THEN RAISE EXCEPTION 'period outside fiscal year'; END IF;
  IF EXISTS (SELECT 1 FROM accounting_periods p WHERE p.id <> NEW.id AND daterange(p.start_date,p.end_date,'[]') && daterange(NEW.start_date,NEW.end_date,'[]')) THEN
    RAISE EXCEPTION 'accounting periods overlap';
  END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION bf_account_parent() RETURNS trigger AS $$
DECLARE cur int; p_type text; depth int := 0;
BEGIN
  IF NEW.parent_id IS NULL THEN RETURN NEW; END IF;
  SELECT type INTO p_type FROM accounts WHERE id=NEW.parent_id;
  IF p_type IS NULL OR p_type <> NEW.type THEN RAISE EXCEPTION 'parent account missing or type mismatch'; END IF;
  cur := NEW.parent_id;
  WHILE cur IS NOT NULL LOOP
    IF cur = NEW.id THEN RAISE EXCEPTION 'account hierarchy cycle'; END IF;
    depth := depth + 1; IF depth > 20 THEN RAISE EXCEPTION 'account hierarchy too deep'; END IF;
    SELECT parent_id INTO cur FROM accounts WHERE id=cur;
  END LOOP;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
"""

TRIGGERS = r"""
DROP TRIGGER IF EXISTS trg_protect_journal ON journal_entries;
CREATE TRIGGER trg_protect_journal BEFORE UPDATE OR DELETE ON journal_entries FOR EACH ROW EXECUTE FUNCTION bf_protect_journal();
DROP TRIGGER IF EXISTS trg_validate_journal_post ON journal_entries;
CREATE TRIGGER trg_validate_journal_post BEFORE INSERT OR UPDATE ON journal_entries FOR EACH ROW EXECUTE FUNCTION bf_validate_journal_post();
DROP TRIGGER IF EXISTS trg_protect_journal_lines ON journal_lines;
CREATE TRIGGER trg_protect_journal_lines BEFORE INSERT OR UPDATE OR DELETE ON journal_lines FOR EACH ROW EXECUTE FUNCTION bf_protect_journal_lines();
DROP TRIGGER IF EXISTS trg_audit_append ON audit_logs;
CREATE TRIGGER trg_audit_append BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION bf_append_only();
DROP TRIGGER IF EXISTS trg_stock_append ON stock_movements;
CREATE TRIGGER trg_stock_append BEFORE UPDATE OR DELETE ON stock_movements FOR EACH ROW EXECUTE FUNCTION bf_append_only();
DROP TRIGGER IF EXISTS trg_alloc_append ON payment_allocations;
CREATE TRIGGER trg_alloc_append BEFORE UPDATE OR DELETE ON payment_allocations FOR EACH ROW EXECUTE FUNCTION bf_append_only();
DROP TRIGGER IF EXISTS trg_protect_payment ON payments;
CREATE TRIGGER trg_protect_payment BEFORE UPDATE OR DELETE ON payments FOR EACH ROW EXECUTE FUNCTION bf_protect_payment();
DROP TRIGGER IF EXISTS trg_protect_sales_invoice ON sales_invoices;
CREATE TRIGGER trg_protect_sales_invoice BEFORE UPDATE OR DELETE ON sales_invoices FOR EACH ROW EXECUTE FUNCTION bf_protect_sales_invoice();
DROP TRIGGER IF EXISTS trg_protect_purchase_invoice ON purchase_invoices;
CREATE TRIGGER trg_protect_purchase_invoice BEFORE UPDATE OR DELETE ON purchase_invoices FOR EACH ROW EXECUTE FUNCTION bf_protect_purchase_invoice();
DROP TRIGGER IF EXISTS trg_period_overlap ON accounting_periods;
CREATE TRIGGER trg_period_overlap BEFORE INSERT OR UPDATE ON accounting_periods FOR EACH ROW EXECUTE FUNCTION bf_period_overlap();
DROP TRIGGER IF EXISTS trg_account_parent ON accounts;
CREATE TRIGGER trg_account_parent BEFORE INSERT OR UPDATE ON accounts FOR EACH ROW EXECUTE FUNCTION bf_account_parent();
"""

GRANTS = r"""
GRANT USAGE ON SCHEMA public TO bf_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO bf_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO bf_app;
REVOKE UPDATE, DELETE ON audit_logs FROM bf_app;
REVOKE UPDATE, DELETE ON stock_movements FROM bf_app;
REVOKE UPDATE, DELETE ON payment_allocations FROM bf_app;
REVOKE UPDATE, DELETE ON idempotency_records FROM bf_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bf_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bf_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bf_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO bf_app;
"""

def upgrade():
    op.execute(SEQUENCE)
    op.execute(FUNCTIONS)
    op.execute(TRIGGERS)
    op.execute(GRANTS)

def downgrade():
    op.execute(r"""
DROP TRIGGER IF EXISTS trg_account_parent ON accounts;
DROP TRIGGER IF EXISTS trg_period_overlap ON accounting_periods;
DROP TRIGGER IF EXISTS trg_protect_purchase_invoice ON purchase_invoices;
DROP TRIGGER IF EXISTS trg_protect_sales_invoice ON sales_invoices;
DROP TRIGGER IF EXISTS trg_protect_payment ON payments;
DROP TRIGGER IF EXISTS trg_alloc_append ON payment_allocations;
DROP TRIGGER IF EXISTS trg_stock_append ON stock_movements;
DROP TRIGGER IF EXISTS trg_audit_append ON audit_logs;
DROP TRIGGER IF EXISTS trg_protect_journal_lines ON journal_lines;
DROP TRIGGER IF EXISTS trg_validate_journal_post ON journal_entries;
DROP TRIGGER IF EXISTS trg_protect_journal ON journal_entries;
DROP FUNCTION IF EXISTS bf_account_parent();
DROP FUNCTION IF EXISTS bf_period_overlap();
DROP FUNCTION IF EXISTS bf_protect_purchase_invoice();
DROP FUNCTION IF EXISTS bf_protect_sales_invoice();
DROP FUNCTION IF EXISTS bf_protect_payment();
DROP FUNCTION IF EXISTS bf_append_only();
DROP FUNCTION IF EXISTS bf_protect_journal_lines();
DROP FUNCTION IF EXISTS bf_validate_journal_post();
DROP FUNCTION IF EXISTS bf_protect_journal();
DROP SEQUENCE IF EXISTS document_number_seq;
""")
