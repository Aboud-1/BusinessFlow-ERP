"""allow initial payment journal link
Revision ID: 8411edfc7091
Revises: cb238d2cf96f
Create Date: 2026-11-03 18:16:16.276219
"""
from alembic import op
import sqlalchemy as sa

revision = '8411edfc7091'
down_revision = 'cb238d2cf96f'
branch_labels = None
depends_on = None

def upgrade():
    op.execute(r"""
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
""")

def downgrade():
    pass
