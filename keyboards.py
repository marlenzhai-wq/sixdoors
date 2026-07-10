"""Барлық Inline Keyboard-тар осы жерде жиналған."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

DOOR_EMOJIS = ["🚪1", "🚪2", "🚪3", "🚪4", "🚪5", "🚪6"]


def doors_keyboard(pending_id: int) -> InlineKeyboardMarkup:
    """6 есік батырмасын 2 қатарға (3+3) орналастырады."""
    builder = InlineKeyboardBuilder()
    for i, label in enumerate(DOOR_EMOJIS):
        builder.button(text=label, callback_data=f"door:{pending_id}:{i}")
    builder.adjust(3, 3)
    return builder.as_markup()


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Ойыншылар", callback_data="admin:players")
    builder.button(text="🏆 Рейтинг", callback_data="admin:rating")
    builder.button(text="➕ Админ қосу", callback_data="admin:add_admin")
    builder.button(text="➖ Админ өшіру", callback_data="admin:remove_admin")
    builder.button(text="✏️ Ұпай өзгерту", callback_data="admin:edit_score")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Бас тарту", callback_data="admin:cancel")
    return builder.as_markup()
