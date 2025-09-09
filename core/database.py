# distudio_bot/core/database.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from .config import config

# === Импортируем Base и все модели ДО создания engine ===
from models import Base, User, Appointment, ScheduleSlot, Service
from models.broadcast_template import BroadcastTemplate
from models.scheduled_broadcast import ScheduledBroadcast

# Теперь создаём движок
engine = create_async_engine(config.DATABASE_URL, echo=False)

AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Создаём все таблицы (если их нет)
# В production лучше использовать Alembic, но для старта — подойдёт
async def init_models():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def get_db_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
