# distudio_bot/states/broadcast.py
from aiogram.fsm.state import State, StatesGroup


class BroadcastStates(StatesGroup):
    waiting_for_message = State()  # Ожидание текста/сообщения для рассылки
    confirmation = State()         # Подтверждение отправки
