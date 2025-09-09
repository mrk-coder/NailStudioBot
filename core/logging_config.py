# distudio_bot/core/logging_config.py
import logging
import os
from datetime import datetime

# Создаём папку для логов
os.makedirs("logs", exist_ok=True)

# Имя файла с датой
log_filename = f"logs/bot_{datetime.now().strftime('%Y-%m-%d')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("distudio_bot")
