from pydantic import BaseModel
from datetime import date
from typing import Optional

class ExpenseBase(BaseModel):
    category: str
    ispaid: bool
    userid: int

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseUpdate(BaseModel):
    category: Optional[str] = None
    ispaid: Optional[bool] = None
    userid: Optional[int] = None

class ExpenseOut(ExpenseBase):
    id: int
    user_name: Optional[str] = None

    class Config:
        from_attributes = True
