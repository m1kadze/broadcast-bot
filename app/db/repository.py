from typing import Optional

import aiosqlite

from app.models.chat import Chat


class ChatRepository:
    _SELECT = (
        "SELECT chat_id, title, interval_sec, text, payload_json, "
        "topic_id, enabled, sent_ok, sent_fail, last_sent_at, last_error, "
        "active_from, active_to, notify_errors FROM chats"
    )

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: aiosqlite.Connection

    async def init(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id      INTEGER NOT NULL UNIQUE,
                title        TEXT    NOT NULL,
                interval_sec INTEGER NOT NULL DEFAULT 3600,
                text         TEXT    NOT NULL DEFAULT '',
                payload_json TEXT,
                topic_id     INTEGER,
                enabled      INTEGER NOT NULL DEFAULT 0,
                sent_ok      INTEGER NOT NULL DEFAULT 0,
                sent_fail    INTEGER NOT NULL DEFAULT 0,
                last_sent_at TEXT,
                last_error   TEXT
            )
        """)
        cur = await self._conn.execute("PRAGMA table_info(chats)")
        cols = {row[1] for row in await cur.fetchall()}
        for col, definition in (
            ("payload_json", "TEXT"),
            ("topic_id", "INTEGER"),
            ("last_error", "TEXT"),
            ("active_from", "INTEGER"),
            ("active_to", "INTEGER"),
            ("notify_errors", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col not in cols:
                await self._conn.execute(f"ALTER TABLE chats ADD COLUMN {col} {definition}")
        await self._conn.commit()

    async def close(self) -> None:
        await self._conn.close()

    def _to_chat(self, row) -> Chat:
        return Chat(
            chat_id=row[0],
            title=row[1],
            interval_sec=row[2],
            text=row[3],
            payload_json=row[4],
            topic_id=row[5],
            enabled=bool(row[6]),
            sent_ok=row[7],
            sent_fail=row[8],
            last_sent_at=row[9],
            last_error=row[10],
            active_from=row[11],
            active_to=row[12],
            notify_errors=bool(row[13]),
        )

    async def get(self, chat_id: int) -> Optional[Chat]:
        cur = await self._conn.execute(f"{self._SELECT} WHERE chat_id = ?", (chat_id,))
        row = await cur.fetchone()
        return self._to_chat(row) if row else None

    async def list_all(self) -> list[Chat]:
        cur = await self._conn.execute(f"{self._SELECT} ORDER BY title")
        rows = await cur.fetchall()
        return [self._to_chat(r) for r in rows]

    async def list_enabled(self) -> list[Chat]:
        cur = await self._conn.execute(f"{self._SELECT} WHERE enabled = 1")
        rows = await cur.fetchall()
        return [self._to_chat(r) for r in rows]

    async def get_stats(self) -> tuple[int, int, int]:
        cur = await self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(sent_ok), 0), COALESCE(SUM(sent_fail), 0) FROM chats"
        )
        row = await cur.fetchone()
        return int(row[0]), int(row[1]), int(row[2])

    async def add_or_update(self, chat_id: int, title: str) -> None:
        await self._conn.execute(
            "INSERT INTO chats (chat_id, title) VALUES (?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title",
            (chat_id, title),
        )
        await self._conn.commit()

    async def set_enabled(self, chat_id: int, enabled: bool) -> None:
        await self._conn.execute(
            "UPDATE chats SET enabled = ? WHERE chat_id = ?", (int(enabled), chat_id)
        )
        await self._conn.commit()

    async def set_all_enabled(self, enabled: bool) -> None:
        await self._conn.execute("UPDATE chats SET enabled = ?", (int(enabled),))
        await self._conn.commit()

    async def update_interval(self, chat_id: int, interval_sec: int) -> None:
        await self._conn.execute(
            "UPDATE chats SET interval_sec = ? WHERE chat_id = ?", (interval_sec, chat_id)
        )
        await self._conn.commit()

    async def update_topic(self, chat_id: int, topic_id: Optional[int]) -> None:
        await self._conn.execute(
            "UPDATE chats SET topic_id = ? WHERE chat_id = ?", (topic_id, chat_id)
        )
        await self._conn.commit()

    async def set_notify_errors(self, chat_id: int, notify_errors: bool) -> None:
        await self._conn.execute(
            "UPDATE chats SET notify_errors = ? WHERE chat_id = ?",
            (int(notify_errors), chat_id),
        )
        await self._conn.commit()

    async def update_time_window(
        self, chat_id: int, active_from: Optional[int], active_to: Optional[int]
    ) -> None:
        await self._conn.execute(
            "UPDATE chats SET active_from = ?, active_to = ? WHERE chat_id = ?",
            (active_from, active_to, chat_id),
        )
        await self._conn.commit()

    async def update_payload(self, chat_id: int, text: str, payload_json: str) -> None:
        await self._conn.execute(
            "UPDATE chats SET text = ?, payload_json = ? WHERE chat_id = ?",
            (text, payload_json, chat_id),
        )
        await self._conn.commit()

    async def delete(self, chat_id: int) -> None:
        await self._conn.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
        await self._conn.commit()

    async def increment_sent(
        self, chat_id: int, ok: bool, ts: str, error: Optional[str] = None
    ) -> None:
        if ok:
            sql = "UPDATE chats SET sent_ok = sent_ok + 1, last_sent_at = ?, last_error = ? WHERE chat_id = ?"
        else:
            sql = "UPDATE chats SET sent_fail = sent_fail + 1, last_sent_at = ?, last_error = ? WHERE chat_id = ?"
        await self._conn.execute(sql, (ts, None if ok else error, chat_id))
        await self._conn.commit()


class MediaRepository:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: aiosqlite.Connection

    async def init(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS media (
                file_unique_id TEXT PRIMARY KEY,
                filename       TEXT NOT NULL DEFAULT '',
                data           BLOB NOT NULL
            )
        """)
        await self._conn.commit()

    async def close(self) -> None:
        await self._conn.close()

    async def save(self, file_unique_id: str, filename: str, data: bytes) -> None:
        await self._conn.execute(
            "INSERT INTO media (file_unique_id, filename, data) VALUES (?, ?, ?) "
            "ON CONFLICT(file_unique_id) DO UPDATE SET filename = excluded.filename, data = excluded.data",
            (file_unique_id, filename, data),
        )
        await self._conn.commit()

    async def get(self, file_unique_id: str) -> Optional[bytes]:
        cur = await self._conn.execute(
            "SELECT data FROM media WHERE file_unique_id = ?", (file_unique_id,)
        )
        row = await cur.fetchone()
        return bytes(row[0]) if row else None
