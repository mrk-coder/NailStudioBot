# models/broadcast_template.py
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime
from sqlalchemy.sql import func  
from . import Base

class BroadcastTemplate(Base):
    __tablename__ = "broadcast_templates"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    text = Column(Text, nullable=False)
    photo_id = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())  
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now()) 

    def __repr__(self):
        return f"<BroadcastTemplate(id={self.id}, name='{self.name}')>"
