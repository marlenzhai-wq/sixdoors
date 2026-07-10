"""Админ панелі үшін FSM күйлері (states)."""

from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    waiting_add_admin_id = State()
    waiting_remove_admin_id = State()
    waiting_edit_score_id = State()
    waiting_edit_score_value = State()
