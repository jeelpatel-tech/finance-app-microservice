from sqlalchemy.orm import Session
import models
import schemas

def get_budget(db: Session, budget_id: int):
    return db.query(models.Budget).filter(models.Budget.id == budget_id).first()

def get_budgets(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Budget).offset(skip).limit(limit).all()

def get_budgets_by_user(db: Session, userid: int):
    return db.query(models.Budget).filter(models.Budget.userid == userid).all()

def create_budget(db: Session, budget: schemas.BudgetCreate):
    db_budget = models.Budget(**budget.model_dump())
    db.add(db_budget)
    db.commit()
    db.refresh(db_budget)
    return db_budget

def update_budget(db: Session, budget_id: int, budget_update: schemas.BudgetUpdate):
    db_budget = get_budget(db, budget_id)
    if db_budget:
        update_data = budget_update.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_budget, key, value)
        db.commit()
        db.refresh(db_budget)
    return db_budget

def delete_budget(db: Session, budget_id: int):
    db_budget = get_budget(db, budget_id)
    if db_budget:
        db.delete(db_budget)
        db.commit()
    return db_budget
