from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import ExpenseIn, IncomeIn, ReverseIn
from ..deps import require, client_ip
from ..audit import audit
from ..serializers import row, rows
from ..services import documents as docs
from ..idempotency import run_idempotent

router=APIRouter(tags=["expenses-income"])
@router.get("/expenses")
def list_expenses(db: Session=Depends(get_db),user: User=Depends(require("expenses.read"))):
    return [row(e)|{"account_name":db.get(Account,e.expense_account_id).name_en} for e in db.scalars(select(Expense).order_by(Expense.id.desc())).all()]
@router.post("/expenses",status_code=201)
def create_expense(data: ExpenseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("expenses.create")),idempotency_key:str|None=Header(None)):
    def call():
        e=docs.create_expense(db,user,data); audit(db,user,"expense.created","expense",e.id,{},client_ip(request)); return row(e),201
    return run_idempotent(db,f"expenses.create:{user.id}",idempotency_key,data,call)
@router.post("/expenses/{id}/post")
def post_expense(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("expenses.post")),idempotency_key:str|None=Header(None)):
    def call():
        e=docs.post_expense(db,user,id); audit(db,user,"expense.posted","expense",id,{},client_ip(request)); return row(e),200
    return run_idempotent(db,f"expenses.post:{user.id}",idempotency_key,{"id":id},call)
@router.post("/expenses/{id}/reverse")
def reverse_expense(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("expenses.reverse")),idempotency_key:str|None=Header(None)):
    def call():
        e=docs.reverse_expense(db,user,id,data.reversal_date,data.reason); audit(db,user,"expense.reversed","expense",id,data.model_dump(mode="json"),client_ip(request)); return row(e),200
    return run_idempotent(db,f"expenses.reverse:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
@router.get("/income")
def list_income(db: Session=Depends(get_db),user: User=Depends(require("income.read"))):
    return [row(i)|{"account_name":db.get(Account,i.income_account_id).name_en} for i in db.scalars(select(OtherIncome).order_by(OtherIncome.id.desc())).all()]
@router.post("/income",status_code=201)
def create_income(data: IncomeIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("income.create")),idempotency_key:str|None=Header(None)):
    def call():
        i=docs.create_income(db,user,data); audit(db,user,"income.created","other_income",i.id,{},client_ip(request)); return row(i),201
    return run_idempotent(db,f"income.create:{user.id}",idempotency_key,data,call)
@router.post("/income/{id}/post")
def post_income(id:int,request: Request,db: Session=Depends(get_db),user: User=Depends(require("income.post")),idempotency_key:str|None=Header(None)):
    def call():
        i=docs.post_income(db,user,id); audit(db,user,"income.posted","other_income",id,{},client_ip(request)); return row(i),200
    return run_idempotent(db,f"income.post:{user.id}",idempotency_key,{"id":id},call)
@router.post("/income/{id}/reverse")
def reverse_income(id:int,data: ReverseIn,request: Request,db: Session=Depends(get_db),user: User=Depends(require("income.reverse")),idempotency_key:str|None=Header(None)):
    def call():
        i=docs.reverse_income(db,user,id,data.reversal_date,data.reason); audit(db,user,"income.reversed","other_income",id,data.model_dump(mode="json"),client_ip(request)); return row(i),200
    return run_idempotent(db,f"income.reverse:{user.id}",idempotency_key,{"id":id,**data.model_dump(mode="json")},call)
