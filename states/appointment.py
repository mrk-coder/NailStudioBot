# distudio_bot/states/appointment.py
from aiogram.fsm.state import State, StatesGroup



class AppointmentStates(StatesGroup):
    choosing_month = State()       # Выбор месяца
    choosing_date = State()        # Выбор даты
    choosing_time = State()        # Выбор времени
    entering_description = State() # Ввод описания
    uploading_photos = State()     # Загрузка фото
    confirming = State()           # Подтверждение
