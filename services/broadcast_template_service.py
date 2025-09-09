# services/broadcast_template_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import update, delete
from models.broadcast_template import BroadcastTemplate

class BroadcastTemplateService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_templates(self):
        """Получить все активные шаблоны"""
        result = await self.session.execute(
            select(BroadcastTemplate).where(BroadcastTemplate.is_active == True)
        )
        return result.scalars().all()

    async def get_template_by_id(self, template_id: int):
        """Получить шаблон по ID"""
        result = await self.session.execute(
            select(BroadcastTemplate).where(BroadcastTemplate.id == template_id)
        )
        return result.scalar_one_or_none()

    async def create_template(self, name: str, text: str, photo_id: str = None):
        """Создать новый шаблон"""
        template = BroadcastTemplate(
            name=name,
            text=text,
            photo_id=photo_id
        )
        self.session.add(template)
        await self.session.commit()
        await self.session.refresh(template)
        return template

    async def update_template(self, template_id: int, **kwargs):
        """Обновить шаблон"""
        await self.session.execute(
            update(BroadcastTemplate).where(BroadcastTemplate.id == template_id).values(**kwargs)
        )
        await self.session.commit()

    async def delete_template(self, template_id: int):
        """Удалить шаблон"""
        await self.session.execute(
            delete(BroadcastTemplate).where(BroadcastTemplate.id == template_id)
        )
        await self.session.commit()
