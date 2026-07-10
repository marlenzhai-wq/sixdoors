"""
/allow командасын өңдейтін модуль.

Админ арнада (немесе арнаға тіркелген талқылау тобында) дұрыс жауап
берген қатысушының хабарламасына Reply ретінде /allow деп жазады.
Бот сол хабарламадан қатысушыны анықтап, оның жеке чатына 6 есік
таңдауға арналған хабарлама жібереді.
"""

import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import Message

from config import Config
from database import Database
from keyboards import doors_keyboard

logger = logging.getLogger(__name__)

router = Router(name="allow")


def register_allow_handler(router_: Router, config: Config) -> None:
    """chat_id белгілі болғаннан кейін нақты хэндлерді тіркейміз."""

    @router_.message(Command("allow"), F.chat.id == config.channel_id)
    async def handle_allow(message: Message, bot: Bot, db: Database) -> None:
        # 1. Команда тек Reply ретінде қолданылуы керек
        if message.reply_to_message is None:
            await message.reply(
                "❗ /allow командасын тек қатысушының хабарламасына Reply "
                "ретінде жазу керек."
            )
            return

        # 2. Команданы жазған адам админ болуы керек
        admin_id = message.from_user.id if message.from_user else None
        if admin_id is None:
            return

        is_main = admin_id == config.main_admin_id
        is_admin = is_main or await db.is_admin(admin_id)
        if not is_admin:
            await message.reply("⛔ Бұл команданы тек админдер қолдана алады.")
            return

        target_message = message.reply_to_message
        if target_message.from_user is None or target_message.from_user.is_bot:
            await message.reply("❗ Ойыншыны анықтау мүмкін болмады.")
            return

        target_user = target_message.from_user

        # 3. Қатысушыны тіркейміз (алдын ала /start қажет емес)
        await db.get_or_create_player(
            telegram_id=target_user.id,
            username=target_user.username,
            first_name=target_user.first_name,
        )

        # 4. Осы нақты рұқсатқа арналған 6 есікті кездейсоқ араластырып жасаймыз
        pending = await db.create_pending_selection(
            telegram_id=target_user.id,
            channel_message_id=target_message.message_id,
        )

        text = (
            "🎉 <b>Құттықтаймыз!</b>\n\n"
            "Сіз тапсырманы дұрыс орындадыңыз.\n\n"
            "🚪 Бір есікті таңдаңыз."
        )

        try:
            await bot.send_message(
                chat_id=target_user.id,
                text=text,
                reply_markup=doors_keyboard(pending.id),
            )
        except TelegramForbiddenError:
            logger.warning(
                "Ойыншыға (%s) хабарлама жіберу мүмкін болмады — бот бұғатталған "
                "немесе ол ботпен әлі сөйлеспеген.",
                target_user.id,
            )
            await message.reply(
                f"❗ @{target_user.username or target_user.id} ойыншысына жеке "
                "хабарлама жіберу мүмкін болмады. Ойыншы алдымен ботпен жеке "
                "чатта бір рет сөйлесуі керек (мысалы, боттың профиліне өтіп, "
                "'Start' батырмасын басу)."
            )
            return

        await message.reply(
            f"✅ @{target_user.username or target_user.id} үшін есік таңдау "
            "жеке чатқа жіберілді."
        )
