# distudio_bot/database/migrations.py
import asyncio
from core.database import init_models

async def init_db():
    await init_models()
    print("✅ База данных и модели инициализированы")

if __name__ == "__main__":
    asyncio.run(init_db())
