# distudio_bot/models/price.py
from sqlalchemy import Column, Integer, String, REAL, TEXT
from . import Base
# from sqlalchemy.orm import relationship

class Service(Base):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True)
    category = Column(String(100), nullable=False)
    name = Column(String(255), nullable=False)
    price = Column(REAL, nullable=False)
    duration = Column(Integer, nullable=False)
    description = Column(TEXT)
    photo_ids = Column(String(500), default="")
    
