"""
Дерекқор қабаты (SQLite, aiosqlite арқылы асинхронды).

Кестелер:
    players            — ойыншылар
    admins             — қосымша админдер (бас админ config арқылы беріледі)
    pending_selections — /allow командасынан кейін жасалған, әлі таңдалмаған есіктер
    game_state         — ойынның глобалды жалаушалары (мыс. жеңімпаз жарияланды ма)
"""

import json
import logging
import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import aiosqlite

logger = logging.getLogger(__name__)

# Есіктердің мүмкін нәтижелер жиыны
DOOR_POOL = [
    {"type": "star", "value": 10, "label": "⭐ +10 жұлдыз"},
    {"type": "star", "value": 5, "label": "⭐ +5 жұлдыз"},
    {"type": "point", "value": 20, "label": "🏆 +20 ұпай"},
    {"type": "bomb", "value": 0, "label": "💣 Бомба"},
    {"type": "empty", "value": 0, "label": "❌ Бос"},
    {"type": "bonus", "value": 0, "label": "✨ Бонус ×2"},
]


@dataclass
class Player:
    telegram_id: int
    username: Optional[str]
    first_name: Optional[str]
    score: int = 0
    stars: int = 0
    bonus_active: int = 0
    doors_opened: int = 0


@dataclass
class PendingSelection:
    id: int
    telegram_id: int
    channel_message_id: int
    doors: list = field(default_factory=list)
    chosen: int = 0


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._create_tables()
        logger.info("Дерекқорға қосылды: %s", self.db_path)

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    async def _create_tables(self) -> None:
        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS players (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                score INTEGER NOT NULL DEFAULT 0,
                stars INTEGER NOT NULL DEFAULT 0,
                bonus_active INTEGER NOT NULL DEFAULT 0,
                doors_opened INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS admins (
                telegram_id INTEGER PRIMARY KEY,
                added_by INTEGER,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS pending_selections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                channel_message_id INTEGER NOT NULL,
                doors TEXT NOT NULL,
                chosen INTEGER NOT NULL DEFAULT 0,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS game_state (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """
        )
        await self._conn.commit()

    # ------------------------------------------------------------------ #
    # Ойыншылар
    # ------------------------------------------------------------------ #

    async def get_or_create_player(
        self, telegram_id: int, username: Optional[str], first_name: Optional[str]
    ) -> Player:
        cur = await self._conn.execute(
            "SELECT * FROM players WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cur.fetchone()
        if row is None:
            await self._conn.execute(
                "INSERT INTO players (telegram_id, username, first_name) VALUES (?, ?, ?)",
                (telegram_id, username, first_name),
            )
            await self._conn.commit()
            return Player(telegram_id=telegram_id, username=username, first_name=first_name)

        # Username/аты өзгерген болса, жаңартып қоямыз
        if row["username"] != username or row["first_name"] != first_name:
            await self._conn.execute(
                "UPDATE players SET username = ?, first_name = ? WHERE telegram_id = ?",
                (username, first_name, telegram_id),
            )
            await self._conn.commit()

        return self._row_to_player(row, username=username, first_name=first_name)

    async def get_player(self, telegram_id: int) -> Optional[Player]:
        cur = await self._conn.execute(
            "SELECT * FROM players WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cur.fetchone()
        return self._row_to_player(row) if row else None

    async def update_player(self, player: Player) -> None:
        await self._conn.execute(
            """
            UPDATE players
               SET score = ?, stars = ?, bonus_active = ?, doors_opened = ?
             WHERE telegram_id = ?
            """,
            (
                player.score,
                player.stars,
                player.bonus_active,
                player.doors_opened,
                player.telegram_id,
            ),
        )
        await self._conn.commit()

    async def list_players(self) -> list[Player]:
        cur = await self._conn.execute("SELECT * FROM players ORDER BY score DESC")
        rows = await cur.fetchall()
        return [self._row_to_player(r) for r in rows]

    async def top_players(self, limit: int = 10) -> list[Player]:
        cur = await self._conn.execute(
            "SELECT * FROM players ORDER BY score DESC LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [self._row_to_player(r) for r in rows]

    @staticmethod
    def _row_to_player(row, username=None, first_name=None) -> Player:
        return Player(
            telegram_id=row["telegram_id"],
            username=username if username is not None else row["username"],
            first_name=first_name if first_name is not None else row["first_name"],
            score=row["score"],
            stars=row["stars"],
            bonus_active=row["bonus_active"],
            doors_opened=row["doors_opened"],
        )

    # ------------------------------------------------------------------ #
    # Админдер
    # ------------------------------------------------------------------ #

    async def add_admin(self, telegram_id: int, added_by: int) -> None:
        await self._conn.execute(
            "INSERT OR IGNORE INTO admins (telegram_id, added_by, created_at) VALUES (?, ?, ?)",
            (telegram_id, added_by, datetime.utcnow().isoformat()),
        )
        await self._conn.commit()

    async def remove_admin(self, telegram_id: int) -> bool:
        cur = await self._conn.execute(
            "DELETE FROM admins WHERE telegram_id = ?", (telegram_id,)
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def is_admin(self, telegram_id: int) -> bool:
        cur = await self._conn.execute(
            "SELECT 1 FROM admins WHERE telegram_id = ?", (telegram_id,)
        )
        return await cur.fetchone() is not None

    async def list_admins(self) -> list[int]:
        cur = await self._conn.execute("SELECT telegram_id FROM admins")
        rows = await cur.fetchall()
        return [r["telegram_id"] for r in rows]

    # ------------------------------------------------------------------ #
    # Есік таңдау (pending selections)
    # ------------------------------------------------------------------ #

    async def create_pending_selection(
        self, telegram_id: int, channel_message_id: int
    ) -> PendingSelection:
        doors = DOOR_POOL.copy()
        random.shuffle(doors)
        doors_json = json.dumps(doors, ensure_ascii=False)
        cur = await self._conn.execute(
            """
            INSERT INTO pending_selections (telegram_id, channel_message_id, doors, chosen, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (telegram_id, channel_message_id, doors_json, datetime.utcnow().isoformat()),
        )
        await self._conn.commit()
        return PendingSelection(
            id=cur.lastrowid,
            telegram_id=telegram_id,
            channel_message_id=channel_message_id,
            doors=doors,
            chosen=0,
        )

    async def get_pending_selection(self, pending_id: int) -> Optional[PendingSelection]:
        cur = await self._conn.execute(
            "SELECT * FROM pending_selections WHERE id = ?", (pending_id,)
        )
        row = await cur.fetchone()
        if row is None:
            return None
        return PendingSelection(
            id=row["id"],
            telegram_id=row["telegram_id"],
            channel_message_id=row["channel_message_id"],
            doors=json.loads(row["doors"]),
            chosen=row["chosen"],
        )

    async def mark_pending_chosen(self, pending_id: int) -> None:
        await self._conn.execute(
            "UPDATE pending_selections SET chosen = 1 WHERE id = ?", (pending_id,)
        )
        await self._conn.commit()

    # ------------------------------------------------------------------ #
    # Ойын жағдайы
    # ------------------------------------------------------------------ #

    async def is_winner_declared(self) -> bool:
        cur = await self._conn.execute(
            "SELECT value FROM game_state WHERE key = 'winner_declared'"
        )
        row = await cur.fetchone()
        return bool(row and row["value"] == "1")

    async def set_winner_declared(self) -> None:
        await self._conn.execute(
            "INSERT INTO game_state (key, value) VALUES ('winner_declared', '1') "
            "ON CONFLICT(key) DO UPDATE SET value = '1'"
        )
        await self._conn.commit()
