# distudio_bot/models/user.py
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP
from sqlalchemy.orm import relationship
from . import Base  # Используем единый Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, unique=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    username = Column(String(255))
    role = Column(String(50), default="user")
    registered_at = Column(TIMESTAMP, server_default="CURRENT_TIMESTAMP")

    # Обратная связь с записями
    appointments = relationship("Appointment", back_populates="user", uselist=True)
