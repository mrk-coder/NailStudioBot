# distudio_bot/keyboards/inline_kb.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import date
from core.utils import format_date


def get_dates_keyboard(dates: list) -> InlineKeyboardMarkup:
    """Генерирует инлайн-клавиатуру с датами"""
    buttons = []
    for d in dates:
        btn = InlineKeyboardButton(
            text=format_date(d),
            callback_data=f"date_{d.isoformat()}"
        )
        buttons.append([btn])

    # Кнопка "Назад"
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_times_keyboard(times: list) -> InlineKeyboardMarkup:
    """Генерирует клавиатуру с временными слотами"""
    buttons = []
    for slot in times:
        time_str = slot["time"]
        btn = InlineKeyboardButton(
            text=f"⏰ {time_str}",
            callback_data=f"time_{time_str}"
        )
        buttons.append([btn])

    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_dates")])
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_skip_photos_button():
    """Кнопка 'Пропустить фото'"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ Пропустить", callback_data="skip_photos")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
    ])
    
    
def get_price_categories_keyboard():
    """Клавиатура с категориями услуг"""
    categories = [
        ("💅 Наращивание", "cat_extension"),
        ("🔧 Коррекция", "cat_correction"),
        ("🎨 Дизайн", "cat_design"),
        ("❌ Отмена", "cancel_appointment")
    ]
    buttons = [[InlineKeyboardButton(text=text, callback_data=cb)] for text, cb in categories]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
