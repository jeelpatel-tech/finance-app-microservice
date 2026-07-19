from pydantic import BaseModel
from typing import Optional

class BudgetBase(BaseModel):
    userid: int
    category: str
    amount: float
    month: int
    year: int

class BudgetCreate(BudgetBase):
    pass

class BudgetUpdate(BaseModel):
    category: Optional[str] = None
    amount: Optional[float] = None
    month: Optional[int] = None
    year: Optional[int] = None

class BudgetOut(BudgetBase):
    id: int

    class Config:
        from_attributes = True
