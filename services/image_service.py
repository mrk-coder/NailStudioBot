# distudio_bot/services/image_service.py
from PIL import Image, ImageDraw, ImageFont
from datetime import date, timedelta
from calendar import monthrange
from core.utils import is_weekend
from pathlib import Path

# Пути
ASSETS_DIR = Path("assets")
IMAGES_DIR = ASSETS_DIR / "images"
TEMPLATES_DIR = ASSETS_DIR / "templates"

# Создаём папки
IMAGES_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(exist_ok=True)

# Цвета
BACKGROUND_COLOR = (255, 255, 255)
TEXT_COLOR = (30, 30, 30)
FREE_COLOR = (46, 204, 113)    # Зелёный
BUSY_COLOR = (231, 76, 60)     # Красный
WEEKEND_COLOR = (149, 165, 166) # Серый
TODAY_COLOR = (52, 152, 219)    # Синий
GRID_COLOR = (220, 220, 220)
HEADER_BG = (41, 128, 185)      # Темно-синий

# Русские названия месяцев и дней недели
RU_MONTHS = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
]
RU_WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

# Шрифты
try:
    FONT = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
    HEADER_FONT = ImageFont.truetype("DejaVuSans-Bold.ttf", 32)
    DAY_FONT = ImageFont.truetype("DejaVuSans.ttf", 24)
    TINY_FONT = ImageFont.truetype("DejaVuSans.ttf", 18)
except:
    FONT = ImageFont.load_default()
    HEADER_FONT = ImageFont.load_default()
    DAY_FONT = ImageFont.load_default()
    TINY_FONT = ImageFont.load_default()


class CalendarImageService:
    @staticmethod
    def generate_month_view(free_dates: list, target_date: date = None) -> str:
        """
        Генерирует изображение календаря на целый месяц
        :param free_dates: список строк в формате 'YYYY-MM-DD'
        :param target_date: дата для отображения месяца (по умолчанию — текущий)
        :return: путь к изображению
        """
        if target_date is None:
            target_date = date.today()

        year = target_date.year
        month = target_date.month
        today = date.today()

        # Получаем первый день месяца и количество дней
        first_day = date(year, month, 1)
        _, days_in_month = monthrange(year, month)

        # Определяем, с какого дня недели начинается месяц
        start_weekday = first_day.weekday()  # 0 = Пн, 6 = Вс

        # Размеры
        img_width, img_height = 1000, 850  # Увеличим высоту для кнопок
        cell_width = img_width // 7
        cell_height = (img_height - 150) // 6  # 6 строк максимум
        header_height = 100

        image = Image.new("RGB", (img_width, img_height), BACKGROUND_COLOR)
        draw = ImageDraw.Draw(image)

        # Заголовок с названием месяца
        month_name = f"{RU_MONTHS[month]} {year}"
        draw.rectangle([0, 0, img_width, header_height], fill=HEADER_BG)
        draw.text((img_width // 2, header_height // 2), month_name, fill="white", font=HEADER_FONT, anchor="mm")

        # Дни недели
        for i, day_name in enumerate(RU_WEEKDAYS):
            x = i * cell_width + cell_width // 2
            y = header_height + 20
            draw.text((x, y), day_name, fill=TEXT_COLOR, font=DAY_FONT, anchor="mm")

        # Рисуем дни месяца
        for day in range(1, days_in_month + 1):
            current_date = date(year, month, day)
            weekday = current_date.weekday()
            week_num = (day + start_weekday - 1) // 7

            x = weekday * cell_width + cell_width // 2
            y = header_height + 60 + week_num * cell_height + cell_height // 2

            # Определяем цвет
            if current_date == today:
                bg_color = TODAY_COLOR
                text_color = "white"
            elif current_date.isoformat() in free_dates:
                bg_color = FREE_COLOR
                text_color = "white"
            else:
                bg_color = BUSY_COLOR
                text_color = "white"

            # Рисуем круг
            ellipse_size = min(cell_width, cell_height) // 3
            draw.ellipse([
                x - ellipse_size, y - ellipse_size,
                x + ellipse_size, y + ellipse_size
            ], fill=bg_color)

            # Текст дня
            draw.text((x, y), str(day), fill=text_color, font=DAY_FONT, anchor="mm")

        # Легенда
        legend_y = img_height - 80
        legend_items = [
            (TODAY_COLOR, "Сегодня"),
            (FREE_COLOR, "Свободно"),
            (BUSY_COLOR, "Занято"),
            (WEEKEND_COLOR, "Выходной")
        ]
        legend_x_start = 50
        legend_spacing = 200
        for i, (color, label) in enumerate(legend_items):
            lx = legend_x_start + i * legend_spacing
            draw.ellipse([lx - 10, legend_y - 10, lx + 10, legend_y + 10], fill=color)
            draw.text((lx + 20, legend_y), label, fill=TEXT_COLOR, font=TINY_FONT, anchor="lm")

        # Сохраняем
        file_path = IMAGES_DIR / f"calendar_{year}_{month:02d}.png"
        image.save(file_path, "PNG")
        return str(file_path)
