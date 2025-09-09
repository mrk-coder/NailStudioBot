# distudio_bot/services/schedule_service.py
from datetime import date, timedelta, datetime
from typing import List, Dict
from models.schedule import ScheduleSlot
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from core.utils import is_weekend


class ScheduleService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_available_dates(self, days_ahead: int = 14) -> List[date]:
        """Возвращает список доступных дат (не выходные, не прошедшие)"""
        available_dates = []
        today = date.today()
        for i in range(days_ahead + 1):
            current_date = today + timedelta(days=i)
            if current_date >= today and not is_weekend(current_date):
                available_dates.append(current_date)
        return available_dates

    async def get_free_slots_for_date(self, target_date: str) -> List[Dict[str, str]]:
        """Возвращает свободные слоты на указанную дату"""
        result = await self.session.execute(
            select(ScheduleSlot).where(
                ScheduleSlot.date == target_date,
                ScheduleSlot.is_available == True
            ).order_by(ScheduleSlot.time)
        )
        slots = result.scalars().all()
        return [{"time": slot.time, "date": slot.date} for slot in slots]

    async def reserve_slot(self, target_date: str, target_time: str) -> bool:
        """Бронирует слот (делает недоступным)"""
        result = await self.session.execute(
            select(ScheduleSlot).where(
                ScheduleSlot.date == target_date,
                ScheduleSlot.time == target_time,
                ScheduleSlot.is_available == True
            )
        )
        slot = result.scalar_one_or_none()
        if slot:
            slot.is_available = False
            await self.session.commit()
            return True
        return False
