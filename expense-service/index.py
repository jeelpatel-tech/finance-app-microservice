from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

import models
import schemas
import crud
from database import engine, get_db

import requests

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Expense Service", root_path="/expense")

USER_SERVICE_URL = "http://user-service:8001/users/"

def get_user_name(user_id: int):
    try:
        response = requests.get(f"{USER_SERVICE_URL}{user_id}", timeout=2)
        if response.status_code == 200:
            return response.json().get("name")
    except Exception:
        pass
    return "Unknown User"

@app.get("/")
def read_root():
    return {"service 1": "expense-service"}

@app.post("/expenses/", response_model=schemas.ExpenseOut, status_code=201)
def create_expense(expense: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    db_expense = crud.create_expense(db=db, expense=expense)
    db_expense.user_name = get_user_name(db_expense.userid)
    return db_expense

@app.get("/expenses/", response_model=List[schemas.ExpenseOut])
def read_expenses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    expenses = crud.get_expenses(db, skip=skip, limit=limit)
    for exp in expenses:
        exp.user_name = get_user_name(exp.userid)
    return expenses

@app.get("/expenses/{expense_id}", response_model=schemas.ExpenseOut)
def read_expense(expense_id: int, db: Session = Depends(get_db)):
    db_expense = crud.get_expense(db, expense_id=expense_id)
    if db_expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    db_expense.user_name = get_user_name(db_expense.userid)
    return db_expense

@app.put("/expenses/{expense_id}", response_model=schemas.ExpenseOut)
def update_expense(expense_id: int, expense_update: schemas.ExpenseUpdate, db: Session = Depends(get_db)):
    db_expense = crud.update_expense(db, expense_id=expense_id, expense_update=expense_update)
    if db_expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return db_expense

@app.delete("/expenses/{expense_id}", response_model=schemas.ExpenseOut)
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    db_expense = crud.delete_expense(db, expense_id=expense_id)
    if db_expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return db_expense