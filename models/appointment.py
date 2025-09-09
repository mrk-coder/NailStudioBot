# distudio_bot/models/appointment.py
from sqlalchemy import Column, Integer, String, TEXT, ForeignKey, TIMESTAMP
from sqlalchemy.orm import relationship
from . import Base

class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    service_id = Column(Integer, ForeignKey("services.id"))
    date = Column(String(10), nullable=False)  # формат: YYYY-MM-DD
    time = Column(String(5), nullable=False)   # формат: HH:MM
    description = Column(TEXT)
    photo_ids = Column(String(500))  # file_id через запятую
    status = Column(String(50), default="pending")  # pending, confirmed, cancelled, completed
    # Связь с пользователем
    user = relationship("User", back_populates="appointments", uselist=False)


