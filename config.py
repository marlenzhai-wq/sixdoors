"""
Боттың негізгі баптаулары.
Барлық құпия мәліметтер (токен, ID-лер) .env файлынан оқылады.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    bot_token: str
    main_admin_id: int
    channel_id: int
    db_path: str = "database.db"
    win_score: int = 200


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN")
    main_admin = os.getenv("MAIN_ADMIN_ID")
    channel_id = os.getenv("CHANNEL_ID")
    db_path = os.getenv("DB_PATH", "database.db")
    win_score = os.getenv("WIN_SCORE", "200")

    if not token:
        raise RuntimeError("BOT_TOKEN орнатылмаған! .env файлын тексеріңіз.")
    if not main_admin:
        raise RuntimeError("MAIN_ADMIN_ID орнатылмаған! .env файлын тексеріңіз.")
    if not channel_id:
        raise RuntimeError("CHANNEL_ID орнатылмаған! .env файлын тексеріңіз.")

    return Config(
        bot_token=token,
        main_admin_id=int(main_admin),
        channel_id=int(channel_id),
        db_path=db_path,
        win_score=int(win_score),
    )
