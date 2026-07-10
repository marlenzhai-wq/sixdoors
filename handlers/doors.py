"""
Есік таңдау callback-терін өңдейтін модуль.

Пайдаланушы жеке чатта 6 батырманың біреуін басады.
Бот:
  * бұл батырма шынымен сол пайдаланушыға арналғанын тексереді;
  * бұрын таңдалмағанын тексереді;
  * нәтижені ашып, ұпай/жұлдыз/бонус/бомба логикасын қолданады;
  * арнадағы тапсырма хабарламасына Reply ретінде нәтижені жариялайды;
  * 200 ұпайға жеткен алғашқы ойыншыны жеңімпаз деп жариялайды.
"""

import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from config import Config
from database import Database

logger = logging.getLogger(__name__)

router = Router(name="doors")


def register_doors_handler(router_: Router, config: Config) -> None:

    @router_.callback_query(F.data.startswith("door:"))
    async def handle_door_click(callback: CallbackQuery, bot: Bot, db: Database) -> None:
        try:
            _, pending_id_str, door_index_str = callback.data.split(":")
            pending_id = int(pending_id_str)
            door_index = int(door_index_str)
        except (ValueError, AttributeError):
            await callback.answer("❗ Қате деректер.", show_alert=True)
            return

        pending = await db.get_pending_selection(pending_id)
        if pending is None:
            await callback.answer("❗ Бұл сессия табылмады немесе мерзімі өтіп кетті.", show_alert=True)
            return

        clicker_id = callback.from_user.id

        # Батырмалар тек сол ойыншыға арналған
        if clicker_id != pending.telegram_id:
            await callback.answer("❌ Бұл есіктер сізге арналмаған.", show_alert=True)
            return

        # Бұрын таңдалған ба
        if pending.chosen:
            await callback.answer("❌ Сіз бұл мүмкіндікті пайдаланып қойдыңыз.", show_alert=True)
            return

        door_result = pending.doors[door_index]
        await db.mark_pending_chosen(pending_id)

        player = await db.get_player(clicker_id)
        if player is None:
            await callback.answer("❗ Ойыншы табылмады.", show_alert=True)
            return

        result_type = door_result["type"]
        result_value = door_result["value"]
        bonus_was_active = bool(player.bonus_active)
        bonus_consumed = False

        if result_type == "star":
            value = result_value * 2 if bonus_was_active else result_value
            player.stars += value
            if bonus_was_active:
                bonus_consumed = True
            reward_text = f"⭐ +{value} жұлдыз" + (" (Бонус ×2 қолданылды)" if bonus_was_active else "")

        elif result_type == "point":
            value = result_value * 2 if bonus_was_active else result_value
            player.score += value
            if bonus_was_active:
                bonus_consumed = True
            reward_text = f"🏆 +{value} ұпай" + (" (Бонус ×2 қолданылды)" if bonus_was_active else "")

        elif result_type == "bomb":
            player.score = 0
            reward_text = "💣 Бомба! Барлық ұпайыңыз нөлге түсті."

        elif result_type == "bonus":
            player.bonus_active = 1
            reward_text = "✨ Бонус ×2 белсендірілді! Келесі сыйлығыңыз екі еселенеді."

        else:  # empty
            reward_text = "❌ Бос. Ешқандай өзгеріс болмады."

        if bonus_consumed:
            player.bonus_active = 0

        player.doors_opened += 1
        await db.update_player(player)

        # Пайдаланушыға жеке чатта нәтижені көрсету
        try:
            await callback.message.edit_text(
                "🚪 <b>Есік ашылды!</b>\n\n"
                f"{reward_text}\n\n"
                f"Жалпы ұпай: {player.score}\n"
                f"⭐ Жұлдыз: {player.stars}"
            )
        except TelegramBadRequest:
            pass
        await callback.answer()

        # Арнадағы тапсырма хабарламасына Reply
        username = f"@{callback.from_user.username}" if callback.from_user.username else callback.from_user.full_name
        try:
            await bot.send_message(
                chat_id=config.channel_id,
                reply_to_message_id=pending.channel_message_id,
                text=f"🎉 {username} есікті ашты!\n\nНәтиже:\n{reward_text}",
            )
        except TelegramBadRequest as exc:
            logger.warning("Арнаға хабарлама жіберу мүмкін болмады: %s", exc)

        # Жеңіс шарты
        if player.score >= config.win_score and not await db.is_winner_declared():
            await db.set_winner_declared()
            try:
                await bot.send_message(
                    chat_id=config.channel_id,
                    text=(
                        f"🏆🎉 <b>ЖЕҢІМПАЗ АНЫҚТАЛДЫ!</b> 🎉🏆\n\n"
                        f"{username} {config.win_score} ұпай жинап, «6 Есік» ойынының "
                        "жеңімпазы атанды! Құттықтаймыз! 🥳"
                    ),
                )
            except TelegramBadRequest as exc:
                logger.warning("Жеңімпаз туралы хабарлама жіберу мүмкін болмады: %s", exc)
