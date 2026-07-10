"""
«6 Есік» Telegram бот — негізгі іске қосу файлы.

Іске қосу:
    python main.py
"""

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import TelegramObject

from config import load_config
from database import Database
from handlers.admin import register_admin_handlers
from handlers.admin import router as admin_router
from handlers.allow import register_allow_handler
from handlers.allow import router as allow_router
from handlers.doors import register_doors_handler
from handlers.doors import router as doors_router
from utils.logger import setup_logging

logger = logging.getLogger(__name__)


class DatabaseMiddleware(BaseMiddleware):
    """Әр update-ке дерекқор объектісін data['db'] арқылы қосады."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        data["db"] = self.db
        return await handler(event, data)


async def main() -> None:
    setup_logging()
    config = load_config()

    db = Database(config.db_path)
    await db.connect()

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.middleware(DatabaseMiddleware(db))

    # Хэндлерлерді chat_id / config тәуелділіктерімен тіркейміз
    register_allow_handler(allow_router, config)
    register_doors_handler(doors_router, config)
    register_admin_handlers(admin_router, config)

    dp.include_router(allow_router)
    dp.include_router(doors_router)
    dp.include_router(admin_router)

    logger.info("Бот іске қосылуда...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот тоқтатылды.")
