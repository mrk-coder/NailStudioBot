# distudio_bot/handlers/user_handlers.py

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, InputMediaPhoto
from aiogram.filters import Command
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from datetime import date, timedelta
from aiogram.utils.keyboard import InlineKeyboardBuilder

# === SQLAlchemy ===
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

# === FSM States ===
from states.appointment import AppointmentStates
# === Модели ===
from models.schedule import ScheduleSlot
from models.appointment import Appointment
from models.user import User
from models.price import Service
# === Сервисы ===
from services.schedule_service import ScheduleService
from services.price_service import PriceService
from services.database_service import DatabaseService
from core.database import get_db_session

# === Утилиты ===
from core.utils import split_text_for_telegram, format_date, is_weekend
from core.logging_config import logger

# === Клавиатуры ===
from keyboards.inline_kb import get_dates_keyboard, get_times_keyboard, get_skip_photos_button, get_price_categories_keyboard
from keyboards.main_kb import get_main_menu

# === Сервисы генерации ===
from services.image_service import CalendarImageService, RU_MONTHS

router = Router()

# Константа для пагинации услуг
SERVICES_PAGE_SIZE = 1

# === ЗАПИСЬ НА ПРИЕМ ===

@router.message(F.text == "✏️ Запись на прием")
async def start_appointment_flow(message: Message, state: FSMContext):
    await state.set_state(AppointmentStates.choosing_month)
    logger.info(f"Пользователь {message.from_user.id} начал процесс записи")

    today = date.today()
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{RU_MONTHS[today.month]} {today.year}", callback_data=f"month_{today.year}_{today.month}")],
        [InlineKeyboardButton(text=f"{RU_MONTHS[next_month.month]} {next_month.year}", callback_data=f"month_{next_month.year}_{next_month.month}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
    ])

    await message.answer("📅 Выберите месяц:", reply_markup=keyboard)


@router.callback_query(F.data.startswith("month_"))
async def choose_month(callback: CallbackQuery, state: FSMContext):
    _, year, month = callback.data.split("_")
    target_date = date(int(year), int(month), 1)
    await state.update_data(selected_month=target_date)
    await state.set_state(AppointmentStates.choosing_date)

    async for db in get_db_session():
        schedule_service = ScheduleService(db)
        # Получаем доступные даты на 60 дней вперёд
        available_dates = await schedule_service.get_available_dates(days_ahead=60)

        # Фильтруем даты по выбранному месяцу и году
        month_dates = [
            d for d in available_dates
            if d.year == target_date.year and d.month == target_date.month
        ]

        # Получаем только дни с свободными слотами
        free_days = []
        for d in month_dates:
            slots = await schedule_service.get_free_slots_for_date(d.isoformat())
            if slots:
                free_days.append(d)

        if not free_days:
            await callback.message.edit_text("❌ В этом месяце нет свободных дней.")
            await state.set_state(AppointmentStates.choosing_month)
            # Повторно показываем выбор месяца
            today = date.today()
            next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=f"{RU_MONTHS[today.month]} {today.year}", callback_data=f"month_{today.year}_{today.month}")],
                [InlineKeyboardButton(text=f"{RU_MONTHS[next_month.month]} {next_month.year}", callback_data=f"month_{next_month.year}_{next_month.month}")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
            ])
            await callback.message.answer("📅 Выберите месяц:", reply_markup=keyboard)
            return

        # Создаем кнопки для дней
        buttons = []
        for d in free_days:
            buttons.append([InlineKeyboardButton(
                text=format_date(d),
                callback_data=f"date_{d.isoformat()}"
            )])

        buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_months")])
        buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text("📅 Выберите удобную дату:", reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data == "back_to_months")
async def back_to_months(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AppointmentStates.choosing_month)
    today = date.today()
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{RU_MONTHS[today.month]} {today.year}", callback_data=f"month_{today.year}_{today.month}")],
        [InlineKeyboardButton(text=f"{RU_MONTHS[next_month.month]} {next_month.year}", callback_data=f"month_{next_month.year}_{next_month.month}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
    ])

    await callback.message.edit_text("📅 Выберите месяц:", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("date_"))
async def choose_date(callback: CallbackQuery, state: FSMContext):
    selected_date = callback.data.split("_", 1)[1]  # YYYY-MM-DD
    await state.update_data(selected_date=selected_date)
    await state.set_state(AppointmentStates.choosing_time)

    async for db in get_db_session():
        schedule_service = ScheduleService(db)
        free_slots = await schedule_service.get_free_slots_for_date(selected_date)

        if not free_slots:
            await callback.message.edit_text("❌ В этот день нет свободных слотов.")
            await callback.message.answer("Пожалуйста, выберите другую дату.")
            await state.set_state(AppointmentStates.choosing_date)
            # Повторно показываем даты
            available_dates = await schedule_service.get_available_dates()
            keyboard = get_dates_keyboard(available_dates)
            await callback.message.answer("📅 Выберите другую дату:", reply_markup=keyboard)
            return

        keyboard = get_times_keyboard(free_slots)
        await callback.message.edit_text(f"🕒 Выберите время на {selected_date}:", reply_markup=keyboard)
        await callback.answer()
        break


@router.callback_query(F.data.startswith("time_"))
async def choose_time(callback: CallbackQuery, state: FSMContext):
    selected_time = callback.data.split("_", 1)[1]
    await state.update_data(selected_time=selected_time)
    await state.set_state(AppointmentStates.entering_description)

    await callback.message.edit_text(
        "📝 Опишите желаемую услугу (наращивание, дизайн, коррекция и т.п.).\n"
        "Можете указать цвет, форму, длину или приложить фото позже."
    )
    await callback.answer()


@router.message(AppointmentStates.entering_description)
async def enter_description(message: Message, state: FSMContext):
    description = message.text.strip()
    if len(description) > 500:
        await message.answer("Описание слишком длинное. Сократите до 500 символов.")
        return

    await state.update_data(description=description or "Без описания")
    await state.set_state(AppointmentStates.uploading_photos)

    await message.answer(
        "📸 Пришлите до 3 фото (текущее состояние ногтей или примеры дизайна).\n"
        "Фото можно отправлять по одному. Готовы — нажмите «Пропустить».",
        reply_markup=get_skip_photos_button()
    )


@router.message(AppointmentStates.uploading_photos, F.photo)
async def handle_photos(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()
    photo_ids = data.get("photo_ids", []) or []

    if not isinstance(photo_ids, list):
        photo_ids = []

    if len(photo_ids) >= 3:
        await message.answer("📸 Можно прикрепить не более 3 фото.")
        return

    photo_ids.append(photo_id)
    await state.update_data(photo_ids=photo_ids)

    # Клавиатура: отправить с фото или пропустить
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отправить с фото", callback_data="send_with_photos")],
        [InlineKeyboardButton(text="⏭ Пропустить и отправить без фото", callback_data="send_without_photos")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
    ])

    await message.answer(
        f"✅ Фото {len(photo_ids)}/3 добавлено.",
        reply_markup=keyboard
    )


# === НОВЫЕ ОБРАБОТЧИКИ ===

@router.callback_query(F.data == "send_with_photos")
async def send_with_photos(callback: CallbackQuery, state: FSMContext):
    await finalize_appointment(callback, state)


@router.callback_query(F.data == "send_without_photos")
async def send_without_photos(callback: CallbackQuery, state: FSMContext):
    # Очищаем фото
    await state.update_data(photo_ids=[])
    await finalize_appointment(callback, state)


@router.message(AppointmentStates.uploading_photos)
async def uploading_photos_fallback(message: Message):
    """Ловим не-фото сообщения"""
    await message.answer("Пожалуйста, отправьте фото или нажмите «Пропустить».")


@router.callback_query(F.data == "skip_photos")
async def skip_photos(callback: CallbackQuery, state: FSMContext):
    await state.update_data(photo_ids=[])
    await finalize_appointment(callback, state)


async def finalize_appointment(event: CallbackQuery | Message, state: FSMContext):
    """Финализация записи: сохранение в БД и уведомление администратору"""
    data = await state.get_data()
    user = event.from_user
    selected_date = data["selected_date"]
    selected_time = data["selected_time"]
    description = data.get("description", "Без описания")
    photo_ids = data.get("photo_ids", []) or []

    # Сохраняем запись в БД
    async for db in get_db_session():
        db_service = DatabaseService(db)
        schedule_service = ScheduleService(db)

        # Резервируем слот
        success = await schedule_service.reserve_slot(selected_date, selected_time)
        if not success:
            await event.message.answer("❌ Этот слот уже занят. Попробуйте выбрать другое время.")
            await state.clear()
            return

        # Создаём запись
        appointment_data = {
            "user_id": user.id,
            "service_id": None,  # пока не выбрана услуга
            "date": selected_date,
            "time": selected_time,
            "description": description,
            "photo_ids": ",".join(photo_ids) if photo_ids else None,
            "status": "pending"
        }

        try:
            appointment = await db_service.create_appointment(appointment_data)
            logger.info(f"Запись сохранена в БД: ID={appointment.id}, пользователь={user.id}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении записи: {e}")
            await event.message.answer("❌ Произошла ошибка при сохранении. Попробуйте позже.")
            await state.clear()
            return

        # Уведомляем администраторов
        from core.config import config
        from aiogram import Bot

        bot = event.bot

        for admin_id in config.ADMIN_IDS:
            try:
                # Текст уведомления
                msg = (
                    f"🔔 <b>Новая заявка на запись</b>\n"
                    f"👤 <b>Клиент:</b> {user.full_name}\n"
                    f"📞 ID: {user.id}\n"
                    f"📅 <b>Дата:</b> {selected_date}\n"
                    f"⏰ <b>Время:</b> {selected_time}\n"
                    f"📝 <b>Описание:</b> {description}\n"
                    f"🆔 <b>Номер заявки:</b> {appointment.id}"
                )

                # Если есть фото, отправляем их в одной медиа группе с текстом и кнопками
                if photo_ids:
                    # Создаем медиа группу
                    media = []
                    for i, fid in enumerate(photo_ids):
                        if i == 0:
                            # Первое фото с подписью и кнопками
                            media.append({
                                "type": "photo",
                                "media": fid,
                                "caption": msg,
                                "parse_mode": "HTML"
                            })
                        else:
                            # Остальные фото без подписи
                            media.append({
                                "type": "photo",
                                "media": fid
                            })

                    # Отправляем медиа группу
                    await bot.send_media_group(
                        chat_id=admin_id,
                        media=media
                    )

                    # Отправляем отдельное сообщение с кнопками
                    keyboard = InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_{appointment.id}")],
                        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{appointment.id}")]
                    ])
                    await bot.send_message(
                        chat_id=admin_id,
                        text="Выберите действие:",
                        reply_markup=keyboard
                    )
                else:
                    # Если фото нет, отправляем текст с кнопками
                    keyboard = InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_{appointment.id}")],
                        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{appointment.id}")]
                    ])
                    await bot.send_message(
                        chat_id=admin_id,
                        text=msg,
                        reply_markup=keyboard,
                        parse_mode="HTML"
                    )

            except Exception as e:
                logger.error(f"Не удалось отправить уведомление админу {admin_id}: {e}")

        # Ответ пользователю
        await event.message.answer(
            f"✅ Заявка #{appointment.id} отправлена!\n"
            f"📅 Дата: {selected_date}\n"
            f"⏰ Время: {selected_time}\n"
            f"📝 Услуга: {description}\n\n"
            f"Администратор скоро подтвердит запись. Ожидайте уведомления!"
        )

        await state.clear()
        break


# Обработка отмены
@router.callback_query(F.data == "cancel_appointment")
async def cancel_appointment(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена.")
    await callback.answer()


# Возврат к выбору даты

@router.callback_query(F.data == "back_to_dates")
async def back_to_dates(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AppointmentStates.choosing_date)
    data = await state.get_data()
    selected_month = data.get("selected_month")

    if not selected_month:
        # Если месяц не выбран, возвращаем к выбору месяца
        await state.set_state(AppointmentStates.choosing_month)
        today = date.today()
        next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"{RU_MONTHS[today.month]} {today.year}", callback_data=f"month_{today.year}_{today.month}")],
            [InlineKeyboardButton(text=f"{RU_MONTHS[next_month.month]} {next_month.year}", callback_data=f"month_{next_month.year}_{next_month.month}")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
        ])
        await callback.message.edit_text("📅 Выберите месяц:", reply_markup=keyboard)
        await callback.answer()
        return

    async for db in get_db_session():
        schedule_service = ScheduleService(db)
        # Получаем доступные даты на 60 дней вперёд
        available_dates = await schedule_service.get_available_dates(days_ahead=60)

        # Фильтруем даты по выбранному месяцу и году
        month_dates = [
            d for d in available_dates
            if d.year == selected_month.year and d.month == selected_month.month
        ]

        # Получаем только дни с свободными слотами
        free_days = []
        for d in month_dates:
            slots = await schedule_service.get_free_slots_for_date(d.isoformat())
            if slots:
                free_days.append(d)

        if not free_days:
            await callback.message.edit_text("❌ В этом месяце нет свободных дней.")
            await state.set_state(AppointmentStates.choosing_month)
            # Повторно показываем выбор месяца
            today = date.today()
            next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=f"{RU_MONTHS[today.month]} {today.year}", callback_data=f"month_{today.year}_{today.month}")],
                [InlineKeyboardButton(text=f"{RU_MONTHS[next_month.month]} {next_month.year}", callback_data=f"month_{next_month.year}_{next_month.month}")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")]
            ])
            await callback.message.answer("📅 Выберите месяц:", reply_markup=keyboard)
            return

        # Создаем кнопки для дней
        buttons = []
        for d in free_days:
            buttons.append([InlineKeyboardButton(
                text=format_date(d),
                callback_data=f"date_{d.isoformat()}"
            )])

        buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_months")])
        buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_appointment")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text("📅 Выберите удобную дату:", reply_markup=keyboard)
        await callback.answer()
        break


# === ПРАЙС-ЛИСТ ===

@router.message(F.text == "💎 Прайс-лист с кейсами")
async def show_price_list(message: Message):
    keyboard = get_price_categories_keyboard()
    await message.answer("Выберите категорию услуги:", reply_markup=keyboard)


@router.callback_query(F.data.startswith("cat_"))
async def show_category_services(callback: CallbackQuery):
    """Показ услуг по категории с пагинацией"""
    category_map = {
        "cat_extension": "наращивание",
        "cat_correction": "коррекция",
        "cat_design": "дизайн"
    }
    category_key = callback.data
    category = category_map.get(category_key)
    if not category:
        await callback.answer("Категория не найдена")
        return

    async for db in get_db_session():
        price_service = PriceService(db)
        services = await price_service.get_services_by_category(category)

        if not services:
            await callback.message.edit_text(f"❌ В категории «{category}» пока нет услуг.")
            return

        # Начинаем с первой услуги (индекс 0)
        await show_service_page(callback, services, 0, category)
        break


async def show_service_page(callback: CallbackQuery, services: list, index: int, category: str):
    """Показ одной услуги с кнопками пагинации"""
    service = services[index]

    text = (
        f"<b>{service.name}</b>\n"
        f"📌 Категория: {service.category}\n"
        f"💰 Цена: {service.price} ₽\n"
        f"⏱ Длительность: {service.duration} мин\n"
        f"📝 {service.description or 'Описание отсутствует'}"
    )

    # Создаем кнопки пагинации
    buttons = []

    # Кнопка "Назад" если это не первая услуга
    if index > 0:
        buttons.append(InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=f"svc_prev_{category}_{index}"
        ))

    # Кнопка "Далее" если это не последняя услуга
    if index < len(services) - 1:
        buttons.append(InlineKeyboardButton(
            text="Далее ➡️",
            callback_data=f"svc_next_{category}_{index}"
        ))

    # Собираем ряды кнопок
    navigation_row = []
    if buttons:
        navigation_row.append(buttons)

    # Кнопка возврата к категориям
    navigation_row.append([
        InlineKeyboardButton(
            text="↩️ К категориям",
            callback_data="back_to_categories"
        )
    ])

    keyboard = InlineKeyboardMarkup(inline_keyboard=navigation_row)

    # Отправляем фото с подписью или только текст
    if service.photo_ids:
        photo_ids = service.photo_ids.split(",")
        first_photo_id = photo_ids[0].strip()

        try:
            # Редактируем сообщение с фото
            await callback.message.edit_media(
                media=InputMediaPhoto(media=first_photo_id, caption=text),
                reply_markup=keyboard
            )
        except Exception as e:
            logger.error(f"Ошибка при отправке фото для услуги {service.id}: {e}")
            # Если фото не отправилось, отправляем текст
            await callback.message.edit_text(text, reply_markup=keyboard)
    else:
        # Редактируем текст сообщения
        await callback.message.edit_text(text, reply_markup=keyboard)

    await callback.answer()


@router.callback_query(F.data.startswith("svc_"))
async def handle_service_pagination(callback: CallbackQuery):
    """Обработка пагинации услуг"""
    _, action, category, index_str = callback.data.split("_")
    index = int(index_str)

    async for db in get_db_session():
        price_service = PriceService(db)
        services = await price_service.get_services_by_category(category)

        if action == "next":
            new_index = index + 1
        else:  # action == "prev"
            new_index = index - 1

        # Проверяем, что индекс в допустимых пределах
        if 0 <= new_index < len(services):
            await show_service_page(callback, services, new_index, category)
        else:
            await callback.answer("Нет больше услуг в этом направлении")
        break


@router.callback_query(F.data == "back_to_categories")
async def back_to_categories(callback: CallbackQuery):
    """Возврат к выбору категорий"""
    keyboard = get_price_categories_keyboard()
    try:
        # Пытаемся отредактировать сообщение, если оно текстовое
        await callback.message.edit_text("Выберите категорию услуги:", reply_markup=keyboard)
    except TelegramBadRequest as e:
        if "there is no text in the message to edit" in str(e):
            # Если не удалось отредактировать (например, было фото),
            # удаляем сообщение и отправляем новое
            await callback.message.delete()
            await callback.message.answer("Выберите категорию услуги:", reply_markup=keyboard)
        else:
            # Если другая ошибка - пробрасываем её
            raise
    await callback.answer()


# === КАЛЕНДАРЬ ===

@router.message(F.text == "📅 Просмотр свободных окон")
async def show_free_slots(message: Message):
    # По умолчанию показываем текущий месяц
    target_date = date.today()
    await show_calendar_page(message, target_date)


async def show_calendar_page(message: Message, target_date: date):
    async for db in get_db_session():
        schedule_service = ScheduleService(db)

        # Получаем все свободные даты на 2 месяца вперёд
        available_dates = await schedule_service.get_available_dates(days_ahead=60)
        free_date_strings = []
        for d in available_dates:
            slots = await schedule_service.get_free_slots_for_date(d.isoformat())
            if slots:
                free_date_strings.append(d.isoformat())

        # Генерируем календарь
        image_path = CalendarImageService.generate_month_view(
            free_dates=free_date_strings,
            target_date=target_date
        )

        # Кнопки пагинации
        prev_month = target_date.replace(day=1) - timedelta(days=1)
        next_month = (target_date.replace(day=28) + timedelta(days=4)).replace(day=1)

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Предыдущий",
                    callback_data=f"cal_prev_{prev_month.year}_{prev_month.month}"
                ),
                InlineKeyboardButton(
                    text="Следующий ➡️",
                    callback_data=f"cal_next_{next_month.year}_{next_month.month}"
                )
            ],
            [InlineKeyboardButton(text="❌ Закрыть", callback_data="cal_close")]
        ])

        try:
            await message.answer_photo(
                photo=FSInputFile(image_path),
                caption=(
                    f"📅 Календарь на {RU_MONTHS[target_date.month]} {target_date.year}\n"
                    "🟢 — Свободно | 🔴 — Занято | 🔵 — Сегодня"
                ),
                reply_markup=keyboard
            )
        except Exception as e:
            logger.error(f"Ошибка отправки изображения: {e}")
            await message.answer("Календарь временно недоступен.")
        break


@router.callback_query(F.data.startswith("cal_prev_"))
@router.callback_query(F.data.startswith("cal_next_"))
async def handle_calendar_pagination(callback: CallbackQuery):
    data = callback.data
    try:
        _, _, year, month = data.split("_")
        target_date = date(int(year), int(month), 1)
        await callback.message.delete()
        await show_calendar_page(callback.message, target_date)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка пагинации календаря: {e}")
        await callback.answer("Ошибка при переключении месяца")


@router.callback_query(F.data == "cal_close")
async def close_calendar(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer()


# === ИНФОРМАЦИЯ О СТУДИИ ===

@router.message(F.text == "ℹ️ Информация о студии")
async def studio_info(message: Message):
    text = (
        "💅 <b>DiNailsStudio</b> — это уютная студия ногтевого дизайна, "
        "где каждая деталь создаётся с любовью и вниманием к вам.\n\n"
        "Мы специализируемся на:\n"
        "• Наращивании ногтей (гель, акрил)\n"
        "• Коррекции и моделировании\n"
        "• Дизайне и украшении ногтей\n"
        "• Уходе за руками и ногтями\n\n"
        "Наши мастера — профессионалы с художественным вкусом и бережным подходом. "
        "Здесь вы найдёте не только красоту, но и комфорт."
    )
    await message.answer(text)
