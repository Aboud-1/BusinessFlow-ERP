from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import LargeBinary, String, Text, Boolean, Date, DateTime, ForeignKey, Numeric, Integer, UniqueConstraint, CheckConstraint, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

MONEY = Numeric(18, 2)
QTY = Numeric(18, 3)
COST = Numeric(18, 6)
RATE = Numeric(7, 4)

def now():
    return datetime.utcnow()

class Company(Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(3), default="USD")
    default_tax_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0"))
    address: Mapped[str] = mapped_column(Text, default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    trade_name: Mapped[str] = mapped_column(String(200), default="")
    commercial_registration: Mapped[str] = mapped_column(String(60), default="")
    tax_number: Mapped[str] = mapped_column(String(60), default="")
    country: Mapped[str] = mapped_column(String(80), default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    logo_data: Mapped[str] = mapped_column(Text, default="")

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("role in ('admin','manager','sales','inventory','accountant')", name="ck_users_role"),)

class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    replaced_by_id: Mapped[int | None] = mapped_column(ForeignKey("refresh_sessions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), default="")
    details: Mapped[str] = mapped_column(Text, default="{}")
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class Warehouse(Base):
    __tablename__ = "warehouses"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    location: Mapped[str] = mapped_column(String(250), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    barcode: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    unit: Mapped[str] = mapped_column(String(30), default="pcs")
    sale_price: Mapped[Decimal] = mapped_column(MONEY, default=0)
    purchase_cost: Mapped[Decimal] = mapped_column(COST, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    reorder_level: Mapped[Decimal] = mapped_column(QTY, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("sale_price >= 0 and purchase_cost >= 0 and tax_rate >= 0", name="ck_products_nonnegative"),)

class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    tax_number: Mapped[str] = mapped_column(String(60), default="")
    credit_limit: Mapped[Decimal] = mapped_column(MONEY, default=0)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=0)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    supplier_type: Mapped[str] = mapped_column(String(10), default="local")
    country: Mapped[str] = mapped_column(String(80), default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    tax_number: Mapped[str] = mapped_column(String(60), default="")
    default_currency: Mapped[str] = mapped_column(String(3), default="")
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (CheckConstraint("supplier_type in ('local','foreign')", name="ck_suppliers_type"),)


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"))
    normal_balance: Mapped[str] = mapped_column(String(6), nullable=False)
    is_postable: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (
        CheckConstraint("type in ('asset','liability','equity','revenue','expense','cogs')", name="ck_accounts_type"),
        CheckConstraint("normal_balance in ('debit','credit')", name="ck_accounts_normal"),
        CheckConstraint("parent_id is null or parent_id <> id", name="ck_accounts_no_self_parent"),
    )

class FiscalYear(Base):
    __tablename__ = "fiscal_years"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open")
    __table_args__ = (CheckConstraint("start_date < end_date", name="ck_fy_dates"), CheckConstraint("status in ('open','closed')", name="ck_fy_status"))

class AccountingPeriod(Base):
    __tablename__ = "accounting_periods"
    id: Mapped[int] = mapped_column(primary_key=True)
    fiscal_year_id: Mapped[int] = mapped_column(ForeignKey("fiscal_years.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open")
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("fiscal_year_id", "name", name="uq_period_name"), CheckConstraint("start_date <= end_date", name="ck_period_dates"), CheckConstraint("status in ('open','closed')", name="ck_period_status"))

class JournalEntry(Base):
    __tablename__ = "journal_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False)
    period_id: Mapped[int] = mapped_column(ForeignKey("accounting_periods.id"), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    reference_type: Mapped[str] = mapped_column(String(50), default="manual")
    reference_id: Mapped[int | None] = mapped_column(Integer)
    source_module: Mapped[str] = mapped_column(String(50), default="accounting")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    posted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime)
    reversal_of_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    reversal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    reversed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    lines: Mapped[list["JournalLine"]] = relationship(back_populates="entry", cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("status in ('draft','posted','reversed')", name="ck_je_status"),)

class JournalLine(Base):
    __tablename__ = "journal_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("journal_entries.id"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    debit: Mapped[Decimal] = mapped_column(MONEY, default=0)
    credit: Mapped[Decimal] = mapped_column(MONEY, default=0)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))
    entry: Mapped[JournalEntry] = relationship(back_populates="lines")
    __table_args__ = (
        CheckConstraint("debit >= 0 and credit >= 0", name="ck_jl_nonnegative"),
        CheckConstraint("(debit > 0 and credit = 0) or (credit > 0 and debit = 0)", name="ck_jl_one_side"),
        CheckConstraint("customer_id is null or supplier_id is null", name="ck_jl_one_party"),
        Index("ix_jl_account_entry", "account_id", "entry_id"),
    )

class InventoryBalance(Base):
    __tablename__ = "inventory_balances"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(QTY, default=0)
    total_value: Mapped[Decimal] = mapped_column(MONEY, default=0)
    average_cost: Mapped[Decimal] = mapped_column(COST, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("quantity >= 0 and total_value >= 0 and average_cost >= 0", name="ck_invbal_nonnegative"),)

class WarehouseStock(Base):
    __tablename__ = "warehouse_stocks"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QTY, default=0)
    __table_args__ = (UniqueConstraint("product_id", "warehouse_id", name="uq_wh_stock"), CheckConstraint("quantity >= 0", name="ck_whstock_nonnegative"))

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(3), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QTY, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(COST, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    reference_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reference_id: Mapped[int | None] = mapped_column(Integer)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("direction in ('in','out')", name="ck_sm_direction"), CheckConstraint("quantity > 0 and unit_cost >= 0 and total_cost >= 0", name="ck_sm_positive"))

class SalesInvoice(Base):
    __tablename__ = "sales_invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    discount_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    cogs_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    returned_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    cogs_journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime)
    lines: Mapped[list["SalesInvoiceLine"]] = relationship(cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("status in ('draft','posted','cancelled')", name="ck_si_status"),)

class SalesInvoiceLine(Base):
    __tablename__ = "sales_invoice_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("sales_invoices.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    unit_snapshot: Mapped[str] = mapped_column(String(30), default="")
    quantity: Mapped[Decimal] = mapped_column(QTY, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(RATE, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    net_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    cogs_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(COST, default=0)
    returned_quantity: Mapped[Decimal] = mapped_column(QTY, default=0)
    __table_args__ = (CheckConstraint("quantity > 0 and unit_price >= 0 and discount_percent >= 0 and discount_percent <= 100 and tax_rate >= 0", name="ck_sil_values"),)

class PurchaseInvoice(Base):
    __tablename__ = "purchase_invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    returned_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime)
    currency: Mapped[str] = mapped_column(String(3), default="")
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=1)
    foreign_subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    supplier_invoice_no: Mapped[str] = mapped_column(String(60), default="")
    is_import: Mapped[bool] = mapped_column(Boolean, default=False)
    import_number: Mapped[str | None] = mapped_column(String(40), unique=True)
    origin_country: Mapped[str] = mapped_column(String(80), default="")
    shipping_country: Mapped[str] = mapped_column(String(80), default="")
    loading_port: Mapped[str] = mapped_column(String(120), default="")
    discharge_port: Mapped[str] = mapped_column(String(120), default="")
    shipping_company: Mapped[str] = mapped_column(String(120), default="")
    bill_of_lading: Mapped[str] = mapped_column(String(60), default="")
    container_no: Mapped[str] = mapped_column(String(60), default="")
    customs_declaration_no: Mapped[str] = mapped_column(String(60), default="")
    shipping_date: Mapped[date | None] = mapped_column(Date)
    arrival_date: Mapped[date | None] = mapped_column(Date)
    landed_cost_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    lines: Mapped[list["PurchaseInvoiceLine"]] = relationship(cascade="all, delete-orphan")
    costs: Mapped[list["PurchaseInvoiceCost"]] = relationship(cascade="all, delete-orphan")
    __table_args__ = (
        CheckConstraint("status in ('draft','posted','cancelled')", name="ck_pi_status"),
        CheckConstraint("exchange_rate > 0", name="ck_pi_rate_positive"),
        Index("uq_pi_supplier_invoice_no", "supplier_id", "supplier_invoice_no", unique=True, postgresql_where=text("supplier_invoice_no <> '' and status <> 'cancelled'")),
    )

class PurchaseInvoiceLine(Base):
    __tablename__ = "purchase_invoice_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoices.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    unit_snapshot: Mapped[str] = mapped_column(String(30), default="")
    quantity: Mapped[Decimal] = mapped_column(QTY, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(COST, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    net_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    returned_quantity: Mapped[Decimal] = mapped_column(QTY, default=0)
    foreign_unit_price: Mapped[Decimal | None] = mapped_column(COST)
    landed_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    __table_args__ = (CheckConstraint("quantity > 0 and unit_price >= 0 and tax_rate >= 0", name="ck_pil_values"),)

class PurchaseInvoiceCost(Base):
    __tablename__ = "purchase_invoice_costs"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoices.id"), nullable=False)
    cost_type: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="")
    amount_original: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    in_base_currency: Mapped[bool] = mapped_column(Boolean, default=False)
    amount_base: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    paid_from: Mapped[str] = mapped_column(String(10), default="accrued")
    __table_args__ = (
        CheckConstraint("amount_original >= 0 and amount_base >= 0", name="ck_pic_nonneg"),
        CheckConstraint("cost_type in ('freight','insurance','customs','clearance','other')", name="ck_pic_type"),
        CheckConstraint("paid_from in ('cash','bank','accrued')", name="ck_pic_paid_from"),
    )

class SalesReturn(Base):
    __tablename__ = "sales_returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("sales_invoices.id"), nullable=False)
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    reason: Mapped[str] = mapped_column(Text, default="")
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    cogs_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    lines: Mapped[list["SalesReturnLine"]] = relationship(cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("status in ('draft','posted')", name="ck_sr_status"),)

class SalesReturnLine(Base):
    __tablename__ = "sales_return_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(ForeignKey("sales_returns.id"), nullable=False)
    invoice_line_id: Mapped[int] = mapped_column(ForeignKey("sales_invoice_lines.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    unit_snapshot: Mapped[str] = mapped_column(String(30), default="")
    quantity: Mapped[Decimal] = mapped_column(QTY, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    net_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    cogs_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    restock: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_srl_qty"),)

class PurchaseReturn(Base):
    __tablename__ = "purchase_returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoices.id"), nullable=False)
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    reason: Mapped[str] = mapped_column(Text, default="")
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    lines: Mapped[list["PurchaseReturnLine"]] = relationship(cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("status in ('draft','posted')", name="ck_pr_status"),)

class PurchaseReturnLine(Base):
    __tablename__ = "purchase_return_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(ForeignKey("purchase_returns.id"), nullable=False)
    invoice_line_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoice_lines.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    unit_snapshot: Mapped[str] = mapped_column(String(30), default="")
    quantity: Mapped[Decimal] = mapped_column(QTY, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(COST, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    net_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_prl_qty"),)

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    party_type: Mapped[str] = mapped_column(String(20), nullable=False)
    party_id: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    status: Mapped[str] = mapped_column(String(20), default="posted")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    reversal_of_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    allocations: Mapped[list["PaymentAllocation"]] = relationship(cascade="all, delete-orphan")
    __table_args__ = (
        CheckConstraint("party_type in ('customer','supplier')", name="ck_pay_party"),
        CheckConstraint("kind in ('receipt','payment','customer_refund','supplier_refund')", name="ck_pay_kind"),
        CheckConstraint("method in ('cash','bank')", name="ck_pay_method"),
        CheckConstraint("status in ('posted','reversed')", name="ck_pay_status"),
        CheckConstraint("amount > 0 and allocated_amount >= 0 and allocated_amount <= amount", name="ck_pay_amount"),
    )

class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"), nullable=False)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    __table_args__ = (CheckConstraint("target_type in ('sales_invoice','purchase_invoice','expense')", name="ck_alloc_target"), CheckConstraint("amount > 0", name="ck_alloc_amount"))

class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    expense_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))
    description: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(RATE, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    paid: Mapped[bool] = mapped_column(Boolean, default=True)
    method: Mapped[str] = mapped_column(String(20), default="cash")
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("amount > 0 and tax_rate >= 0", name="ck_exp_amount"), CheckConstraint("status in ('draft','posted','reversed')", name="ck_exp_status"), CheckConstraint("method in ('cash','bank')", name="ck_exp_method"))

class OtherIncome(Base):
    __tablename__ = "other_income"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    income_date: Mapped[date] = mapped_column(Date, nullable=False)
    income_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    description: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    received: Mapped[bool] = mapped_column(Boolean, default=True)
    method: Mapped[str] = mapped_column(String(20), default="cash")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("journal_entries.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (CheckConstraint("amount > 0", name="ck_inc_amount"), CheckConstraint("status in ('draft','posted','reversed')", name="ck_inc_status"), CheckConstraint("method in ('cash','bank')", name="ck_inc_method"))

class AccountMapping(Base):
    __tablename__ = "account_mappings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(80), nullable=False)
    key: Mapped[str] = mapped_column(String(120), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),)

class Attachment(Base):
    __tablename__ = "attachments"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_type: Mapped[str] = mapped_column(String(30), nullable=False)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (Index("ix_attachments_owner", "owner_type", "owner_id"), CheckConstraint("size > 0", name="ck_att_size"))
