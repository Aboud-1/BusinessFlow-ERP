from fastapi import Query, APIRouter, Depends, Request, Header
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import AdjustmentIn, TransferIn, OpeningStockIn
from ..services import documents as docs
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import row, rows, clean
from ..services import inventory as inv
from ..idempotency import run_idempotent

router=APIRouter(prefix="/inventory",tags=["inventory"])
@router.get("/balances")
def balances(db: Session=Depends(get_db), user: User=Depends(require("inventory.read"))):
    out=[]
    for b in db.scalars(select(InventoryBalance).order_by(InventoryBalance.product_id)).all():
        p=db.get(Product,b.product_id)
        ws=db.scalars(select(WarehouseStock).where(WarehouseStock.product_id==b.product_id)).all()
        out.append(row(b)|{"sku":p.sku,"product_name":p.name,"unit":p.unit,"reorder_level":str(p.reorder_level),"warehouses":[{"warehouse_id":s.warehouse_id,"quantity":str(s.quantity)} for s in ws]})
    return out
@router.get("/movements")
def movements(product_id:int|None=None,page:int=Query(1,ge=1,le=100000),page_size:int=Query(100,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("inventory.read"))):
    stmt=select(StockMovement)
    if product_id: stmt=stmt.where(StockMovement.product_id==product_id)
    items=db.scalars(stmt.order_by(StockMovement.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return [row(m)|{"product_name":db.get(Product,m.product_id).name,"warehouse_name":db.get(Warehouse,m.warehouse_id).name} for m in items]
@router.get("/low-stock")
def low_stock(db: Session=Depends(get_db), user: User=Depends(require("inventory.read"))):
    out=[]
    for p in db.scalars(select(Product).where(Product.is_active==True)).all():
        b=db.get(InventoryBalance,p.id)
        if b and b.quantity<=p.reorder_level: out.append(row(p)|{"quantity":str(b.quantity)})
    return out
@router.post("/adjustments",status_code=201)
def adjust(data: AdjustmentIn, request: Request, db: Session=Depends(get_db), user: User=Depends(require("inventory.adjust")), idempotency_key: str|None=Header(None)):
    def call():
        r=inv.adjustment(db,user,data.product_id,data.warehouse_id,data.quantity,data.direction,data.unit_cost,data.reason,data.entry_date)
        audit(db,user,"inventory.adjusted","product",data.product_id,data.model_dump(mode="json"),client_ip(request)); return r,201
    return run_idempotent(db,f"inventory.adjust:{user.id}",idempotency_key,data,call)
@router.post("/transfers",status_code=201)
def transfer(data: TransferIn, request: Request, db: Session=Depends(get_db), user: User=Depends(require("inventory.transfer")), idempotency_key: str|None=Header(None)):
    def call():
        r=inv.transfer(db,user,data.product_id,data.from_warehouse_id,data.to_warehouse_id,data.quantity,data.note)
        audit(db,user,"inventory.transferred","product",data.product_id,data.model_dump(mode="json"),client_ip(request)); return r,201
    return run_idempotent(db,f"inventory.transfer:{user.id}",idempotency_key,data,call)
@router.post("/opening-stock",status_code=201)
def opening_stock(data: OpeningStockIn, request: Request, db: Session=Depends(get_db), user: User=Depends(require("inventory.adjust")), idempotency_key: str|None=Header(None)):
    def call():
        out=docs.opening_stock(db,user,data); audit(db,user,"inventory.opening_stock","warehouse",data.warehouse_id,out,client_ip(request)); return out,201
    return run_idempotent(db,f"inventory.opening:{user.id}",idempotency_key,data,call)
