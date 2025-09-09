# models/scheduled_broadcast.py
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.sql import func
from . import Base

class ScheduledBroadcast(Base):
    __tablename__ = "scheduled_broadcasts"

    id = Column(Integer, primary_key=True)
    template_id = Column(Integer, ForeignKey("broadcast_templates.id"), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)  # Когда отправить
    is_sent = Column(Boolean, default=False)           # Отправлена ли уже
    is_active = Column(Boolean, default=True)          # Активна ли (можно отменить)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<ScheduledBroadcast(id={self.id}, template_id={self.template_id}, scheduled_time='{self.scheduled_time}')>"
