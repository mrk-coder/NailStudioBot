#!/bin/bash
# run-bot-docker.sh — Запуск бота в Docker

# Путь к проекту (установите свой)
PROJECT_DIR="/home/mrk/k/Bots/DiStudio"

# Переходим в директорию проекта
cd "$PROJECT_DIR" || { echo "❌ Директория $PROJECT_DIR не найдена"; exit 1; }

# Имя контейнера
CONTAINER_NAME="distudio-bot"

# Останавливаем и удаляем старый контейнер (если есть)
echo "🔄 Останавливаем старый контейнер..."
docker stop "$CONTAINER_NAME" > /dev/null 2>&1
docker rm "$CONTAINER_NAME" > /dev/null 2>&1

# Запускаем новый контейнер
echo "🚀 Запускаем Docker-контейнер..."
docker run -d \
  --name "$CONTAINER_NAME" \
  -v "$(pwd)/.env:/app/.env" \
  -v "$(pwd)/database:/app/database" \
  -v "$(pwd)/logs:/app/logs" \
  -v "$(pwd)/backups:/app/backups" \
  -v "$(pwd)/assets/images:/app/assets/images" \
  distudio-bot

# Проверяем статус
if [ $? -eq 0 ]; then
  echo "✅ Бот запущен в Docker!"
  docker logs "$CONTAINER_NAME"
else
  echo "❌ Ошибка при запуске контейнера"
  exit 1
fi
