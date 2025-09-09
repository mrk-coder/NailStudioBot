# distudio_bot/handlers/start.py
from aiogram import Router, F
from aiogram.types import Message, FSInputFile  # ← Добавлено
from aiogram.filters import Command

from keyboards.main_kb import get_main_menu
from core.utils import get_user_role
from core.logging_config import logger

router = Router()

# Путь к изображению
WELCOME_IMAGE_PATH = "assets/images/welcome.jpg"


# handlers/start.py
@router.message(Command("start"))
async def cmd_start(message: Message):
    user_id = message.from_user.id
    full_name = message.from_user.full_name
    username = message.from_user.username or "без юзернейма"

    role = get_user_role(user_id)
    logger.info(f"Пользователь {user_id} ({username}) запустил бота. Роль: {role}")

    try:
        # Проверяем, существует ли файл
        from pathlib import Path
        if not Path(WELCOME_IMAGE_PATH).exists():
            logger.warning(f"Файл изображения не найден: {WELCOME_IMAGE_PATH}")
            raise FileNotFoundError

        photo = FSInputFile(WELCOME_IMAGE_PATH)

        await message.answer_photo(
            photo=photo,
            caption=(
                f"💅 <b>Добро пожаловать в студию ногтевого дизайна!</b>\n\n"
                f"Привет, {full_name}! 🌸\n"
                f"Здесь ты можешь:\n"
                f"• Посмотреть свободные даты\n"
                f"• Записаться на наращивание, коррекцию или дизайн\n"
                f"• Увидеть прайс и примеры работ\n\n"
                f"Выбери действие в меню ниже 👇"
            ),
            reply_markup=get_main_menu(user_id)  # Передаем user_id
        )
    except FileNotFoundError:
        logger.error(f"Файл {WELCOME_IMAGE_PATH} не найден. Убедитесь, что он существует.")
        await message.answer(
            f"Привет, {full_name}! Добро пожаловать в студию ногтевого дизайна!\n"
            "К сожалению, изображение временно недоступно.\n"
            "Выбери действие в меню.",
            reply_markup=get_main_menu(user_id)  # Передаем user_id
        )
    except Exception as e:
        logger.error(f"Ошибка при отправке /start: {e}")
        await message.answer(
            "Произошла ошибка при загрузке приветственного сообщения. Попробуй позже.",
            reply_markup=get_main_menu(user_id)  # Передаем user_id
        )


@router.message(Command("help"))
async def cmd_help(message: Message):
    help_text = (
        "🆘 <b>Справка по боту</b>\n\n"
        "Доступные команды:\n"
        "/start — главное меню\n"
        "/help — эта справка\n\n"
        "🔹 Чтобы записаться:\n"
        "1. Нажми «Запись на прием»\n"
        "2. Выбери дату и время\n"
        "3. Пришли описание и фото (если нужно)\n"
        "4. Администратор подтвердит запись\n\n"
        "💎 Прайс-лист и примеры работ — в меню."
    )
    await message.answer(help_text)
