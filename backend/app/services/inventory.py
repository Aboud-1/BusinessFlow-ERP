from decimal import Decimal
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import *
from .accounting import money, qty, cost, create_journal

def balance(db: Session, product_id: int, lock=False) -> InventoryBalance:
    q = select(InventoryBalance).where(InventoryBalance.product_id==product_id)
    if lock: q = q.with_for_update()
    b = db.scalar(q)
    if not b:
        b = InventoryBalance(product_id=product_id, quantity=0, total_value=0, average_cost=0)
        db.add(b); db.flush()
        if lock: db.refresh(b, with_for_update=True)
    return b

def wh_stock(db: Session, product_id: int, warehouse_id: int, lock=False) -> WarehouseStock:
    q = select(WarehouseStock).where(WarehouseStock.product_id==product_id, WarehouseStock.warehouse_id==warehouse_id)
    if lock: q = q.with_for_update()
    s = db.scalar(q)
    if not s:
        s = WarehouseStock(product_id=product_id, warehouse_id=warehouse_id, quantity=0)
        db.add(s); db.flush()
        if lock: db.refresh(s, with_for_update=True)
    return s

def check_active(product: Product, warehouse: Warehouse):
    if not product.is_active: raise HTTPException(409, "Product is inactive")
    if not warehouse.is_active: raise HTTPException(409, "Warehouse is inactive")

def stock_in(db: Session, user: User, product_id: int, warehouse_id: int, quantity, unit_cost, reference_type: str, reference_id: int | None, journal_id: int | None, note="", update_avg=True) -> StockMovement:
    p = db.get(Product, product_id); w = db.get(Warehouse, warehouse_id); check_active(p,w)
    qn = qty(quantity); uc = cost(unit_cost)
    if qn <= 0 or uc < 0: raise HTTPException(400, "Invalid stock-in values")
    b = balance(db, product_id, lock=True); s = wh_stock(db, product_id, warehouse_id, lock=True)
    total = money(qn * uc)
    old_q = Decimal(b.quantity); old_v = Decimal(b.total_value)
    b.quantity = old_q + qn; b.total_value = old_v + total
    if update_avg:
        b.average_cost = cost(b.total_value / b.quantity) if b.quantity else Decimal(0)
    b.updated_at = datetime.utcnow(); s.quantity = Decimal(s.quantity) + qn
    m = StockMovement(product_id=product_id, warehouse_id=warehouse_id, direction="in", quantity=qn, unit_cost=uc, total_cost=total, reference_type=reference_type, reference_id=reference_id, journal_entry_id=journal_id, note=note, created_by=user.id)
    db.add(m); db.flush(); return m

def stock_out(db: Session, user: User, product_id: int, warehouse_id: int, quantity, reference_type: str, reference_id: int | None, journal_id: int | None, note="", unit_cost_override=None) -> StockMovement:
    p = db.get(Product, product_id); w = db.get(Warehouse, warehouse_id); check_active(p,w)
    qn = qty(quantity)
    if qn <= 0: raise HTTPException(400, "Invalid stock-out quantity")
    b = balance(db, product_id, lock=True); s = wh_stock(db, product_id, warehouse_id, lock=True)
    if Decimal(s.quantity) < qn or Decimal(b.quantity) < qn: raise HTTPException(409, "Insufficient stock")
    uc = cost(unit_cost_override) if unit_cost_override is not None else Decimal(b.average_cost)
    total = money(qn * uc)
    if Decimal(b.quantity) == qn: total = Decimal(b.total_value)
    if total > Decimal(b.total_value): raise HTTPException(409, "Stock value would become negative")
    b.quantity = Decimal(b.quantity) - qn; b.total_value = Decimal(b.total_value) - total
    b.average_cost = cost(b.total_value / b.quantity) if b.quantity else Decimal(0)
    b.updated_at = datetime.utcnow(); s.quantity = Decimal(s.quantity) - qn
    m = StockMovement(product_id=product_id, warehouse_id=warehouse_id, direction="out", quantity=qn, unit_cost=uc, total_cost=total, reference_type=reference_type, reference_id=reference_id, journal_entry_id=journal_id, note=note, created_by=user.id)
    db.add(m); db.flush(); return m

def transfer(db: Session, user: User, product_id: int, from_id: int, to_id: int, quantity, note=""):
    if from_id == to_id: raise HTTPException(400, "Source and destination must differ")
    p = db.get(Product, product_id); wf = db.get(Warehouse, from_id); wt = db.get(Warehouse, to_id)
    if not p or not wf or not wt: raise HTTPException(404, "Product or warehouse not found")
    check_active(p,wf); check_active(p,wt)
    qn = qty(quantity)
    if qn <= 0: raise HTTPException(400, "Quantity must be positive")
    b = balance(db, product_id, lock=True)
    sf = wh_stock(db, product_id, from_id, lock=True); st = wh_stock(db, product_id, to_id, lock=True)
    if Decimal(sf.quantity) < qn: raise HTTPException(409, "Insufficient stock in source warehouse")
    uc = Decimal(b.average_cost); total = money(qn*uc)
    sf.quantity = Decimal(sf.quantity)-qn; st.quantity = Decimal(st.quantity)+qn
    ref = next_transfer_ref(db)
    for wh, direction in ((from_id,"out"),(to_id,"in")):
        db.add(StockMovement(product_id=product_id, warehouse_id=wh, direction=direction, quantity=qn, unit_cost=uc, total_cost=total, reference_type="transfer", reference_id=ref, note=note, created_by=user.id))
    db.flush()
    return {"product_id":product_id,"from_warehouse_id":from_id,"to_warehouse_id":to_id,"quantity":str(qn),"unit_cost":str(uc),"total_cost":str(total),"reference_id":ref}

def next_transfer_ref(db):
    from .accounting import next_number
    n = next_number(db,"TRF")
    return int(n.split("-")[1])

def adjustment(db: Session, user: User, product_id: int, warehouse_id: int, quantity, direction: str, unit_cost, reason: str, entry_date):
    qn = qty(quantity)
    if qn <= 0: raise HTTPException(400, "Quantity must be positive")
    if direction == "in":
        uc = cost(unit_cost)
        total = money(qn*uc)
        je = create_journal(db,user,entry_date,f"Inventory increase: {reason}",[{"key":"inventory","debit":total},{"key":"inventory_adjustment","credit":total}],reference_type="stock_adjustment",source_module="inventory")
        m = stock_in(db,user,product_id,warehouse_id,qn,uc,"adjustment",je.id,je.id,reason)
    else:
        b = balance(db, product_id, lock=True)
        uc = cost(unit_cost) if unit_cost is not None else Decimal(b.average_cost)
        total = money(qn*uc)
        je = create_journal(db,user,entry_date,f"Inventory decrease: {reason}",[{"key":"inventory_adjustment","debit":total},{"key":"inventory","credit":total}],reference_type="stock_adjustment",source_module="inventory")
        m = stock_out(db,user,product_id,warehouse_id,qn,"adjustment",je.id,je.id,reason,unit_cost_override=uc)
    return {"movement_id":m.id,"journal_entry_id":je.id,"quantity":str(m.quantity),"total_cost":str(m.total_cost)}
