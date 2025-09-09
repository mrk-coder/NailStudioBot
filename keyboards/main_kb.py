# keyboards/main_kb.py
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from core.utils import get_user_role

def get_main_menu(user_id: int = None):
    buttons = [
        [KeyboardButton(text="📅 Просмотр свободных окон")],
        [KeyboardButton(text="✏️ Запись на прием")],
        [KeyboardButton(text="💎 Прайс-лист с кейсами")],
        [KeyboardButton(text="ℹ️ Информация о студии")]
    ]
    
    # Если пользователь админ или разработчик - добавляем кнопку админки
    if user_id and get_user_role(user_id) in ("admin", "developer"):
        buttons.append([KeyboardButton(text="🛡️ Админ панель")])
    
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)
