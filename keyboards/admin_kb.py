# keyboards/admin_kb.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def get_admin_panel():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Управление записями", callback_data="admin_appointments")],
        [InlineKeyboardButton(text="⏰ Управление расписанием", callback_data="admin_schedule")],
        [InlineKeyboardButton(text="💎 Управление прайс-листом", callback_data="admin_price")],
        [InlineKeyboardButton(text="📤 Выгрузить в Excel", callback_data="admin_export")],
        [InlineKeyboardButton(text="📢 Рассылка", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_main")]
    ])
    
# def get_back_to_admin():
    # return InlineKeyboardMarkup(inline_keyboard=[
        # [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    # ])
def get_back_to_admin(menu: str = "admin_panel"):
    """Кнопка 'Назад' в админ-панель с указанием меню"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data=menu)]
    ])
