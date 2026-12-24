from datetime import date
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Literal
import re
from pydantic import field_validator, model_validator

class In(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Login(In):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
class UserCreate(In):
    email: EmailStr
    name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=10, max_length=200)
    role: Literal["admin","manager","sales","inventory","accountant","purchasing"]
class UserUpdate(In):
    name: str | None = None
    role: Literal["admin","manager","sales","inventory","accountant","purchasing"] | None = None
    is_active: bool | None = None
class PasswordChange(In):
    current_password: str
    new_password: str = Field(min_length=10, max_length=200)
class CategoryIn(In):
    name: str = Field(min_length=1, max_length=150)
    is_active: bool = True
class WarehouseIn(In):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=150)
    location: str = ""
    is_active: bool = True
class ProductIn(In):
    sku: str = Field(min_length=1, max_length=60)
    barcode: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category_id: int | None = None
    unit: str = "pcs"
    sale_price: Decimal = Field(ge=0)
    purchase_cost: Decimal = Field(ge=0)
    tax_rate: Decimal = Field(ge=0, le=100, default=Decimal(0))
    reorder_level: Decimal = Field(ge=0, default=Decimal(0))
    is_active: bool = True
    @field_validator("barcode")
    @classmethod
    def _barcode(cls, v):
        v = (v or "").strip()
        return v or None   # empty string -> NULL so the UNIQUE constraint only applies to real barcodes
class PartyIn(In):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=200)
    email: str = ""
    phone: str = ""
    address: str = ""
    is_active: bool = True
class CustomerIn(PartyIn):
    tax_number: str = Field(default="", max_length=60)
    credit_limit: Decimal = Field(default=Decimal(0), ge=0)
    payment_terms_days: int = Field(default=0, ge=0, le=3650)
class SupplierIn(PartyIn):
    supplier_type: Literal["local","foreign"] = "local"
    country: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    tax_number: str = Field(default="", max_length=60)
    default_currency: str = Field(default="", max_length=3)
    payment_terms_days: int = Field(default=0, ge=0, le=3650)
    @field_validator("default_currency")
    @classmethod
    def _cur(cls, v):
        v = v.strip().upper()
        if v and not re.fullmatch(r"[A-Z]{3}", v): raise ValueError("Currency must be a 3-letter ISO code")
        return v
class SalesLine(In):
    product_id: int
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    discount_percent: Decimal = Field(ge=0, le=100, default=Decimal(0))
    tax_rate: Decimal = Field(ge=0, le=100, default=Decimal(0))
class PurchaseLine(In):
    product_id: int
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)   # in the invoice currency
    tax_rate: Decimal = Field(ge=0, le=100, default=Decimal(0))
class SalesInvoiceIn(In):
    customer_id: int
    warehouse_id: int
    invoice_date: date
    due_date: date | None = None
    note: str = ""
    lines: list[SalesLine] = Field(min_length=1, max_length=200)
class LandedCostIn(In):
    cost_type: Literal["freight","insurance","customs","clearance","other"]
    description: str = Field(default="", max_length=200)
    amount: Decimal = Field(ge=0)
    in_base_currency: bool = False       # False: amount is in the invoice currency; True: already in company currency
    paid_from: Literal["cash","bank","accrued"] = "accrued"
class ImportInfoIn(In):
    origin_country: str = Field(default="", max_length=80)
    shipping_country: str = Field(default="", max_length=80)
    loading_port: str = Field(default="", max_length=120)
    discharge_port: str = Field(default="", max_length=120)
    shipping_company: str = Field(default="", max_length=120)
    bill_of_lading: str = Field(default="", max_length=60)
    container_no: str = Field(default="", max_length=60)
    customs_declaration_no: str = Field(default="", max_length=60)
    shipping_date: date | None = None
    arrival_date: date | None = None
class PurchaseInvoiceIn(In):
    supplier_id: int
    warehouse_id: int
    invoice_date: date
    due_date: date | None = None
    note: str = ""
    currency: str = Field(default="", max_length=3)          # "" = company currency
    exchange_rate: Decimal = Field(default=Decimal(1), gt=0, le=Decimal("1000000000"))
    supplier_invoice_no: str = Field(default="", max_length=60)
    import_info: ImportInfoIn | None = None                   # present => import document
    costs: list[LandedCostIn] = Field(default_factory=list, max_length=20)
    lines: list[PurchaseLine] = Field(min_length=1, max_length=200)
    @field_validator("currency")
    @classmethod
    def _cur(cls, v):
        v = v.strip().upper()
        if v and not re.fullmatch(r"[A-Z]{3}", v): raise ValueError("Currency must be a 3-letter ISO code")
        return v
    @model_validator(mode="after")
    def _import_needs_reference(self):
        if self.import_info and not self.supplier_invoice_no.strip(): raise ValueError("Supplier invoice number is required for import documents")
        return self
class OpeningLine(In):
    product_id: int
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
class OpeningStockIn(In):
    warehouse_id: int
    entry_date: date
    reference: str = Field(default="", max_length=60)
    lines: list[OpeningLine] = Field(min_length=1, max_length=500)
class AttachmentIn(In):
    owner_type: Literal["purchase_invoice","sales_invoice","payment","expense","income"]
    owner_id: int
    filename: str = Field(min_length=1, max_length=255)
    content_type: Literal["application/pdf","image/png","image/jpeg"]
    data_base64: str = Field(min_length=4, max_length=4_500_000)
class ReturnLine(In):
    invoice_line_id: int
    quantity: Decimal = Field(gt=0)
    restock: bool = True
class SalesReturnIn(In):
    invoice_id: int
    return_date: date
    reason: str = ""
    lines: list[ReturnLine] = Field(min_length=1, max_length=200)
class PurchaseReturnIn(In):
    invoice_id: int
    return_date: date
    reason: str = ""
    lines: list[ReturnLine] = Field(min_length=1, max_length=200)
class Allocation(In):
    target_type: Literal["sales_invoice","purchase_invoice","expense"]
    target_id: int
    amount: Decimal = Field(gt=0)
class PaymentIn(In):
    party_type: Literal["customer","supplier"]
    party_id: int
    kind: Literal["receipt","payment","customer_refund","supplier_refund"]
    method: Literal["cash","bank"]
    payment_date: date
    amount: Decimal = Field(gt=0)
    note: str = ""
    allocations: list[Allocation] = Field(default_factory=list, max_length=200)
class ExpenseIn(In):
    expense_date: date
    expense_account_id: int
    supplier_id: int | None = None
    description: str = ""
    amount: Decimal = Field(gt=0)
    tax_rate: Decimal = Field(ge=0, le=100, default=Decimal(0))
    paid: bool = True
    method: Literal["cash","bank"] = "cash"
class IncomeIn(In):
    income_date: date
    income_account_id: int
    customer_id: int | None = None
    description: str = ""
    amount: Decimal = Field(gt=0)
    received: bool = True
    method: Literal["cash","bank"] = "cash"
class JournalLineIn(In):
    account_id: int
    description: str = ""
    debit: Decimal = Field(ge=0, default=Decimal(0))
    credit: Decimal = Field(ge=0, default=Decimal(0))
    customer_id: int | None = None
    supplier_id: int | None = None
class JournalIn(In):
    entry_date: date
    description: str = Field(min_length=1)
    lines: list[JournalLineIn] = Field(min_length=2, max_length=200)
    post: bool = True
class AdjustmentIn(In):
    product_id: int
    warehouse_id: int
    quantity: Decimal = Field(gt=0)
    direction: Literal["in","out"]
    unit_cost: Decimal | None = Field(default=None, ge=0)
    reason: str = Field(min_length=1)
    entry_date: date
class TransferIn(In):
    product_id: int
    from_warehouse_id: int
    to_warehouse_id: int
    quantity: Decimal = Field(gt=0)
    note: str = ""
class AccountIn(In):
    code: str = Field(min_length=1, max_length=30)
    name_en: str = Field(min_length=1, max_length=200)
    name_ar: str = Field(min_length=1, max_length=200)
    type: Literal["asset","liability","equity","revenue","expense","cogs"]
    parent_id: int | None = None
    is_postable: bool = True
    is_active: bool = True
class MappingIn(In):
    account_id: int
class PeriodStatus(In):
    status: Literal["open","closed"]
    reason: str = Field(min_length=1)
class CompanyIn(In):
    name: str = Field(min_length=1, max_length=200)
    base_currency: str = Field(min_length=3, max_length=3)
    default_tax_rate: Decimal = Field(ge=0, le=100)
    address: str = ""
    phone: str = ""
    trade_name: str = Field(default="", max_length=200)
    commercial_registration: str = Field(default="", max_length=60)
    tax_number: str = Field(default="", max_length=60)
    country: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=255)
    logo_data: str = Field(default="", max_length=300_000)     # data URL of a small image
    confirm_currency_change: bool = False
    @field_validator("base_currency")
    @classmethod
    def _cur(cls, v):
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", v): raise ValueError("Currency must be a 3-letter ISO code")
        return v
    @field_validator("logo_data")
    @classmethod
    def _logo(cls, v):
        if v and not re.fullmatch(r"data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+", v): raise ValueError("Logo must be a base64 image data URL")
        return v
class ReverseIn(In):
    reversal_date: date
    reason: str = Field(min_length=1)
