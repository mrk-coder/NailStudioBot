# distudio_bot/core/config.py
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    BOT_TOKEN: str
    ADMIN_IDS: List[int] = []
    DEV_IDS: List[int] = []
    DATABASE_URL: str = "sqlite+aiosqlite:///database/db.sqlite3"
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


config = Settings()
