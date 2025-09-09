# distudio_bot/core/utils.py
from datetime import datetime, date, time
from typing import List
from aiogram.types import User as TgUser
from .config import config


def get_user_role(user_id: int) -> str:
    """Определяет роль пользователя"""
    if user_id in config.DEV_IDS:
        return "developer"
    elif user_id in config.ADMIN_IDS:
        return "admin"
    else:
        return "user"


def format_date(d: date) -> str:
    """Форматирует дату в читаемый вид"""
    return d.strftime("%d.%m.%Y")


def format_time(t: time) -> str:
    """Форматирует время"""
    return t.strftime("%H:%M")


def is_weekend(d: date) -> bool:
    """Проверяет, является ли день выходным (суббота или воскресенье)"""
    return d.weekday() >= 5


def split_text_for_telegram(text: str, max_length: int = 4096) -> List[str]:
    """Разбивает текст на части, чтобы не превысить лимит Telegram"""
    if len(text) <= max_length:
        return [text]
    parts = []
    while len(text) > max_length:
        split_at = text.rfind(" ", 0, max_length)
        if split_at == -1:
            split_at = max_length
        parts.append(text[:split_at])
        text = text[split_at:].lstrip()
    parts.append(text)
    return parts
