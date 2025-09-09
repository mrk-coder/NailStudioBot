# distudio_bot/services/price_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from models.price import Service


class PriceService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_services(self):
        result = await self.session.execute(select(Service))
        return result.scalars().all()

    async def get_services_by_category(self, category: str):
        result = await self.session.execute(
            select(Service).where(Service.category == category)
        )
        return result.scalars().all()


    async def add_service(self, category: str, name: str, price: float, duration: int, description: str = "", photo_ids: list = None):
        """Добавить новую услугу"""
        service = Service(
            category=category,
            name=name,
            price=price,
            duration=duration,
            description=description,
            photo_ids=",".join(photo_ids) if photo_ids else ""
        )
        self.session.add(service)
        await self.session.commit()
        await self.session.refresh(service)
        return service
