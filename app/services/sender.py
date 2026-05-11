import asyncio
import logging
from datetime import datetime, timezone

from telethon.errors import FloodWaitError

from app.db.repository import ChatRepository
from app.models.chat import Chat
from app.models.payload import payload_from_json
from app.services.media import MediaService

log = logging.getLogger(__name__)


class SenderService:
    _TICK = 5
    _FLOOD_DELAY = 0.5

    def __init__(self, chat_repo: ChatRepository, media_service: MediaService) -> None:
        self._chat_repo = chat_repo
        self._media = media_service

    async def run(self) -> None:
        log.info("Sender loop started")
        while True:
            await asyncio.sleep(self._TICK)
            await self._tick()

    async def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        for chat in await self._chat_repo.list_enabled():
            if self._is_due(chat, now):
                await self._send_chat(chat, now)
                await asyncio.sleep(self._FLOOD_DELAY)

    def _is_due(self, chat: Chat, now: datetime) -> bool:
        if not chat.payload_json and not chat.text.strip():
            return False
        if not chat.last_sent_at:
            return True
        try:
            last = datetime.fromisoformat(chat.last_sent_at)
        except ValueError:
            return True
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        return (now - last).total_seconds() >= chat.interval_sec

    async def _send_chat(self, chat: Chat, now: datetime) -> None:
        try:
            if chat.payload_json:
                payload = payload_from_json(chat.payload_json)
                await self._media.send_payload(chat.chat_id, payload, chat.topic_id)
            else:
                await self._media.send_text(chat.chat_id, chat.text, chat.topic_id)
            await self._chat_repo.increment_sent(chat.chat_id, True, now.isoformat())
        except FloodWaitError as e:
            log.warning("FloodWait: chat %d (%s), waiting %ds", chat.chat_id, chat.title, e.seconds)
            await asyncio.sleep(e.seconds)
        except Exception as e:
            log.error("Failed to send to chat %d (%s)", chat.chat_id, chat.title, exc_info=True)
            await self._chat_repo.increment_sent(
                chat.chat_id, False, now.isoformat(), error=str(e)
            )
