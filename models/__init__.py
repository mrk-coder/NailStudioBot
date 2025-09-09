# distudio_bot/models/__init__.py

from sqlalchemy.ext.declarative import declarative_base

# Единая точка входа для Base
Base = declarative_base()

# 🔽 Добавьте эти строки:
from .user import User
from .appointment import Appointment
from .schedule import ScheduleSlot
from .price import Service
from .broadcast_template import BroadcastTemplate
from .scheduled_broadcast import ScheduledBroadcast


# Опционально: экспорт для удобства
__all__ = ["Base", "User", "Appointment", "ScheduleSlot", "Service", "BroadcastTemplate", "ScheduledBroadcast"]
