# services/scheduled_broadcast_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import update, delete
from datetime import datetime
from models.scheduled_broadcast import ScheduledBroadcast
from models.broadcast_template import BroadcastTemplate

class ScheduledBroadcastService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_active_scheduled_broadcasts(self):
        """Получить все активные запланированные рассылки"""
        result = await self.session.execute(
            select(ScheduledBroadcast)
            .where(ScheduledBroadcast.is_active == True)
            .where(ScheduledBroadcast.is_sent == False)
            .order_by(ScheduledBroadcast.scheduled_time)
        )
        return result.scalars().all()

    async def get_scheduled_broadcast_by_id(self, broadcast_id: int):
        """Получить запланированную рассылку по ID"""
        result = await self.session.execute(
            select(ScheduledBroadcast).where(ScheduledBroadcast.id == broadcast_id)
        )
        return result.scalar_one_or_none()

    async def create_scheduled_broadcast(self, template_id: int, scheduled_time: datetime):
        """Создать новую запланированную рассылку"""
        scheduled = ScheduledBroadcast(
            template_id=template_id,
            scheduled_time=scheduled_time
        )
        self.session.add(scheduled)
        await self.session.commit()
        await self.session.refresh(scheduled)
        return scheduled

    async def cancel_scheduled_broadcast(self, broadcast_id: int):
        """Отменить запланированную рассылку"""
        await self.session.execute(
            update(ScheduledBroadcast)
            .where(ScheduledBroadcast.id == broadcast_id)
            .values(is_active=False)
        )
        await self.session.commit()

    async def mark_as_sent(self, broadcast_id: int):
        """Пометить рассылку как отправленную"""
        await self.session.execute(
            update(ScheduledBroadcast)
            .where(ScheduledBroadcast.id == broadcast_id)
            .values(is_sent=True)
        )
        await self.session.commit()

    async def get_upcoming_broadcasts(self, check_time: datetime):
        """Получить рассылки, которые нужно отправить к указанному времени"""
        result = await self.session.execute(
            select(ScheduledBroadcast)
            .where(ScheduledBroadcast.is_active == True)
            .where(ScheduledBroadcast.is_sent == False)
            .where(ScheduledBroadcast.scheduled_time <= check_time)
        )
        return result.scalars().all()
