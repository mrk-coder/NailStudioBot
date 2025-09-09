# services/excel_export_service.py
import os
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from models.appointment import Appointment
from models.user import User
from models.schedule import ScheduleSlot
from core.logging_config import logger
from collections import defaultdict


EXPORTS_DIR = Path("assets/exports")
EXPORTS_DIR.mkdir(exist_ok=True)

class ExcelExportService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def export_appointments_to_excel(self) -> str:
        """Экспорт всех записей в Excel"""
        result = await self.session.execute(select(Appointment))
        appointments = result.scalars().all()

        wb = Workbook()
        ws = wb.active
        ws.title = "Записи"

        # Заголовки
        headers = ["ID", "Клиент", "ID клиента", "Дата", "Время", "Описание", "Статус"]
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.value = header
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")

        # Данные
        for row_num, app in enumerate(appointments, 2):
            # Получаем имя пользователя
            user_result = await self.session.execute(select(User).where(User.user_id == app.user_id))
            user = user_result.scalar_one_or_none()
            full_name = user.full_name if user else "Неизвестно"
            username = f"@{user.username}" if user and user.username else ""

            ws.cell(row=row_num, column=1, value=app.id)
            ws.cell(row=row_num, column=2, value=f"{full_name} {username}".strip())
            ws.cell(row=row_num, column=3, value=app.user_id)
            ws.cell(row=row_num, column=4, value=app.date)
            ws.cell(row=row_num, column=5, value=app.time)
            ws.cell(row=row_num, column=6, value=app.description or "")
            ws.cell(row=row_num, column=7, value=app.status)

        # Автоширина
        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column].width = adjusted_width

        # Сохраняем
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = EXPORTS_DIR / f"appointments_{timestamp}.xlsx"
        try:
            wb.save(file_path)
            logger.info(f"Экспорт записей в Excel завершен: {file_path}")
            return str(file_path)
        except Exception as e:
            logger.error(f"Ошибка при сохранении Excel файла: {e}")
            raise

    async def export_statistics_to_excel(self) -> str:
        """Экспорт статистики в Excel"""
        # Получаем все записи
        appointments_result = await self.session.execute(select(Appointment))
        appointments = appointments_result.scalars().all()
        
        # Получаем всех пользователей
        users_result = await self.session.execute(select(User))
        users = users_result.scalars().all()
        
        # Получаем все слоты расписания
        slots_result = await self.session.execute(select(ScheduleSlot))
        slots = slots_result.scalars().all()

        wb = Workbook()
        
        # Лист 1: Общая статистика
        ws1 = wb.active
        ws1.title = "Общая статистика"
        
        # Заголовки
        ws1.append(["Показатель", "Значение"])
        ws1.append(["Всего клиентов", len(users)])
        ws1.append(["Всего слотов расписания", len(slots)])
        
        # Статистика по статусам записей
        status_counts = defaultdict(int)
        for app in appointments:
            status_counts[app.status] += 1
            
        ws1.append(["Всего записей", len(appointments)])
        ws1.append(["Подтверждённых", status_counts.get("confirmed", 0)])
        ws1.append(["Новых (ожидающих)", status_counts.get("pending", 0)])
        ws1.append(["Отменённых", status_counts.get("cancelled", 0)])
        ws1.append(["Выполненных", status_counts.get("completed", 0)])
        
        # Подсчет занятых и свободных слотов
        occupied_slots = sum(1 for slot in slots if not slot.is_available)
        free_slots = sum(1 for slot in slots if slot.is_available)
        
        ws1.append(["Занятых слотов", occupied_slots])
        ws1.append(["Свободных слотов", free_slots])
        
        # Статистика по месяцам (берем все записи)
        monthly_stats = defaultdict(lambda: defaultdict(int))
        for app in appointments:
            # Используем дату записи из поля date (строка в формате YYYY-MM-DD)
            try:
                app_date = datetime.strptime(app.date, "%Y-%m-%d").date()
                month_key = app_date.strftime("%Y-%m")
                monthly_stats[month_key][app.status] += 1
            except ValueError:
                # Если не удалось распарсить дату, пропускаем
                continue
        
        # Лист 2: Статистика по месяцам
        ws2 = wb.create_sheet("По месяцам")
        ws2.append(["Месяц", "Всего", "Подтверждено", "Ожидает", "Отменено", "Выполнено"])
        for month, stats in sorted(monthly_stats.items()):
            ws2.append([
                month,
                sum(stats.values()),
                stats.get("confirmed", 0),
                stats.get("pending", 0),
                stats.get("cancelled", 0),
                stats.get("completed", 0)
            ])
        
        # Лист 3: Статистика по услугам (пока просто список записей)
        ws3 = wb.create_sheet("Записи по датам")
        ws3.append(["Дата", "Время", "Клиент", "Статус", "Описание"])
        
        # Собираем данные по записям
        appointment_data = []
        for app in appointments:
            # Получаем имя клиента
            user_result = await self.session.execute(select(User).where(User.user_id == app.user_id))
            user = user_result.scalar_one_or_none()
            client_name = user.full_name if user else f"ID: {app.user_id}"
            
            appointment_data.append({
                'date': app.date,
                'time': app.time,
                'client': client_name,
                'status': app.status,
                'description': app.description or ""
            })
        
        # Сортируем по дате и времени
        appointment_data.sort(key=lambda x: (x['date'], x['time']))
        
        # Заполняем лист
        for data in appointment_data:
            ws3.append([
                data['date'],
                data['time'],
                data['client'],
                data['status'],
                data['description']
            ])
        
        # Автоширина для всех листов
        for ws in wb.worksheets:
            for col in ws.columns:
                max_length = 0
                column = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column].width = adjusted_width

        # Сохраняем
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = EXPORTS_DIR / f"statistics_{timestamp}.xlsx"
        try:
            wb.save(file_path)
            logger.info(f"Экспорт статистики в Excel завершен: {file_path}")
            return str(file_path)
        except Exception as e:
            logger.error(f"Ошибка при сохранении Excel файла статистики: {e}")
            raise

    async def export_clients_to_excel(self) -> str:
        """Экспорт информации о клиентах в Excel"""
        # Получаем всех пользователей
        users_result = await self.session.execute(select(User))
        users = users_result.scalars().all()

        # Получаем количество записей для каждого пользователя
        appointments_count_result = await self.session.execute(
            select(Appointment.user_id, func.count(Appointment.id).label('count'))
            .group_by(Appointment.user_id)
        )
        appointments_count = {row.user_id: row.count for row in appointments_count_result}

        wb = Workbook()
        ws = wb.active
        ws.title = "Клиенты"

        # Заголовки
        headers = ["ID", "Имя", "Username", "Роль", "Количество записей"]
        ws.append(headers)
        
        # Жирный шрифт для заголовков
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font = Font(bold=True)

        # Данные
        for user in users:
            ws.append([
                user.user_id,
                user.full_name,
                user.username or "",
                user.role,
                appointments_count.get(user.user_id, 0)
            ])

        # Автоширина
        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column].width = adjusted_width

        # Сохраняем
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = EXPORTS_DIR / f"clients_{timestamp}.xlsx"
        try:
            wb.save(file_path)
            logger.info(f"Экспорт клиентов в Excel завершен: {file_path}")
            return str(file_path)
        except Exception as e:
            logger.error(f"Ошибка при сохранении Excel файла клиентов: {e}")
            raise
