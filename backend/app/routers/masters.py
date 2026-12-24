from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import ProductIn, CategoryIn, WarehouseIn, PartyIn, CustomerIn, SupplierIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import row, rows

router=APIRouter(tags=["masters"])

def paginate(q,page,page_size):
    return q.offset((page-1)*page_size).limit(page_size)

@router.get("/categories")
def categories(db: Session=Depends(get_db), user: User=Depends(require("categories.read"))): return rows(db.scalars(select(Category).order_by(Category.name)).all())
@router.post("/categories",status_code=201)
def create_category(data: CategoryIn, request: Request, db: Session=Depends(get_db), user: User=Depends(require("categories.write"))):
    c=Category(**data.model_dump()); db.add(c); db.flush(); audit(db,user,"category.created","category",c.id,{},client_ip(request)); db.commit(); return row(c)
@router.patch("/categories/{id}")
def update_category(id:int,data: CategoryIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("categories.write"))):
    c=db.get(Category,id)
    if not c: raise HTTPException(404,"Not found")
    for k,v in data.model_dump().items(): setattr(c,k,v)
    audit(db,user,"category.updated","category",id,{},client_ip(request)); db.commit(); return row(c)

@router.get("/warehouses")
def warehouses(db: Session=Depends(get_db), user: User=Depends(require("warehouses.read"))): return rows(db.scalars(select(Warehouse).order_by(Warehouse.code)).all())
@router.post("/warehouses",status_code=201)
def create_warehouse(data: WarehouseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("warehouses.write"))):
    w=Warehouse(**data.model_dump()); db.add(w); db.flush(); audit(db,user,"warehouse.created","warehouse",w.id,{},client_ip(request)); db.commit(); return row(w)
@router.patch("/warehouses/{id}")
def update_warehouse(id:int,data: WarehouseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("warehouses.write"))):
    w=db.get(Warehouse,id)
    if not w: raise HTTPException(404,"Not found")
    for k,v in data.model_dump().items(): setattr(w,k,v)
    audit(db,user,"warehouse.updated","warehouse",id,{"is_active":w.is_active},client_ip(request)); db.commit(); return row(w)

@router.get("/products")
def products(q:str="",page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require("products.read"))):
    stmt=select(Product)
    if q: stmt=stmt.where(or_(Product.name.ilike(f"%{q}%"),Product.sku.ilike(f"%{q}%")))
    total=len(db.scalars(stmt).all())
    items=db.scalars(paginate(stmt.order_by(Product.id),page,page_size)).all()
    out=[]
    for p in items:
        b=db.get(InventoryBalance,p.id)
        out.append(row(p)|{"quantity":str(b.quantity) if b else "0","average_cost":str(b.average_cost) if b else "0","total_value":str(b.total_value) if b else "0"})
    return {"items":out,"total":total,"page":page,"page_size":page_size}
@router.post("/products",status_code=201)
def create_product(data: ProductIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("products.write"))):
    p=Product(**data.model_dump()); db.add(p); db.flush(); db.add(InventoryBalance(product_id=p.id,quantity=0,total_value=0,average_cost=0)); audit(db,user,"product.created","product",p.id,{},client_ip(request)); db.commit(); return row(p)
@router.patch("/products/{id}")
def update_product(id:int,data: ProductIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("products.write"))):
    p=db.get(Product,id)
    if not p: raise HTTPException(404,"Not found")
    used=db.scalar(select(StockMovement.id).where(StockMovement.product_id==id).limit(1)) or db.scalar(select(SalesInvoiceLine.id).where(SalesInvoiceLine.product_id==id).limit(1)) or db.scalar(select(PurchaseInvoiceLine.id).where(PurchaseInvoiceLine.product_id==id).limit(1))
    if used and (data.sku!=p.sku or data.unit!=p.unit): raise HTTPException(409,"Cannot change SKU/unit after use")
    for k,v in data.model_dump().items(): setattr(p,k,v)
    audit(db,user,"product.updated","product",id,{},client_ip(request)); db.commit(); return row(p)

def party_router(model, schema, prefix, read_perm, write_perm):
    r=APIRouter(prefix=prefix,tags=[prefix])
    @r.get("")
    def list_party(q:str="",page:int=Query(1,ge=1,le=100000),page_size:int=Query(50,ge=1,le=200),db: Session=Depends(get_db),user: User=Depends(require(read_perm))):
        stmt=select(model)
        if q: stmt=stmt.where(or_(model.name.ilike(f"%{q}%"),model.code.ilike(f"%{q}%")))
        total=len(db.scalars(stmt).all()); items=db.scalars(paginate(stmt.order_by(model.id),page,page_size)).all(); return {"items":rows(items),"total":total,"page":page,"page_size":page_size}
    @r.post("",status_code=201)
    def create_party(data: schema,request: Request,db: Session=Depends(get_db),user: User=Depends(require(write_perm))):
        o=model(**data.model_dump()); db.add(o); db.flush(); audit(db,user,f"{prefix}.created",prefix,o.id,{},client_ip(request)); db.commit(); return row(o)
    @r.patch("/{id}")
    def update_party(id:int,data: schema,request: Request,db: Session=Depends(get_db),user: User=Depends(require(write_perm))):
        o=db.get(model,id)
        if not o: raise HTTPException(404,"Not found")
        for k,v in data.model_dump().items(): setattr(o,k,v)
        audit(db,user,f"{prefix}.updated",prefix,id,{},client_ip(request)); db.commit(); return row(o)
    return r

customers_router=party_router(Customer,CustomerIn,"/customers","customers.read","customers.write")
suppliers_router=party_router(Supplier,SupplierIn,"/suppliers","suppliers.read","suppliers.write")
