from sqlalchemy import Column, Integer, String, Boolean, BigInteger, Text
from database import Base

class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(Text, index=True)
    ispaid = Column(Boolean, nullable=False, default=False)
    userid = Column(BigInteger, nullable=True)
