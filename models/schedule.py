# distudio_bot/models/schedule.py
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP
from . import Base


class ScheduleSlot(Base):
    __tablename__ = "schedule"

    id = Column(Integer, primary_key=True)
    date = Column(String(10), nullable=False)  # YYYY-MM-DD
    time = Column(String(5), nullable=False)   # HH:MM
    is_available = Column(Boolean, default=True)

