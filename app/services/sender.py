import asyncio
import html
import logging
from datetime import datetime, timezone

from aiogram import Bot
from telethon.errors import FloodWaitError

from config import ADMIN_IDS
from app.db.repository import ChatRepository
from app.models.chat import Chat
from app.models.payload import payload_from_json
from app.services.media import MediaService
from app.utils import MSK, is_within_window

log = logging.getLogger(__name__)


class SenderService:
    _TICK = 5
    _FLOOD_DELAY = 0.5

    def __init__(self, chat_repo: ChatRepository, media_service: MediaService, bot: Bot) -> None:
        self._chat_repo = chat_repo
        self._media = media_service
        self._bot = bot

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
        if not is_within_window(chat.active_from, chat.active_to, now.astimezone(MSK)):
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
            if chat.notify_errors:
                await self._notify_error(chat, e)

    async def _notify_error(self, chat: Chat, error: Exception) -> None:
        text = (
            "⚠️ <b>Ошибка отправки</b>\n"
            f"• Чат: <b>{html.escape(chat.title)}</b> (<code>{chat.chat_id}</code>)\n"
            f"• Ошибка: <code>{html.escape(str(error)[:300])}</code>"
        )
        for admin_id in ADMIN_IDS:
            try:
                await self._bot.send_message(admin_id, text)
            except Exception:
                log.error("Failed to notify admin %d about chat error", admin_id, exc_info=True)
