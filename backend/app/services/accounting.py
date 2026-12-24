from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..models import *

CENT = Decimal("0.01")
def money(x) -> Decimal: return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)
def qty(x) -> Decimal: return Decimal(str(x)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
def cost(x) -> Decimal: return Decimal(str(x)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

def next_number(db: Session, prefix: str) -> str:
    n = db.scalar(text("SELECT nextval('document_number_seq')"))
    return f"{prefix}-{n:06d}"

def mapped_account(db: Session, key: str) -> Account:
    m = db.get(AccountMapping, key)
    if not m: raise HTTPException(409, f"Missing account mapping: {key}")
    a = db.get(Account, m.account_id)
    if not a or not a.is_active or not a.is_postable: raise HTTPException(409, f"Mapped account invalid: {key}")
    return a

def period_for(db: Session, d: date, require_open=True) -> AccountingPeriod:
    p = db.scalar(select(AccountingPeriod).where(AccountingPeriod.start_date <= d, AccountingPeriod.end_date >= d))
    if not p: raise HTTPException(409, f"No accounting period for {d}")
    fy = db.get(FiscalYear, p.fiscal_year_id)
    if require_open and (p.status != "open" or fy.status != "open"): raise HTTPException(409, "Accounting period is closed")
    return p

def validate_lines(db: Session, lines: list[dict]):
    if len(lines) < 2: raise HTTPException(400, "Journal requires at least two lines")
    td = Decimal("0"); tc = Decimal("0")
    for l in lines:
        d = money(l.get("debit", 0)); c = money(l.get("credit", 0))
        if d < 0 or c < 0 or not ((d > 0 and c == 0) or (c > 0 and d == 0)): raise HTTPException(400, "Invalid journal line amounts")
        a = db.get(Account, l["account_id"])
        if not a or not a.is_active or not a.is_postable: raise HTTPException(400, "Account is not active/postable")
        td += d; tc += c
    if td != tc: raise HTTPException(400, f"Journal not balanced: debit {td}, credit {tc}")
    return td

def create_journal(db: Session, user: User, entry_date: date, description: str, lines: list[dict], reference_type="manual", reference_id=None, source_module="accounting", post=True, idempotency_key=None) -> JournalEntry:
    p = period_for(db, entry_date, require_open=post)
    resolved = []
    for l in lines:
        aid = l.get("account_id")
        if not aid and l.get("key"): aid = mapped_account(db, l["key"]).id
        resolved.append({**l, "account_id": aid, "debit": money(l.get("debit",0)), "credit": money(l.get("credit",0))})
    validate_lines(db, resolved)
    je = JournalEntry(number=next_number(db,"JE"), entry_date=entry_date, posting_date=entry_date if post else entry_date, period_id=p.id, description=description, reference_type=reference_type, reference_id=reference_id, source_module=source_module, status="draft", created_by=user.id, idempotency_key=idempotency_key)
    db.add(je); db.flush()
    for l in resolved:
        db.add(JournalLine(entry_id=je.id, account_id=l["account_id"], description=l.get("description",description), debit=l["debit"], credit=l["credit"], customer_id=l.get("customer_id"), supplier_id=l.get("supplier_id")))
    db.flush()
    if post:
        je.status="posted"; je.posted_by=user.id; je.posted_at=datetime.utcnow(); je.posting_date=entry_date
        db.flush()
    return je

def post_journal(db: Session, je: JournalEntry, user: User):
    if je.status != "draft": raise HTTPException(409, "Only draft journals can be posted")
    p = period_for(db, je.posting_date)
    je.period_id = p.id
    validate_lines(db, [dict(account_id=l.account_id, debit=l.debit, credit=l.credit) for l in je.lines])
    je.status="posted"; je.posted_by=user.id; je.posted_at=datetime.utcnow(); db.flush()

def reverse_journal(db: Session, je: JournalEntry, user: User, reversal_date: date, reason: str) -> JournalEntry:
    if je.status != "posted": raise HTTPException(409, "Only posted journals can be reversed")
    lines = [dict(account_id=l.account_id, debit=l.credit, credit=l.debit, customer_id=l.customer_id, supplier_id=l.supplier_id, description=f"Reversal: {l.description}") for l in je.lines]
    rev = create_journal(db, user, reversal_date, f"Reversal of {je.number}: {reason}", lines, reference_type="journal_reversal", reference_id=je.id, source_module=je.source_module)
    je.status="reversed"; je.reversal_entry_id=rev.id; je.reversed_by=user.id; je.reversed_at=datetime.utcnow()
    db.flush()
    return rev

def account_balance(db: Session, account_id: int, start: date | None = None, end: date | None = None) -> Decimal:
    q = select(func.coalesce(func.sum(JournalLine.debit - JournalLine.credit),0)).join(JournalEntry).where(JournalLine.account_id==account_id, JournalEntry.status.in_(["posted","reversed"]))
    if start: q = q.where(JournalEntry.posting_date >= start)
    if end: q = q.where(JournalEntry.posting_date <= end)
    return Decimal(db.scalar(q) or 0)
