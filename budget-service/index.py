from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

import models
import schemas
import crud
from database import engine, get_db

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Budget Service", root_path="/budget")

@app.get("/")
def read_root():
    return {"service": "budget-service"}

@app.post("/budgets/", response_model=schemas.BudgetOut, status_code=201)
def create_budget(budget: schemas.BudgetCreate, db: Session = Depends(get_db)):
    return crud.create_budget(db=db, budget=budget)

@app.get("/budgets/", response_model=List[schemas.BudgetOut])
def read_budgets(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_budgets(db, skip=skip, limit=limit)

@app.get("/budgets/{budget_id}", response_model=schemas.BudgetOut)
def read_budget(budget_id: int, db: Session = Depends(get_db)):
    db_budget = crud.get_budget(db, budget_id=budget_id)
    if db_budget is None:
        raise HTTPException(status_code=404, detail="Budget not found")
    return db_budget

@app.get("/budgets/user/{userid}", response_model=List[schemas.BudgetOut])
def read_budgets_by_user(userid: int, db: Session = Depends(get_db)):
    return crud.get_budgets_by_user(db, userid=userid)

@app.put("/budgets/{budget_id}", response_model=schemas.BudgetOut)
def update_budget(budget_id: int, budget_update: schemas.BudgetUpdate, db: Session = Depends(get_db)):
    db_budget = crud.update_budget(db, budget_id=budget_id, budget_update=budget_update)
    if db_budget is None:
        raise HTTPException(status_code=404, detail="Budget not found")
    return db_budget

@app.delete("/budgets/{budget_id}", response_model=schemas.BudgetOut)
def delete_budget(budget_id: int, db: Session = Depends(get_db)):
    db_budget = crud.delete_budget(db, budget_id=budget_id)
    if db_budget is None:
        raise HTTPException(status_code=404, detail="Budget not found")
    return db_budget
