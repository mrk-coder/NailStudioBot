# services/notification_service.py
import asyncio
from datetime import datetime, timedelta
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from models.appointment import Appointment
from models.user import User
from core.logging_config import logger
from core.database import get_db_session
from models.scheduled_broadcast import ScheduledBroadcast
from services.scheduled_broadcast_service import ScheduledBroadcastService
from services.broadcast_template_service import BroadcastTemplateService


class NotificationService:
    def __init__(self, bot: Bot, session: AsyncSession = None):
        self.bot = bot
        self._external_session = session  # Может быть None
        self.delay = 0.05  # 50ms между сообщениями — безопасно

    async def _get_session(self):
        """Получает сессию: либо внешнюю, либо новую"""
        if self._external_session:
            yield self._external_session
        else:
            async for session in get_db_session():
                yield session
                break

    async def broadcast(self, message_text: str, media_type: str = None, media_id: str = None) -> dict:
        """
        Массовая рассылка всем пользователям
        :return: статистика {sent, failed, total}
        """
        # Убедимся, что message_text - это строка
        if not isinstance(message_text, str):
            message_text = str(message_text) if message_text is not None else ""

        stats = {"sent": 0, "failed": 0, "total": 0}

        async for session in self._get_session():
            result = await session.execute(select(User))
            users = result.scalars().all()
            stats["total"] = len(users)

            for user in users:
                try:
                    if media_type == "photo" and media_id:
                        # Убедимся, что caption - строка
                        caption_text = message_text if isinstance(message_text, str) else str(message_text) if message_text else ""
                        await self.bot.send_photo(chat_id=user.user_id, photo=media_id, caption=caption_text)
                    else:
                        # Убедимся, что text - строка
                        msg_text = message_text if isinstance(message_text, str) else str(message_text) if message_text else ""
                        await self.bot.send_message(chat_id=user.user_id, text=msg_text)

                    stats["sent"] += 1
                    logger.info(f"Рассылка: сообщение отправлено {user.user_id}")

                except Exception as e:
                    error_msg = str(e).lower()
                    if "blocked" in error_msg or "deactivated" in error_msg or "not found" in error_msg:
                        logger.warning(f"Пользователь {user.user_id} заблокировал бота или неактивен")
                    else:
                        logger.error(f"Ошибка при отправке {user.user_id}: {e}")
                    stats["failed"] += 1

                # Антиспам задержка
                await asyncio.sleep(self.delay)
            break

        return stats

    async def send_reminders(self):
        """Отправляет напоминания за 24 часа до записи"""
        async for session in self._get_session():
            now = datetime.now()
            target_time_start = (now + timedelta(hours=23, minutes=50)).strftime("%H:%M")
            target_time_end = (now + timedelta(hours=24, minutes=10)).strftime("%H:%M")
            target_date = (now + timedelta(days=1)).strftime("%Y-%m-%d")

            logger.info(f"🔍 Проверка записей на напоминания: {target_date} {target_time_start}–{target_time_end}")

            result = await session.execute(
                select(Appointment).where(
                    Appointment.date == target_date,
                    Appointment.time >= target_time_start,
                    Appointment.time <= target_time_end,
                    Appointment.status == "confirmed"
                )
            )
            appointments = result.scalars().all()

            for app in appointments:
                try:
                    # Получаем пользователя
                    user_result = await session.execute(
                        select(User).where(User.user_id == app.user_id)
                    )
                    user = user_result.scalar_one_or_none()
                    if not user:
                        continue

                    message = (
                        f"🔔 <b>Напоминание о записи</b>\n\n"
                        f"Вы записаны на завтра:\n"
                        f"📅 {app.date}\n"
                        f"⏰ {app.time}\n"
                        f"💬 {app.description or 'Без описания'}\n\n"
                        f"Пожалуйста, приходите вовремя! 💅"
                    )
                    await self.bot.send_message(user.user_id, message)
                    logger.info(f"Напоминание отправлено пользователю {user.user_id}, запись #{app.id}")

                except Exception as e:
                    logger.error(f"Не удалось отправить напоминание {app.user_id}: {e}")
            break

    async def send_scheduled_broadcasts(self):
        """Отправляет запланированные рассылки"""
        async for session in self._get_session():
            scheduled_service = ScheduledBroadcastService(session)
            # Получаем рассылки, которые нужно отправить (до текущего времени)
            upcoming = await scheduled_service.get_upcoming_broadcasts(datetime.now())
            
            for broadcast in upcoming:
                try:
                    # Получаем шаблон
                    template_service = BroadcastTemplateService(session)
                    template = await template_service.get_template_by_id(broadcast.template_id)
                    
                    if not template:
                        logger.warning(f"Шаблон {broadcast.template_id} не найден для рассылки {broadcast.id}")
                        continue
                    
                    # Отправляем рассылку
                    stats = await self.broadcast(
                        message_text=template.text,
                        media_type="photo" if template.photo_id else None,
                        media_id=template.photo_id
                    )
                    
                    # Помечаем как отправленную
                    await scheduled_service.mark_as_sent(broadcast.id)
                    
                    logger.info(
                        f"Запланированная рассылка {broadcast.id} отправлена. "
                        f"Всего: {stats['total']}, Успешно: {stats['sent']}, Ошибки: {stats['failed']}"
                    )
                    
                except Exception as e:
                    logger.error(f"Ошибка при отправке запланированной рассылки {broadcast.id}: {e}")
            break
            
    async def start_reminder_loop(self):
        """Фоновый цикл проверки напоминаний каждые 5 минут"""
        logger.info("⏰ Сервис напоминаний запущен (проверка каждые 5 минут)")

        while True:
            try:
                await self.send_reminders()
                await asyncio.sleep(300)  # 5 минут
            except Exception as e:
                logger.error(f"Ошибка в цикле напоминаний: {e}")
                await asyncio.sleep(300)
