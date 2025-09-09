# distudio_bot/services/backup_service.py
import shutil
import asyncio
from pathlib import Path
from datetime import datetime
from aiogram import Bot
from core.config import config
from core.logging_config import logger


BACKUPS_DIR = Path("backups")
BACKUPS_DIR.mkdir(exist_ok=True)
DB_FILE = "database/db.sqlite3"
LAST_BACKUP_FILE = "backups/.last_backup"  # Хранит timestamp последнего бэкапа


class BackupService:
    def __init__(self, bot: Bot):
        self.bot = bot

    async def create_backup(self) -> str:
        """Создаёт резервную копию БД"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = BACKUPS_DIR / f"backup_{timestamp}.sqlite3"

        try:
            # Копируем файл БД
            shutil.copy2(DB_FILE, backup_path)
            logger.info(f"✅ Резервная копия создана: {backup_path}")
            return str(backup_path)
        except Exception as e:
            logger.error(f"❌ Ошибка при создании бэкапа: {e}")
            raise

    async def send_backup_to_developer(self, backup_path: str):
        """Отправляет бэкап разработчику"""
        try:
            for dev_id in config.DEV_IDS:
                try:
                    await self.bot.send_document(
                        chat_id=dev_id,
                        document=FSInputFile(backup_path),
                        caption=f"📦 Автоматический бэкап БД\n🕒 {datetime.now().strftime('%d.%m.%Y %H:%M')}"
                    )
                    logger.info(f"📤 Бэкап отправлен разработчику {dev_id}")
                except Exception as e:
                    logger.error(f"❌ Не удалось отправить бэкап разработчику {dev_id}: {e}")
        except Exception as e:
            logger.error(f"Ошибка при отправке бэкапа: {e}")

    async def is_allowed_to_backup(self) -> bool:
        """Проверяет, можно ли делать бэкап (раз в 6 часов)"""
        last_backup_file = Path(LAST_BACKUP_FILE)
        if not last_backup_file.exists():
            return True

        try:
            timestamp = float(last_backup_file.read_text())
            if datetime.now().timestamp() - timestamp < 6 * 3600:  # 6 часов
                return False
        except:
            return True
        return True

    async def update_last_backup_time(self):
        """Сохраняет время последнего бэкапа"""
        Path(LAST_BACKUP_FILE).write_text(str(datetime.now().timestamp()))

    async def auto_backup_loop(self):
        """Фоновая задача: ежедневный бэкап в 02:00"""
        logger.info("⏰ Сервис резервного копирования запущен (ежедневно в 02:00)")

        while True:
            now = datetime.now()
            # Следующая 02:00
            next_run = now.replace(hour=2, minute=0, second=0, microsecond=0)
            if now >= next_run:
                next_run += timedelta(days=1)

            sleep_seconds = (next_run - now).total_seconds()
            logger.info(f"⏳ Следующий автоматический бэкап в {next_run.strftime('%d.%m.%Y %H:%M')}")

            await asyncio.sleep(sleep_seconds)

            # Проверяем, разрешён ли бэкап
            if not await self.is_allowed_to_backup():
                logger.warning("⏳ Бэкап пропущен: слишком частый вызов")
                continue

            try:
                backup_path = await self.create_backup()
                await self.send_backup_to_developer(backup_path)
                await self.update_last_backup_time()
            except Exception as e:
                logger.error(f"❌ Ошибка в автоматическом бэкапе: {e}")

    async def manual_backup(self, user_id: int):
        """Ручной бэкап по команде /backup"""
        if user_id not in config.DEV_IDS:
            logger.warning(f"Попытка ручного бэкапа от не-разработчика: {user_id}")
            return "❌ Доступ запрещён. Только разработчик может запускать бэкап."

        if not await self.is_allowed_to_backup():
            return "⏳ Бэкап можно запускать не чаще раза в 6 часов."

        try:
            backup_path = await self.create_backup()
            await self.send_backup_to_developer(backup_path)
            await self.update_last_backup_time()
            return f"✅ Ручной бэкап создан и отправлен разработчику.\n📁 {backup_path}"
        except Exception as e:
            logger.error(f"❌ Ошибка при ручном бэкапе: {e}")
            return "❌ Не удалось создать бэкап."
