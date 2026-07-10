"""
/admin панелін өңдейтін модуль.

Мәзір:
  📊 Ойыншылар      — барлық ойыншылар тізімі (кез келген админге)
  🏆 Рейтинг        — ұпай бойынша сұрыпталған топ (кез келген админге)
  ➕ Админ қосу     — тек бас админге
  ➖ Админ өшіру    — тек бас админге
  ✏️ Ұпай өзгерту   — кез келген админге
"""

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import Config
from database import Database
from keyboards import admin_menu_keyboard, cancel_keyboard
from states import AdminStates

logger = logging.getLogger(__name__)

router = Router(name="admin")

MEDALS = ["🥇", "🥈", "🥉"]


def _place_prefix(index: int) -> str:
    if index < len(MEDALS):
        return MEDALS[index]
    return f"{index + 1}."


def register_admin_handlers(router_: Router, config: Config) -> None:

    async def _is_admin(user_id: int, db: Database) -> bool:
        return user_id == config.main_admin_id or await db.is_admin(user_id)

    # ------------------------------------------------------------------ #
    # /admin мәзірі
    # ------------------------------------------------------------------ #

    @router_.message(Command("admin"))
    async def cmd_admin(message: Message, db: Database, state: FSMContext) -> None:
        await state.clear()
        user_id = message.from_user.id
        if not await _is_admin(user_id, db):
            await message.reply("⛔ Бұл команда тек админдерге арналған.")
            return
        await message.answer("🛠 <b>Админ панелі</b>", reply_markup=admin_menu_keyboard())

    @router_.callback_query(F.data == "admin:cancel")
    async def cb_cancel(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await callback.message.edit_text("🛠 <b>Админ панелі</b>", reply_markup=admin_menu_keyboard())
        await callback.answer()

    # ------------------------------------------------------------------ #
    # 📊 Ойыншылар тізімі
    # ------------------------------------------------------------------ #

    @router_.callback_query(F.data == "admin:players")
    async def cb_players(callback: CallbackQuery, db: Database) -> None:
        if not await _is_admin(callback.from_user.id, db):
            await callback.answer("⛔ Рұқсат жоқ.", show_alert=True)
            return

        players = await db.list_players()
        if not players:
            await callback.message.edit_text(
                "📊 Әзірге тіркелген ойыншылар жоқ.", reply_markup=admin_menu_keyboard()
            )
            await callback.answer()
            return

        lines = ["📊 <b>Ойыншылар тізімі</b>\n"]
        for p in players:
            uname = f"@{p.username}" if p.username else "—"
            bonus = "✅" if p.bonus_active else "❌"
            lines.append(
                f"👤 {p.first_name or '—'} ({uname})\n"
                f"   ID: <code>{p.telegram_id}</code>\n"
                f"   🏆 Ұпай: {p.score} | ⭐ Жұлдыз: {p.stars}\n"
                f"   ✨ Бонус ×2: {bonus} | 🚪 Ашқаны: {p.doors_opened}\n"
            )
        text = "\n".join(lines)
        # Telegram хабарлама ұзындығы шектеулі — қажет болса қиямыз
        if len(text) > 4000:
            text = text[:3990] + "\n\n… (тізім қысқартылды)"

        await callback.message.edit_text(text, reply_markup=admin_menu_keyboard())
        await callback.answer()

    # ------------------------------------------------------------------ #
    # 🏆 Рейтинг
    # ------------------------------------------------------------------ #

    @router_.callback_query(F.data == "admin:rating")
    async def cb_rating(callback: CallbackQuery, db: Database) -> None:
        if not await _is_admin(callback.from_user.id, db):
            await callback.answer("⛔ Рұқсат жоқ.", show_alert=True)
            return

        top = await db.top_players(limit=20)
        if not top:
            await callback.message.edit_text(
                "🏆 Рейтинг әзірге бос.", reply_markup=admin_menu_keyboard()
            )
            await callback.answer()
            return

        lines = ["🏆 <b>Рейтинг</b>\n"]
        for i, p in enumerate(top):
            uname = f"@{p.username}" if p.username else (p.first_name or str(p.telegram_id))
            lines.append(f"{_place_prefix(i)} {uname} — {p.score} ұпай")

        await callback.message.edit_text("\n".join(lines), reply_markup=admin_menu_keyboard())
        await callback.answer()

    # ------------------------------------------------------------------ #
    # ➕ Админ қосу (тек бас админ)
    # ------------------------------------------------------------------ #

    @router_.callback_query(F.data == "admin:add_admin")
    async def cb_add_admin_start(callback: CallbackQuery, state: FSMContext) -> None:
        if callback.from_user.id != config.main_admin_id:
            await callback.answer("⛔ Тек бас админ ғана админ қоса алады.", show_alert=True)
            return
        await state.set_state(AdminStates.waiting_add_admin_id)
        await callback.message.edit_text(
            "➕ Жаңа админнің Telegram ID нөмірін жіберіңіз.\n"
            "(ID алу үшін @userinfobot сияқты ботты қолдануға болады)",
            reply_markup=cancel_keyboard(),
        )
        await callback.answer()

    @router_.message(AdminStates.waiting_add_admin_id)
    async def process_add_admin(message: Message, db: Database, state: FSMContext) -> None:
        if message.from_user.id != config.main_admin_id:
            return
        try:
            new_admin_id = int(message.text.strip())
        except (ValueError, AttributeError):
            await message.reply("❗ Telegram ID тек сан болуы керек. Қайталап көріңіз.")
            return

        await db.add_admin(new_admin_id, added_by=message.from_user.id)
        await state.clear()
        await message.answer(
            f"✅ <code>{new_admin_id}</code> енді админ болып тіркелді.",
            reply_markup=admin_menu_keyboard(),
        )

    # ------------------------------------------------------------------ #
    # ➖ Админ өшіру (тек бас админ)
    # ------------------------------------------------------------------ #

    @router_.callback_query(F.data == "admin:remove_admin")
    async def cb_remove_admin_start(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
        if callback.from_user.id != config.main_admin_id:
            await callback.answer("⛔ Тек бас админ ғана админді өшіре алады.", show_alert=True)
            return

        admins = await db.list_admins()
        if not admins:
            await callback.message.edit_text(
                "➖ Қосымша админдер жоқ.", reply_markup=admin_menu_keyboard()
            )
            await callback.answer()
            return

        await state.set_state(AdminStates.waiting_remove_admin_id)
        admins_list = "\n".join(f"• <code>{a}</code>" for a in admins)
        await callback.message.edit_text(
            f"➖ Өшірілетін админнің Telegram ID нөмірін жіберіңіз:\n\n{admins_list}",
            reply_markup=cancel_keyboard(),
        )
        await callback.answer()

    @router_.message(AdminStates.waiting_remove_admin_id)
    async def process_remove_admin(message: Message, db: Database, state: FSMContext) -> None:
        if message.from_user.id != config.main_admin_id:
            return
        try:
            target_id = int(message.text.strip())
        except (ValueError, AttributeError):
            await message.reply("❗ Telegram ID тек сан болуы керек. Қайталап көріңіз.")
            return

        removed = await db.remove_admin(target_id)
        await state.clear()
        if removed:
            await message.answer(
                f"✅ <code>{target_id}</code> админдіктен шығарылды.",
                reply_markup=admin_menu_keyboard(),
            )
        else:
            await message.answer(
                f"❗ <code>{target_id}</code> админдер тізімінде табылмады.",
                reply_markup=admin_menu_keyboard(),
            )

    # ------------------------------------------------------------------ #
    # ✏️ Ұпай өзгерту (кез келген админ)
    # ------------------------------------------------------------------ #

    @router_.callback_query(F.data == "admin:edit_score")
    async def cb_edit_score_start(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
        if not await _is_admin(callback.from_user.id, db):
            await callback.answer("⛔ Рұқсат жоқ.", show_alert=True)
            return
        await state.set_state(AdminStates.waiting_edit_score_id)
        await callback.message.edit_text(
            "✏️ Ұпайын өзгерткіңіз келетін ойыншының Telegram ID нөмірін жіберіңіз.",
            reply_markup=cancel_keyboard(),
        )
        await callback.answer()

    @router_.message(AdminStates.waiting_edit_score_id)
    async def process_edit_score_id(message: Message, db: Database, state: FSMContext) -> None:
        try:
            target_id = int(message.text.strip())
        except (ValueError, AttributeError):
            await message.reply("❗ Telegram ID тек сан болуы керек. Қайталап көріңіз.")
            return

        player = await db.get_player(target_id)
        if player is None:
            await message.reply("❗ Бұл ID бойынша ойыншы табылмады. Қайталап көріңіз немесе бас тартыңыз.")
            return

        await state.update_data(target_id=target_id)
        await state.set_state(AdminStates.waiting_edit_score_value)
        await message.reply(
            f"Ағымдағы ұпай: {player.score}\n\n"
            "Жаңа ұпай мәнін жіберіңіз (толық сан, мыс. 150), "
            "немесе қосу/азайту үшін +20 немесе -10 түрінде жазыңыз."
        )

    @router_.message(AdminStates.waiting_edit_score_value)
    async def process_edit_score_value(message: Message, db: Database, state: FSMContext) -> None:
        data = await state.get_data()
        target_id = data.get("target_id")
        player = await db.get_player(target_id)
        if player is None:
            await state.clear()
            await message.reply("❗ Ойыншы табылмады. Әрекет тоқтатылды.")
            return

        raw = message.text.strip()
        try:
            if raw.startswith("+") or raw.startswith("-"):
                player.score = max(0, player.score + int(raw))
            else:
                player.score = max(0, int(raw))
        except ValueError:
            await message.reply("❗ Дұрыс сан форматын енгізіңіз (мыс. 150, +20, -10).")
            return

        await db.update_player(player)
        await state.clear()
        await message.answer(
            f"✅ Ойыншының ({target_id}) ұпайы жаңартылды: {player.score}",
            reply_markup=admin_menu_keyboard(),
        )
