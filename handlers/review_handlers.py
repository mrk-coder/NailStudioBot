# handlers/review_handlers.py
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command

from services.review_service import ReviewService
from states.review_states import AddReviewState
from keyboards.main_kb import get_main_menu

router = Router()
review_service = ReviewService()

# Инициализируем БД при запуске
@router.startup()
async def on_startup():
    await review_service.init_db()

# === Команда /reviews или кнопка "⭐ Отзывы" ===
@router.message(Command("reviews"))
@router.message(F.text == "⭐ Отзывы")
async def cmd_reviews(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 Просмотреть отзывы", callback_data="reviews_browse")],
        [InlineKeyboardButton(text="➕ Оставить отзыв", callback_data="reviews_add")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="reviews_stats")],
        [InlineKeyboardButton(text="↩️ Назад", callback_data="back_to_main")]
    ])
    await message.answer("⭐ <b>Отзывы и рейтинги</b>", reply_markup=keyboard)

# === Оставить отзыв ===
@router.callback_query(F.data == "reviews_add")
async def reviews_add_start(callback: CallbackQuery, state: FSMContext):
    """Шаг 1: Выбор категории"""
    categories = await review_service.get_categories()
    if not categories:
        await callback.message.edit_text("❌ Нет категорий для отзывов.")
        await callback.answer()
        return

    buttons = []
    for cat in categories:
        buttons.append([InlineKeyboardButton(text=cat.name, callback_data=f"rev_cat_{cat.id}")])
    buttons.append([InlineKeyboardButton(text="↩️ Назад", callback_data="reviews_menu")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text("➕ <b>Оставить отзыв</b>\n\nВыберите категорию:", reply_markup=keyboard)
    await callback.answer()

@router.callback_query(F.data.startswith("rev_cat_"))
async def reviews_add_category_selected(callback: CallbackQuery, state: FSMContext):
    """Шаг 2: Выбор рейтинга"""
    category_id = int(callback.data.split("_")[2])
    await state.update_data(review_category_id=category_id)

    # Проверка на дубликат
    user_review = await review_service.get_user_review_for_category(
        callback.from_user.id, category_id
    )
    if user_review:
        await callback.message.edit_text("❌ Вы уже оставили отзыв на эту категорию.")
        await state.clear()
        await callback.answer()
        return

    # Кнопки рейтинга
    buttons = []
    for i in range(1, 6):
        stars = "⭐" * i
        buttons.append([InlineKeyboardButton(text=stars, callback_data=f"rev_rating_{i}")])
    buttons.append([InlineKeyboardButton(text="↩️ Назад", callback_data="reviews_add")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text("⭐ Выберите рейтинг:", reply_markup=keyboard)
    await state.set_state(AddReviewState.waiting_for_rating)
    await callback.answer()

@router.callback_query(F.data.startswith("rev_rating_"))
async def reviews_add_rating_selected(callback: CallbackQuery, state: FSMContext):
    """Шаг 3: Ввод комментария"""
    rating = int(callback.data.split("_")[2])
    await state.update_data(review_rating=rating)

    await callback.message.edit_text(
        "📝 Напишите ваш отзыв (или отправьте '-' для пропуска):"
    )
    await state.set_state(AddReviewState.waiting_for_comment)
    await callback.answer()

@router.message(AddReviewState.waiting_for_comment)
async def reviews_add_comment_received(message: Message, state: FSMContext, bot: Bot): # <- Добавим bot
    """Шаг 4: Сохранение отзыва"""
    comment = message.text.strip()
    if comment == "-":
        comment = None

    data = await state.get_data()
    category_id = data["review_category_id"]
    rating = data["review_rating"]

    try:
        # Передаем бот для уведомления
        await review_service.create_review(
            user_id=message.from_user.id,
            category_id=category_id,
            rating=rating,
            comment=comment,
            bot=bot # <- Передаем бот
        )
        await message.answer(
            "✅ Спасибо за ваш отзыв!\nОн будет опубликован после модерации.",
            reply_markup=get_main_menu(message.from_user.id)
        )
    except Exception as e:
        await message.answer(
            "❌ Ошибка при сохранении отзыва. Попробуйте позже.",
            reply_markup=get_main_menu(message.from_user.id)
        )
    finally:
        await state.clear()

# === Просмотр отзывов ===
@router.callback_query(F.data == "reviews_browse")
async def reviews_browse(callback: CallbackQuery):
    """Показ одобренных отзывов"""
    reviews = await review_service.get_approved_reviews()
    if not reviews:
        await callback.message.edit_text("📭 Пока нет отзывов.")
        await callback.answer()
        return

    # Покажем первый отзыв
    await show_review_page(callback, reviews, 0)

async def show_review_page(callback: CallbackQuery, reviews: list, index: int):
    """Показ одного отзыва с пагинацией"""
    if index < 0 or index >= len(reviews):
        await callback.answer("Нет больше отзывов")
        return

    review = reviews[index]
    category = await review_service.get_category_by_id(review.category_id)

    stars = "⭐" * review.rating
    text = (
        f"⭐ Отзыв #{review.id}\n"
        f"Категория: <b>{category.name if category else 'Неизвестно'}</b>\n"
        f"Рейтинг: {stars}\n\n"
        f"<i>{review.comment or 'Без комментария'}</i>"
    )

    # Кнопки навигации
    nav_buttons = []
    if index > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"rev_page_{index-1}"))
    if index < len(reviews) - 1:
        nav_buttons.append(InlineKeyboardButton(text="Далее ➡️", callback_data=f"rev_page_{index+1}"))

    keyboard_rows = []
    if nav_buttons:
        keyboard_rows.append(nav_buttons)
    keyboard_rows.append([InlineKeyboardButton(text="↩️ К меню", callback_data="reviews_menu")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_rows)
    await callback.message.edit_text(text, reply_markup=keyboard)
    await callback.answer()

@router.callback_query(F.data.startswith("rev_page_"))
async def handle_review_pagination(callback: CallbackQuery):
    """Обработка пагинации"""
    page = int(callback.data.split("_")[2])
    reviews = await review_service.get_approved_reviews()
    await show_review_page(callback, reviews, page)

# === Статистика ===
@router.callback_query(F.data == "reviews_stats")
async def reviews_stats(callback: CallbackQuery):
    """Показ статистики"""
    avg_rating = await review_service.get_average_rating()
    category_stats = await review_service.get_category_stats()

    text = f"📊 <b>Статистика отзывов</b>\n\n"
    text += f"⭐ Средний рейтинг: {avg_rating}\n\n"
    text += "<b>По категориям:</b>\n"

    if category_stats:
        for name, count, avg in category_stats:
            text += f"• {name}: {count} отзывов, ⭐ {avg}\n"
    else:
        text += "Нет данных\n"

    await callback.message.edit_text(text, reply_markup=get_back_to_reviews())
    await callback.answer()

# === Вспомогательные функции ===
def get_back_to_reviews():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩️ Назад", callback_data="reviews_menu")]
    ])

@router.callback_query(F.data == "reviews_menu")
async def back_to_reviews_menu(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 Просмотреть отзывы", callback_data="reviews_browse")],
        [InlineKeyboardButton(text="➕ Оставить отзыв", callback_data="reviews_add")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="reviews_stats")],
        [InlineKeyboardButton(text="↩️ Назад", callback_data="back_to_main")]
    ])
    await callback.message.edit_text("⭐ <b>Отзывы и рейтинги</b>", reply_markup=keyboard)
    await callback.answer()
