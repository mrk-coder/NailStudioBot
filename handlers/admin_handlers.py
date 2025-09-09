# distudio_bot/handlers/admin_handlers.py
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from datetime import date, time, timedelta, datetime
import re

import matplotlib.pyplot as plt 
from io import BytesIO

# === SQLAlchemy ===
from sqlalchemy import select, update, delete, func, and_, or_  
from sqlalchemy.ext.asyncio import AsyncSession

# === Импорты FSM ===
from states.broadcast import BroadcastStates
from states.admin import SearchByIDState, AddSlotState, RemoveSlotState, AddServiceState, EditServiceState, \
    AddTemplateState, EditTemplateState, ScheduleBroadcastState

# === Сервисы ===
from services.scheduled_broadcast_service import ScheduledBroadcastService
from services.database_service import DatabaseService
from services.excel_service import ExcelExportService
from services.notification_service import NotificationService
from services.backup_service import BackupService
from services.price_service import PriceService
from core.database import get_db_session

# === Модели ===
from models.appointment import Appointment
from models.user import User
from models.schedule import ScheduleSlot
from models.price import Service
from models.broadcast_template import BroadcastTemplate

# === Утилиты ===
from core.config import config
from core.utils import get_user_role, split_text_for_telegram, format_date
from core.logging_config import logger

# === Клавиатуры ===
from keyboards.admin_kb import get_admin_panel, get_back_to_admin
from keyboards.main_kb import get_main_menu
from keyboards.inline_kb import get_price_categories_keyboard, get_dates_keyboard, get_times_keyboard, get_skip_photos_button

router = Router()

# Константа для пагинации
PAGE_SIZE = 5
SCHEDULE_PAGE_SIZE = 10

# === Команда /admin ===
@router.message(Command("admin"))
async def cmd_admin(message: Message):
    """Команда /admin"""
    user_id = message.from_user.id
    role = get_user_role(user_id)
    if role not in ("admin", "developer"):
        await message.answer("❌ У вас нет доступа к админ-панели.")
        return
    await message.answer("🛡️ <b>Административная панель</b>\nВыберите действие:", reply_markup=get_admin_panel())


# === Кнопка "🛡️ Админ панель" ===
@router.message(F.text == "🛡️ Админ панель")
async def admin_panel_button(message: Message):
    """Обработчик кнопки 'Админ панель'"""
    user_id = message.from_user.id
    role = get_user_role(user_id)
    if role not in ("admin", "developer"):
        await message.answer("❌ У вас нет доступа к админ-панели.")
        return
    await message.answer("🛡️ <b>Административная панель</b>\nВыберите действие:", reply_markup=get_admin_panel())


# === Главное меню админки ===
@router.callback_query(F.data == "admin_panel")
async def show_admin_panel(callback: CallbackQuery):
    await callback.message.edit_text("🛡️ <b>Административная панель</b>", reply_markup=get_admin_panel())
    await callback.answer()


# === Управление записями ===
@router.callback_query(F.data == "admin_appointments")
async def admin_appointments(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📬 Новые заявки", callback_data="admin_pending_0")],
        [InlineKeyboardButton(text="✅ Подтверждённые", callback_data="admin_confirmed_0")],
        [InlineKeyboardButton(text="📋 Все записи", callback_data="admin_all_appointments_0")],
        [InlineKeyboardButton(text="🔎 Поиск по ID", callback_data="admin_search_by_id")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    ])
    await callback.message.edit_text("📋 <b>Управление записями</b>", reply_markup=keyboard)
    await callback.answer()


# === Новые заявки (pending) ===
async def show_appointments_page(callback: CallbackQuery, status: str, page: int):
    """Показ страницы записей с пагинацией"""
    async for db in get_db_session():
        db_service = DatabaseService(db)
        if status == "pending":
            appointments = await db_service.get_pending_appointments()
        elif status == "confirmed":
            appointments = await db_service.get_confirmed_appointments()
        else:  # all
            appointments = await db_service.get_all_appointments()

        if not appointments:
            await callback.message.edit_text("📭 Нет записей.", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        # Пагинация
        start_idx = page * PAGE_SIZE
        end_idx = start_idx + PAGE_SIZE
        page_appointments = appointments[start_idx:end_idx]

        if not page_appointments:
            await callback.message.edit_text("📭 Нет записей на этой странице.", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        # Формируем текст
        status_text = {
            "pending": "Новые заявки",
            "confirmed": "Подтверждённые записи",
            "all": "Все записи"
        }

        text = f"📋 <b>{status_text[status]} (страница {page + 1})</b>\n\n"
        for app in page_appointments:
            # Получаем пользователя
            user_result = await db.execute(select(User).where(User.user_id == app.user_id))
            user = user_result.scalar_one_or_none()
            username = user.full_name if user else f"ID: {app.user_id}"

            text += (
                f"🆔 #{app.id} | {app.status.upper()}\n"
                f"👤 {username}\n"
                f"📅 {app.date} в {app.time}\n"
                f"📝 {app.description or 'Без описания'}\n"
                "──────────────────\n"
            )

        # Кнопки пагинации
        buttons = []
        if page > 0:
            buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_{status}_{page - 1}"))
        if end_idx < len(appointments):
            buttons.append(InlineKeyboardButton(text="Далее ➡️", callback_data=f"admin_{status}_{page + 1}"))

        nav_row = []
        if buttons:
            nav_row.append(buttons)

        nav_row.append([InlineKeyboardButton(text="↩️ Назад", callback_data="admin_appointments")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=nav_row)

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("admin_pending_"))
async def show_pending_appointments(callback: CallbackQuery):
    page_str = callback.data.split("_")[-1]
    page = int(page_str)
    await show_appointments_page(callback, "pending", page)


@router.callback_query(F.data.startswith("admin_confirmed_"))
async def show_confirmed_appointments(callback: CallbackQuery):
    page_str = callback.data.split("_")[-1]
    page = int(page_str)
    await show_appointments_page(callback, "confirmed", page)


@router.callback_query(F.data.startswith("admin_all_appointments_"))
async def show_all_appointments(callback: CallbackQuery):
    page_str = callback.data.split("_")[-1]
    page = int(page_str)
    await show_appointments_page(callback, "all", page)


# === Поиск по ID ===
@router.callback_query(F.data == "admin_search_by_id")
async def start_search_by_id(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SearchByIDState.waiting_for_id)
    await callback.message.edit_text("🔎 Введите ID записи:", reply_markup=get_back_to_admin())
    await callback.answer()


@router.message(SearchByIDState.waiting_for_id)
async def process_search_id(message: Message, state: FSMContext):
    try:
        appointment_id = int(message.text.strip())
        async for db in get_db_session():
            db_service = DatabaseService(db)
            appointment = await db_service.get_appointment_by_id(appointment_id)

            if not appointment:
                await message.answer("❌ Запись с таким ID не найдена.")
                await state.clear()
                return

            # Получаем пользователя
            user_result = await db.execute(select(User).where(User.user_id == appointment.user_id))
            user = user_result.scalar_one_or_none()
            username = user.full_name if user else f"ID: {appointment.user_id}"

            text = (
                f"🆔 Запись #{appointment.id}\n"
                f"👤 Клиент: {username}\n"
                f"📅 Дата: {appointment.date}\n"
                f"⏰ Время: {appointment.time}\n"
                f"📝 Описание: {appointment.description or 'Без описания'}\n"
                f"📊 Статус: {appointment.status}"
            )

            # Если есть фото, отправляем их
            if appointment.photo_ids:
                photo_ids = appointment.photo_ids.split(",")
                media = []
                for i, fid in enumerate(photo_ids):
                    if i == 0:
                        # Первое фото с подписью
                        media.append({"type": "photo", "media": fid, "caption": text})
                    else:
                        media.append({"type": "photo", "media": fid})

                await message.answer_media_group(media=media)
            else:
                await message.answer(text, reply_markup=get_back_to_admin())

            await state.clear()
            break
    except ValueError:
        await message.answer("❌ Неверный формат ID. Введите число.")


# === Управление расписанием: Главное меню ===
@router.callback_query(F.data == "admin_schedule")
async def admin_schedule_menu(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить слот", callback_data="schedule_add_slot")],
        [InlineKeyboardButton(text="➖ Удалить слот", callback_data="schedule_remove_slot")],
        [InlineKeyboardButton(text="📅 Посмотреть расписание", callback_data=f"schedule_view_0")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    ])
    await callback.message.edit_text("⏰ <b>Управление расписанием</b>", reply_markup=keyboard)
    await callback.answer()


# === Добавить слот ===
@router.callback_query(F.data == "schedule_add_slot")
async def schedule_add_slot_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AddSlotState.waiting_for_datetime)
    await callback.message.edit_text(
        "➕ Введите дату и время в формате:\n"
        "<code>YYYY-MM-DD HH:MM</code>\n"
        "Например: <code>2025-09-10 15:30</code>",
        reply_markup=get_back_to_admin()
    )
    await callback.answer()


@router.message(AddSlotState.waiting_for_datetime)
async def schedule_add_slot_process(message: Message, state: FSMContext):
    text = message.text.strip()
    try:
        # Разбираем ввод
        date_part, time_part = text.split(" ")
        year, month, day = map(int, date_part.split("-"))
        hour, minute = map(int, time_part.split(":"))
        date_obj = date(year, month, day)
        time_obj = time(hour, minute)

        # Проверка: разрешаем сегодняшние и будущие дни
        today = date.today()
        if date_obj < today:
            await message.answer("❌ Нельзя добавить слот в прошлое.")
            return

        # Сохраняем в БД
        async for db in get_db_session():
            schedule_service = ScheduleService(db)
            # Проверим, есть ли уже такой слот
            existing = await db.execute(
                select(ScheduleSlot).where(
                    ScheduleSlot.date == date_obj.isoformat(),
                    ScheduleSlot.time == time_obj.strftime("%H:%M")
                )
            )
            if existing.scalar_one_or_none():
                await message.answer("⚠️ Такой слот уже существует.")
                await state.clear()
                return

            # Создаём слот
            slot = ScheduleSlot(
                date=date_obj.isoformat(),
                time=time_obj.strftime("%H:%M"),
                is_available=True
            )
            db.add(slot)
            await db.commit()
            await message.answer("✅ Слот успешно добавлен!", reply_markup=get_back_to_admin())
            await state.clear()
            break
    except Exception as e:
        await message.answer("❌ Неверный формат. Попробуйте ещё раз.")
        logger.error(f"Ошибка при добавлении слота: {e}")


# === Удалить слот ===
@router.callback_query(F.data == "schedule_remove_slot")
async def schedule_remove_slot_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(RemoveSlotState.waiting_for_datetime)
    await callback.message.edit_text(
        "➖ Введите дату и время слота для удаления:\n"
        "<code>YYYY-MM-DD HH:MM</code>",
        reply_markup=get_back_to_admin()
    )
    await callback.answer()


@router.message(RemoveSlotState.waiting_for_datetime)
async def schedule_remove_slot_process(message: Message, state: FSMContext):
    text = message.text.strip()
    try:
        date_part, time_part = text.split(" ")
        year, month, day = map(int, date_part.split("-"))
        hour, minute = map(int, time_part.split(":"))
        date_obj = date(year, month, day)
        time_obj = time(hour, minute)

        async for db in get_db_session():
            result = await db.execute(
                select(ScheduleSlot).where(
                    ScheduleSlot.date == date_obj.isoformat(),
                    ScheduleSlot.time == time_obj.strftime("%H:%M")
                )
            )
            slot = result.scalar_one_or_none()
            if not slot:
                await message.answer("❌ Слот не найден.")
                await state.clear()
                return

            await db.delete(slot)
            await db.commit()
            await message.answer("✅ Слот успешно удалён!", reply_markup=get_back_to_admin())
            await state.clear()
            break
    except Exception as e:
        await message.answer("❌ Неверный формат. Попробуйте ещё раз.")
        logger.error(f"Ошибка при удалении слота: {e}")


# === Посмотреть расписание ===
@router.callback_query(F.data.startswith("schedule_view_"))
async def schedule_view(callback: CallbackQuery):
    page_str = callback.data.split("_")[-1]
    page = int(page_str)
    await show_schedule_page(callback, page)


async def show_schedule_page(callback: CallbackQuery, page: int):
    """Показ страницы расписания с пагинацией"""
    async for db in get_db_session():
        result = await db.execute(
            select(ScheduleSlot).order_by(ScheduleSlot.date, ScheduleSlot.time)
        )
        slots = result.scalars().all()

        if not slots:
            await callback.message.edit_text("📭 Расписание пусто.", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        # Пагинация
        start_idx = page * SCHEDULE_PAGE_SIZE
        end_idx = start_idx + SCHEDULE_PAGE_SIZE
        page_slots = slots[start_idx:end_idx]

        if not page_slots:
            await callback.message.edit_text("📭 Нет слотов на этой странице.", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        text = f"📅 <b>Расписание (страница {page + 1})</b>\n\n"
        current_date = None
        for slot in page_slots:
            slot_date = slot.date
            if slot_date != current_date:
                current_date = slot_date
                text += f"<b>{format_date(date.fromisoformat(slot_date))}</b>\n"

            status = "🟢" if slot.is_available else "🔴"
            text += f"  {status} {slot.time}\n"
        text += "\n🟢 — свободно | 🔴 — занято"

        # Кнопки пагинации
        buttons = []
        if page > 0:
            buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"schedule_view_{page - 1}"))
        if end_idx < len(slots):
            buttons.append(InlineKeyboardButton(text="Далее ➡️", callback_data=f"schedule_view_{page + 1}"))

        nav_row = []
        if buttons:
            nav_row.append(buttons)

        nav_row.append([InlineKeyboardButton(text="↩️ Назад", callback_data="admin_schedule")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=nav_row)

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer()
        break


# === Управление прайс-листом ===
@router.callback_query(F.data == "admin_price")
async def admin_price_menu(callback: CallbackQuery):
    """Главное меню управления прайс-листом"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить услугу", callback_data="price_add")],
        [InlineKeyboardButton(text="📋 Список услуг", callback_data="price_list_0")],
        [InlineKeyboardButton(text="✏️ Редактировать услугу", callback_data="price_edit")],
        [InlineKeyboardButton(text="🗑️ Удалить услугу", callback_data="price_delete")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    ])
    await callback.message.edit_text("💎 <b>Управление прайс-листом</b>", reply_markup=keyboard)
    await callback.answer()


# === Добавить услугу ===
@router.callback_query(F.data == "price_add")
async def price_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления услуги"""
    await state.set_state(AddServiceState.waiting_for_category)
    await callback.message.edit_text(
        "➕ <b>Добавление новой услуги</b>\n"
        "Введите категорию услуги:\n"
        "• наращивание\n"
        "• коррекция\n"
        "• дизайн",
        reply_markup=get_back_to_admin()
    )
    await callback.answer()


# === FSM States для добавления услуги ===
@router.message(AddServiceState.waiting_for_category)
async def price_add_category(message: Message, state: FSMContext):
    category = message.text.strip().lower()
    if category not in ["наращивание", "коррекция", "дизайн"]:
        await message.answer("❌ Неверная категория. Выберите из списка:\n• наращивание\n• коррекция\n• дизайн")
        return

    await state.update_data(category=category)
    await state.set_state(AddServiceState.waiting_for_name)
    await message.answer("📝 Введите название услуги:")


@router.message(AddServiceState.waiting_for_name)
async def price_add_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) > 100:
        await message.answer("❌ Название слишком длинное (макс. 100 символов)")
        return

    await state.update_data(name=name)
    await state.set_state(AddServiceState.waiting_for_price)
    await message.answer("💰 Введите цену услуги (в рублях):")


@router.message(AddServiceState.waiting_for_price)
async def price_add_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную цену (положительное число)")
        return

    await state.update_data(price=price)
    await state.set_state(AddServiceState.waiting_for_duration)
    await message.answer("⏱ Введите длительность услуги (в минутах):")


@router.message(AddServiceState.waiting_for_duration)
async def price_add_duration(message: Message, state: FSMContext):
    try:
        duration = int(message.text.strip())
        if duration <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную длительность (положительное целое число)")
        return

    await state.update_data(duration=duration)
    await state.set_state(AddServiceState.waiting_for_description)
    await message.answer("📄 Введите описание услуги (или отправьте '-' для пропуска):")


@router.message(AddServiceState.waiting_for_description)
async def price_add_description(message: Message, state: FSMContext):
    description = message.text.strip()
    if description == "-":
        description = ""

    await state.update_data(description=description)
    await state.set_state(AddServiceState.waiting_for_photos)
    await message.answer(
        "📸 Пришлите до 3 фото примеров (необязательно)\n"
        "Отправьте фото по одному или нажмите 'Пропустить'",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⏭ Пропустить", callback_data="price_skip_photos")]
        ])
    )


@router.message(AddServiceState.waiting_for_photos, F.photo)
async def price_add_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()
    photos = data.get("photos", [])

    if not isinstance(photos, list):
        photos = []

    if len(photos) >= 3:
        await message.answer("📸 Можно прикрепить не более 3 фото")
        return

    photos.append(photo_id)
    await state.update_data(photos=photos)
    await message.answer(
        f"✅ Фото {len(photos)}/3 добавлено",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Сохранить услугу", callback_data="price_save_service")],
            [InlineKeyboardButton(text="⏭ Пропустить", callback_data="price_skip_photos")]
        ])
    )


@router.callback_query(F.data == "price_skip_photos")
async def price_skip_photos(callback: CallbackQuery, state: FSMContext):
    await state.update_data(photos=[])
    await save_service(callback, state)


@router.callback_query(F.data == "price_save_service")
async def price_save_service(callback: CallbackQuery, state: FSMContext):
    await save_service(callback, state)


async def save_service(event: CallbackQuery | Message, state: FSMContext):
    """Сохранение новой услуги в БД"""
    data = await state.get_data()

    async for db in get_db_session():
        price_service = PriceService(db)
        try:
            service = await price_service.add_service(
                category=data["category"],
                name=data["name"],
                price=data["price"],
                duration=data["duration"],
                description=data.get("description", ""),
                photo_ids=data.get("photos", [])
            )
            response_text = f"✅ Услуга успешно добавлена!\n\n<b>{service.name}</b>\nКатегория: {service.category}\nЦена: {service.price} ₽\nДлительность: {service.duration} мин"

            if isinstance(event, CallbackQuery):
                await event.message.edit_text(response_text)
                await event.answer()
            else:
                await event.answer(response_text)

        except Exception as e:
            logger.error(f"Ошибка при добавлении услуги: {e}")
            if isinstance(event, CallbackQuery):
                await event.message.edit_text("❌ Ошибка при добавлении услуги")
                await event.answer()
            else:
                await event.answer("❌ Ошибка при добавлении услуги")

        await state.clear()
        break


# === Список услуг ===
@router.callback_query(F.data.startswith("price_list_"))
async def price_list_services(callback: CallbackQuery):
    """Показать список всех услуг с пагинацией"""
    page_str = callback.data.split("_")[-1]
    page = int(page_str)
    await show_services_list_page(callback, page)


async def show_services_list_page(callback: CallbackQuery, page: int):
    """Показ страницы услуг с пагинацией"""
    async for db in get_db_session():
        price_service = PriceService(db)
        services = await price_service.get_all_services()

        if not services:
            await callback.message.edit_text("❌ Прайс-лист пуст", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        # Пагинация
        start_idx = page * PAGE_SIZE
        end_idx = start_idx + PAGE_SIZE
        page_services = services[start_idx:end_idx]

        if not page_services:
            await callback.message.edit_text("❌ Нет услуг на этой странице.", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        text = f"📋 <b>Все услуги (страница {page + 1})</b>:\n\n"
        for service in page_services:
            text += f"🆔 {service.id} | <b>{service.name}</b>\n"
            text += f"Категория: {service.category}\n"
            text += f"Цена: {service.price} ₽\n"
            text += f"Длительность: {service.duration} мин\n"
            text += "──────────────────\n"

        # Кнопки пагинации
        buttons = []
        if page > 0:
            buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"price_list_{page - 1}"))
        if end_idx < len(services):
            buttons.append(InlineKeyboardButton(text="Далее ➡️", callback_data=f"price_list_{page + 1}"))

        nav_row = []
        if buttons:
            nav_row.append(buttons)

        nav_row.append([InlineKeyboardButton(text="↩️ Назад", callback_data="admin_price")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=nav_row)

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer()
        break


# === Редактировать услугу ===
@router.callback_query(F.data == "price_edit")
async def price_edit_start(callback: CallbackQuery, state: FSMContext):
    """Начало редактирования услуги"""
    async for db in get_db_session():
        price_service = PriceService(db)
        services = await price_service.get_all_services()

        if not services:
            await callback.message.edit_text("❌ Нет услуг для редактирования", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        buttons = []
        for service in services:
            buttons.append([
                InlineKeyboardButton(
                    text=f"{service.name} ({service.category})",
                    callback_data=f"price_edit_{service.id}"
                )
            ])
        buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_price")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text("✏️ Выберите услугу для редактирования:", reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("price_edit_"))
async def price_edit_service(callback: CallbackQuery, state: FSMContext):
    """Редактирование конкретной услуги"""
    service_id = int(callback.data.split("_")[2])

    async for db in get_db_session():
        result = await db.execute(select(Service).where(Service.id == service_id))
        service = result.scalar_one_or_none()

        if not service:
            await callback.message.edit_text("❌ Услуга не найдена", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        await state.update_data(editing_service_id=service_id)
        await state.set_state(EditServiceState.waiting_for_field)

        text = f"✏️ <b>Редактирование услуги:</b>\n<b>{service.name}</b>\n\n"
        text += "Выберите поле для редактирования:"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Название", callback_data="edit_field_name")],
            [InlineKeyboardButton(text="💰 Цена", callback_data="edit_field_price")],
            [InlineKeyboardButton(text="⏱ Длительность", callback_data="edit_field_duration")],
            [InlineKeyboardButton(text="📄 Описание", callback_data="edit_field_description")],
            [InlineKeyboardButton(text="📸 Фото", callback_data="edit_field_photos")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_price")]
        ])

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("edit_field_"))
async def price_edit_field(callback: CallbackQuery, state: FSMContext):
    """Выбор поля для редактирования"""
    field = callback.data.split("_")[2]
    await state.update_data(editing_field=field)

    field_names = {
        "name": "название",
        "price": "цену",
        "duration": "длительность",
        "description": "описание",
        "photos": "фото"
    }

    if field == "name":
        await state.set_state(EditServiceState.waiting_for_name)
        await callback.message.edit_text("📝 Введите новое название:")
    elif field == "price":
        await state.set_state(EditServiceState.waiting_for_price)
        await callback.message.edit_text("💰 Введите новую цену:")
    elif field == "duration":
        await state.set_state(EditServiceState.waiting_for_duration)
        await callback.message.edit_text("⏱ Введите новую длительность (в минутах):")
    elif field == "description":
        await state.set_state(EditServiceState.waiting_for_description)
        await callback.message.edit_text("📄 Введите новое описание:")
    elif field == "photos":
        await state.set_state(EditServiceState.waiting_for_photos)
        await callback.message.edit_text(
            "📸 Отправьте новые фото (до 3 шт.)\n"
            "Или нажмите 'Очистить фото' для удаления всех фото",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🗑️ Очистить фото", callback_data="edit_clear_photos")]
            ])
        )

    await callback.answer()


@router.callback_query(F.data == "edit_clear_photos")
async def price_edit_clear_photos(callback: CallbackQuery, state: FSMContext):
    """Очистка фото у услуги"""
    data = await state.get_data()
    service_id = data.get("editing_service_id")

    if not service_id:
        await callback.message.edit_text("❌ Ошибка: услуга не найдена", reply_markup=get_back_to_admin())
        await callback.answer()
        return

    async for db in get_db_session():
        try:
            result = await db.execute(select(Service).where(Service.id == service_id))
            service = result.scalar_one_or_none()

            if service:
                service.photo_ids = ""
                await db.commit()
                await callback.message.edit_text("✅ Фото успешно удалены", reply_markup=get_back_to_admin())
            else:
                await callback.message.edit_text("❌ Услуга не найдена", reply_markup=get_back_to_admin())
        except Exception as e:
            logger.error(f"Ошибка при удалении фото: {e}")
            await callback.message.edit_text("❌ Ошибка при удалении фото", reply_markup=get_back_to_admin())

        await state.clear()
        await callback.answer()
        break


# Обработчики для редактирования полей
@router.message(EditServiceState.waiting_for_name)
async def price_edit_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) > 100:
        await message.answer("❌ Название слишком длинное (макс. 100 символов)")
        return

    await update_service_field(message, state, "name", name)


@router.message(EditServiceState.waiting_for_price)
async def price_edit_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную цену (положительное число)")
        return

    await update_service_field(message, state, "price", price)


@router.message(EditServiceState.waiting_for_duration)
async def price_edit_duration(message: Message, state: FSMContext):
    try:
        duration = int(message.text.strip())
        if duration <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную длительность (положительное целое число)")
        return

    await update_service_field(message, state, "duration", duration)


@router.message(EditServiceState.waiting_for_description)
async def price_edit_description(message: Message, state: FSMContext):
    description = message.text.strip()
    await update_service_field(message, state, "description", description)


async def update_service_field(event: Message | CallbackQuery, state: FSMContext, field: str, value):
    """Обновление поля услуги"""
    data = await state.get_data()
    service_id = data.get("editing_service_id")

    if not service_id:
        if isinstance(event, Message):
            await event.answer("❌ Ошибка: услуга не найдена")
        else:
            await event.message.edit_text("❌ Ошибка: услуга не найдена", reply_markup=get_back_to_admin())
            await event.answer()
        return

    async for db in get_db_session():
        try:
            result = await db.execute(select(Service).where(Service.id == service_id))
            service = result.scalar_one_or_none()

            if service:
                setattr(service, field, value)
                await db.commit()

                if isinstance(event, Message):
                    await event.answer(f"✅ {field.capitalize()} успешно обновлено")
                    await event.answer("Главное меню:", reply_markup=get_main_menu(event.from_user.id))
                else:
                    await event.message.edit_text(f"✅ {field.capitalize()} успешно обновлено", reply_markup=get_back_to_admin())
            else:
                if isinstance(event, Message):
                    await event.answer("❌ Услуга не найдена")
                else:
                    await event.message.edit_text("❌ Услуга не найдена", reply_markup=get_back_to_admin())
        except Exception as e:
            logger.error(f"Ошибка при обновлении услуги: {e}")
            if isinstance(event, Message):
                await event.answer("❌ Ошибка при обновлении")
            else:
                await event.message.edit_text("❌ Ошибка при обновлении", reply_markup=get_back_to_admin())

        await state.clear()
        if isinstance(event, CallbackQuery):
            await event.answer()
        break


# === Удалить услугу ===
@router.callback_query(F.data == "price_delete")
async def price_delete_start(callback: CallbackQuery):
    """Начало удаления услуги"""
    async for db in get_db_session():
        price_service = PriceService(db)
        services = await price_service.get_all_services()

        if not services:
            await callback.message.edit_text("❌ Нет услуг для удаления", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        buttons = []
        for service in services:
            buttons.append([
                InlineKeyboardButton(
                    text=f"🗑️ {service.name} ({service.category})",
                    callback_data=f"price_delete_{service.id}"
                )
            ])
        buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_price")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text("🗑️ Выберите услугу для удаления:", reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("price_delete_"))
async def price_delete_confirm(callback: CallbackQuery):
    """Подтверждение удаления услуги"""
    service_id = int(callback.data.split("_")[2])

    async for db in get_db_session():
        result = await db.execute(select(Service).where(Service.id == service_id))
        service = result.scalar_one_or_none()

        if not service:
            await callback.message.edit_text("❌ Услуга не найдена", reply_markup=get_back_to_admin())
            await callback.answer()
            return

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"price_delete_confirm_{service_id}")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="price_delete")]
        ])

        text = f"❓ Вы уверены, что хотите удалить услугу?\n\n"
        text += f"<b>{service.name}</b>\n"
        text += f"Категория: {service.category}\n"
        text += f"Цена: {service.price} ₽"

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("price_delete_confirm_"))
async def price_delete_service(callback: CallbackQuery):
    """Удаление услуги"""
    service_id = int(callback.data.split("_")[3])

    async for db in get_db_session():
        try:
            # Удаляем услугу
            await db.execute(delete(Service).where(Service.id == service_id))
            await db.commit()
            await callback.message.edit_text("✅ Услуга успешно удалена", reply_markup=get_back_to_admin())
        except Exception as e:
            logger.error(f"Ошибка при удалении услуги: {e}")
            await callback.message.edit_text("❌ Ошибка при удалении услуги", reply_markup=get_back_to_admin())

        await callback.answer()
        break


# === Рассылка ===
@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Отправить рассылку", callback_data="broadcast_send")],
        [InlineKeyboardButton(text="📝 Шаблоны", callback_data="broadcast_templates")],
        [InlineKeyboardButton(text="⏰ Расписание", callback_data="broadcast_schedule")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    ])
    await callback.message.edit_text("📢 <b>Массовая рассылка</b>", reply_markup=keyboard)
    await callback.answer()


# === Отправить рассылку ===
@router.callback_query(F.data == "broadcast_send")
async def broadcast_send_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastStates.waiting_for_message)
    await callback.message.edit_text(
        "📢 <b>Отправка рассылки</b>\n"
        "Отправьте текст сообщения или текст + фото.\n"
        "⚠️ Внимание:\n"
        "• Сообщение будет отправлено всем клиентам\n"
        "• После отправки вы увидите статистику\n"
        "• Чтобы отменить — нажмите /cancel"
    )


@router.message(BroadcastStates.waiting_for_message, F.text)
async def broadcast_get_text(message: Message, state: FSMContext):
    await state.update_data(message_text=message.text, media_type=None, media_id=None)
    await ask_for_confirmation(message, state)


@router.message(BroadcastStates.waiting_for_message, F.photo)
async def broadcast_get_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(
        message_text=message.caption or "Без описания",
        media_type="photo",
        media_id=photo_id
    )
    await ask_for_confirmation(message, state)


async def ask_for_confirmation(message: Message, state: FSMContext):
    data = await state.get_data()
    text = data["message_text"]
    # Показываем предварительный просмотр
    preview_text = f"📬 <b>Предпросмотр рассылки:</b>\n\n{text}\n\n✅ Отправить всем {len(message.bot.get('user_count', []))} клиентам?"
    if data["media_type"] == "photo":
        await message.answer_photo(photo=data["media_id"], caption=preview_text)
    else:
        await message.answer(preview_text)
    # Кнопки подтверждения
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, отправить", callback_data="confirm_broadcast")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_broadcast")]
    ])
    await message.answer("Подтвердите отправку:", reply_markup=keyboard)
    await state.set_state(BroadcastStates.confirmation)


# === Подтверждение рассылки ===
@router.callback_query(BroadcastStates.confirmation, F.data == "confirm_broadcast")
async def confirm_broadcast(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    message_text = data["message_text"]
    media_type = data["media_type"]
    media_id = data["media_id"]
    await callback.message.edit_text("🔄 Рассылка начата... Это может занять несколько минут.")

    async for db in get_db_session():
        notification_service = NotificationService(callback.bot, db)
        try:
            stats = await notification_service.broadcast(
                message_text=message_text,
                media_type=media_type,
                media_id=media_id
            )

            # Итоговое сообщение
            result_text = (
                "✅ <b>Рассылка завершена</b>\n\n"
                f"📨 Всего: {stats['total']}\n"
                f"✅ Успешно: {stats['sent']}\n"
                f"❌ Ошибки: {stats['failed']}\n\n"
                f"Успешность: {int(stats['sent'] / stats['total'] * 100) if stats['total'] > 0 else 0}%"
            )
            await callback.message.answer(result_text, reply_markup=get_back_to_admin())
        except Exception as e:
            logger.error(f"Ошибка при отправке рассылки: {e}")
            await callback.message.answer("❌ Ошибка при отправке рассылки.", reply_markup=get_back_to_admin())

        await state.clear()
        await callback.answer()
        break


# === Отмена рассылки ===
@router.callback_query(BroadcastStates.confirmation, F.data == "cancel_broadcast")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Рассылка отменена.", reply_markup=get_back_to_admin())
    await callback.answer()


# === Отмена командой /cancel ===
@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        return
    await state.clear()
    await message.answer("Действие отменено.")


# === Выгрузить в Excel ===
@router.callback_query(F.data == "admin_export")
async def admin_export_menu(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 Все записи", callback_data="export_all")],
        [InlineKeyboardButton(text="📈 Статистика", callback_data="export_stats")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")]
    ])
    await callback.message.edit_text("📤 <b>Выгрузка данных</b>", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "export_all")
async def cmd_export_all(callback: CallbackQuery):
    async for db in get_db_session():
        service = ExcelExportService(db)
        try:
            file_path = await service.export_appointments_to_excel()
            await callback.message.answer("📊 Готовлю отчёт...")
            await callback.message.answer_document(
                document=FSInputFile(file_path),
                caption="✅ Выгрузка всех записей"
            )
        except Exception as e:
            logger.error(f"Ошибка при выгрузке: {e}")
            await callback.message.answer("❌ Не удалось сгенерировать отчёт.")
        break
    await callback.answer()


# --- Статистика ---
@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    """Показ статистики студии с графиком"""
    async for db in get_db_session():
        try:
            # 1. Всего клиентов
            total_users_result = await db.execute(
                select(func.count(User.id))
            )
            total_users = total_users_result.scalar_one() or 0

            # 2. Записей за текущий месяц
            now = datetime.now()
            current_year = now.year
            current_month = now.month
            
            # Формируем строку для фильтрации по текущему месяцу
            current_month_str = f"{current_year}-{current_month:02d}"
            
            monthly_appointments_result = await db.execute(
                select(func.count(Appointment.id)).where(
                    Appointment.date.like(f"{current_month_str}%")
                )
            )
            monthly_appointments = monthly_appointments_result.scalar_one() or 0

            # 3. Подтверждённых/отменённых за месяц
            confirmed_result = await db.execute(
                select(func.count(Appointment.id)).where(
                    and_(
                        Appointment.date.like(f"{current_month_str}%"),
                        Appointment.status == "confirmed"
                    )
                )
            )
            confirmed_count = confirmed_result.scalar_one() or 0

            cancelled_result = await db.execute(
                select(func.count(Appointment.id)).where(
                    and_(
                        Appointment.date.like(f"{current_month_str}%"),
                        Appointment.status == "cancelled"
                    )
                )
            )
            cancelled_count = cancelled_result.scalar_one() or 0

            # 4. Процент подтверждённых
            confirmed_percent = (
                round((confirmed_count / monthly_appointments) * 100, 1)
                if monthly_appointments > 0 else 0
            )

            # 5. Самая популярная услуга за месяц
            popular_service_result = await db.execute(
                select(
                    Service.name,
                    func.count(Appointment.id).label('count')
                )
                .join(Appointment, Appointment.service_id == Service.id)
                .where(
                    and_(
                        Appointment.date.like(f"{current_month_str}%"),
                        Appointment.status.in_(["confirmed", "pending", "completed", "cancelled"])
                    )
                )
                .group_by(Service.name)
                .order_by(func.count(Appointment.id).desc())
                .limit(1)
            )
            popular_service_row = popular_service_result.fetchone()
            if popular_service_row:
                popular_service_name = popular_service_row[0]
                popular_service_count = popular_service_row[1]
                # Процент от всех записей за месяц
                popular_service_percent = (
                    round((popular_service_count / monthly_appointments) * 100, 1)
                    if monthly_appointments > 0 else 0
                )
                popular_service_text = f"{popular_service_name} ({popular_service_percent}%)"
            else:
                popular_service_text = "Нет данных"

            # 6. Выручка за месяц
            revenue_result = await db.execute(
                select(func.sum(Service.price))
                .join(Appointment, Appointment.service_id == Service.id)
                .where(
                    and_(
                        Appointment.date.like(f"{current_month_str}%"),
                        Appointment.status == "confirmed"
                    )
                )
            )
            total_revenue = revenue_result.scalar_one() or 0
            total_revenue = round(total_revenue, 2)

            # 7. Генерация графика
            # Получаем данные за последние 6 месяцев
            months_data = []
            appointments_data = []
            
            for i in range(5, -1, -1):  # последние 6 месяцев
                # Вычисляем год и месяц
                target_date = now.replace(day=1) - timedelta(days=i*30)
                year = target_date.year
                month = target_date.month
                month_str = f"{year}-{month:02d}"
                
                # Получаем количество записей за этот месяц
                count_result = await db.execute(
                    select(func.count(Appointment.id)).where(
                        Appointment.date.like(f"{month_str}%")
                    )
                )
                count = count_result.scalar_one() or 0
                
                months_data.append(target_date.strftime("%b %Y"))
                appointments_data.append(count)

            # Создание файла для Telegram
            graph_file = None

            # Проверяем, есть ли данные для графика
            if any(appointments_data):  # Если есть хотя бы одно ненулевое значение
                # Создание графика
                plt.style.use('dark_background')  # Темный стиль для контраста
                fig, ax = plt.subplots(figsize=(10, 6))
                
                # Градиентный цвет
                bars = ax.bar(
                    range(len(months_data)), 
                    appointments_data, 
                    color=plt.cm.viridis([x/max(appointments_data) if max(appointments_data) > 0 else 0 for x in appointments_data])
                )
                
                # Настройка осей
                ax.set_xlabel('Месяцы', color='white')
                ax.set_ylabel('Количество записей', color='white')
                ax.set_title('Динамика записей по месяцам', color='white', pad=20)
                ax.set_xticks(range(len(months_data)))
                ax.set_xticklabels(months_data, rotation=45, ha='right', color='white')
                ax.tick_params(colors='white')
                ax.spines['bottom'].set_color('white')
                ax.spines['top'].set_color('white')
                ax.spines['left'].set_color('white')
                ax.spines['right'].set_color('white')
                
                # Добавление значений на столбцы
                for i, (bar, value) in enumerate(zip(bars, appointments_data)):
                    height = bar.get_height()
                    ax.text(
                        bar.get_x() + bar.get_width()/2., 
                        height + 0.5,
                        f'{value}',
                        ha='center', 
                        va='bottom',
                        color='white',
                        fontsize=9
                    )
                
                # Пробуем применить tight_layout, но подавляем предупреждение
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    plt.tight_layout()
                
                # Сохранение в байты
                buf = BytesIO()
                plt.savefig(buf, format='png', dpi=300, bbox_inches='tight')
                buf.seek(0)
                plt.close(fig)
                
                # Создание файла для Telegram
                graph_file = BufferedInputFile(buf.getvalue(), filename="statistics.png")
            else:
                # Если данных нет, создаем простое изображение с надписью
                fig, ax = plt.subplots(figsize=(10, 6))
                fig.patch.set_facecolor('black') # Фон рисунка черный
                ax.set_facecolor('black')        # Фон осей черный
                
                ax.text(0.5, 0.5, 'Нет данных для отображения', 
                       horizontalalignment='center', verticalalignment='center',
                       transform=ax.transAxes, fontsize=20, color='white')
                ax.set_xticks([])
                ax.set_yticks([])
                
                # Сохранение в байты
                buf = BytesIO()
                plt.savefig(buf, format='png', dpi=300, bbox_inches='tight')
                buf.seek(0)
                plt.close(fig)
                
                # Создание файла для Telegram
                graph_file = BufferedInputFile(buf.getvalue(), filename="statistics.png")

            # Формирование текста статистики
            stats_text = (
                "📊 <b>Статистика студии</b>\n\n"
                f"• Всего клиентов: {total_users}\n"
                f"• Записей за месяц: {monthly_appointments}\n"
                f"• Подтверждённых: {confirmed_count} ({confirmed_percent}%)\n"
                f"• Отменённых: {cancelled_count}\n"
                f"• Самая популярная услуга: {popular_service_text}\n"
                f"• Выручка за месяц: {total_revenue:,.2f} ₽".replace(',', ' ')
            )

            # Отправка графика и текста
            if graph_file:
                await callback.message.answer_photo(
                    photo=graph_file,
                    caption=stats_text
                )
            else:
                # На случай, если файл не создался (вряд ли произойдет с новым кодом)
                await callback.message.answer(stats_text)
            
        except Exception as e:
            logger.error(f"Ошибка при генерации статистики: {e}")
            await callback.message.edit_text(
                "❌ Ошибка при получении статистики", 
                reply_markup=get_back_to_admin()
            )
        
        await callback.answer()
        break
        


# === Назад в главное меню ===
@router.callback_query(F.data == "back_to_main")
async def back_to_main(callback: CallbackQuery):
    from keyboards.main_kb import get_main_menu
    await callback.message.edit_text("Вы вернулись в главное меню.", reply_markup=None)
    await callback.message.answer("Главное меню:", reply_markup=get_main_menu(callback.from_user.id))
    await callback.answer()
