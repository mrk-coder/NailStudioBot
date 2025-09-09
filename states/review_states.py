# states/review_states.py
from aiogram.fsm.state import State, StatesGroup

class AddReviewState(StatesGroup):
    waiting_for_category = State()
    waiting_for_rating = State()
    waiting_for_comment = State()
