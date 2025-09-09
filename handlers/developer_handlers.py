# distudio_bot/handlers/developer_handlers.py
from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from services.backup_service import BackupService
from core.utils import get_user_role
from core.logging_config import logger

router = Router()


@router.message(Command("backup"))
async def cmd_backup(message: Message):
    """Ручной запуск бэкапа — только для разработчика"""
    if get_user_role(message.from_user.id) != "developer":
        await message.answer("❌ Только разработчик может запускать бэкап.")
        return

    service = BackupService(message.bot)
    result = await service.manual_backup(message.from_user.id)
    await message.answer(result)


@router.message(Command("logs"))
async def cmd_logs(message: Message):
    """Отправляет последний файл логов разработчику"""
    if get_user_role(message.from_user.id) != "developer":
        return

    log_dir = Path("logs")
    if not log_dir.exists():
        await message.answer("❌ Папка с логами не найдена.")
        return

    log_files = list(log_dir.glob("bot_*.log"))
    if not log_files:
        await message.answer("❌ Логи отсутствуют.")
        return

    latest_log = max(log_files, key=lambda f: f.stat().st_mtime)
    try:
        await message.answer_document(
            document=FSInputFile(latest_log),
            caption=f"📄 Последние логи ({latest_log.name})"
        )
    except Exception as e:
        logger.error(f"Не удалось отправить логи: {e}")
        await message.answer("❌ Не удалось отправить файл логов.")
