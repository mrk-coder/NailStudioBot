# Используем официальный образ Python 3.11 (совместимый с SQLAlchemy)
FROM python:3.11-slim

# Устанавливаем рабочую директорию в контейнере
WORKDIR /app

# Установка системных зависимостей для Pillow
RUN apt-get update && \
    apt-get install -y \
        build-essential \
        libtiff-dev \
        libjpeg-dev \
        libopenjp2-7-dev \
        zlib1g-dev \
        libfreetype6-dev \
        liblcms2-dev \
        libwebp-dev \
        tcl-dev \
        tk-dev \
        python3-tk \
        libharfbuzz-dev \
        libfribidi-dev \
        libxcb1-dev \
        wget \
    && rm -rf /var/lib/apt/lists/*

# Копируем requirements.txt
COPY requirements.txt .

# Устанавливаем Python-зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Создаём необходимые директории
RUN mkdir -p logs backups database assets/images assets/exports

# Копируем весь проект (кроме .env и __pycache__)
COPY . .

# Убедимся, что .env существует (но не копируем в образ напрямую — будет примонтирован)
# В продакшене .env будет добавлен через volume или docker-compose

# Указываем, что порт не используется (бот работает через Telegram API)
EXPOSE 8080

# Запуск бота
CMD ["python", "main.py"]
