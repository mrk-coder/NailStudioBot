# distudio_bot/services/database_service.py (обновлённый)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from models.user import User
from models.appointment import Appointment
from models.schedule import ScheduleSlot
from models.price import Service


class DatabaseService:
    def __init__(self, session: AsyncSession):
        self.session = session

    # === Пользователи ===
    async def get_or_create_user(self, tg_user) -> User:
        result = await self.session.execute(
            select(User).where(User.user_id == tg_user.id)
        )
        user = result.scalar_one_or_none()
        if not user:
            user = User(
                user_id=tg_user.id,
                full_name=tg_user.full_name,
                username=tg_user.username or "unknown",
                role="user"
            )
            self.session.add(user)
            await self.session.commit()
            await self.session.refresh(user)
        return user

    # === Записи ===
    async def create_appointment(self, appointment_data: dict) -> Appointment:
        appointment = Appointment(**appointment_data)
        self.session.add(appointment)
        await self.session.commit()
        await self.session.refresh(appointment)
        return appointment

    async def get_appointments_by_user(self, user_id: int):
        result = await self.session.execute(
            select(Appointment).where(Appointment.user_id == user_id)
        )
        return result.scalars().all()

    async def get_pending_appointments(self):
        """Получить все заявки в статусе 'pending'"""
        result = await self.session.execute(
            select(Appointment).where(Appointment.status == "pending")
        )
        return result.scalars().all()

    async def update_appointment_status(self, appointment_id: int, status: str):
        """Обновить статус записи"""
        result = await self.session.execute(
            select(Appointment).where(Appointment.id == appointment_id)
        )
        appointment = result.scalar_one_or_none()
        if appointment:
            appointment.status = status
            await self.session.commit()
            return True
        return False

    # === Расписание ===
    async def get_free_slots_for_date(self, date_str: str):
        result = await self.session.execute(
            select(ScheduleSlot).where(
                ScheduleSlot.date == date_str,
                ScheduleSlot.is_available == True
            ).order_by(ScheduleSlot.time)
        )
        return result.scalars().all()

    # === Услуги ===
    async def get_all_services(self):
        result = await self.session.execute(select(Service))
        return result.scalars().all()
