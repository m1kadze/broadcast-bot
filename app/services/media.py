from __future__ import annotations

import asyncio
import logging
import os
from io import BytesIO
from typing import TYPE_CHECKING, Awaitable, Callable, Optional

from aiogram.types import Message
from aiogram.utils.text_decorations import html_decoration
from telethon.utils import get_peer_id

from app.db.repository import MediaRepository
from app.models.payload import (
    MediaGroupItem,
    MediaGroupPayload,
    MediaPayload,
    MediaType,
    Payload,
    TextPayload,
)

if TYPE_CHECKING:
    from telethon import TelegramClient

log = logging.getLogger(__name__)

OnGroupComplete = Callable[[int, MediaGroupPayload, str], Awaitable[None]]


def _to_html(text: str, entities) -> str:
    if not text:
        return ""
    return html_decoration.unparse(text, entities) if entities else text


def _file_ext(file_name: Optional[str], default: str) -> str:
    if file_name:
        ext = os.path.splitext(file_name)[1]
        if ext:
            return ext
    return default


_MEDIA_EXT = {
    MediaType.PHOTO: ".jpg",
    MediaType.VIDEO: ".mp4",
    MediaType.ANIMATION: ".gif",
}


def _named_buffer(data: bytes, media_id: str, media_type: MediaType) -> BytesIO:
    buf = BytesIO(data)
    buf.name = f"{media_id}{_MEDIA_EXT[media_type]}"
    return buf


class MediaService:
    def __init__(self, client: "TelegramClient", media_repo: MediaRepository) -> None:
        self._client = client
        self._repo = media_repo
        self._groups: dict[tuple[int, str], dict] = {}
        self._tasks: dict[tuple[int, str], asyncio.Task] = {}

    @property
    def is_connected(self) -> bool:
        return self._client.is_connected()

    async def build_payload(self, message: Message) -> Optional[tuple[Payload, str]]:
        if message.text:
            return TextPayload(_to_html(message.text, message.entities)), message.text
        return await self._download_item(message)

    async def handle_media_group(
        self, message: Message, chat_id: int, on_complete: OnGroupComplete
    ) -> bool:
        if not message.media_group_id:
            return False
        key = (message.from_user.id, message.media_group_id)
        entry = self._groups.setdefault(key, {"chat_id": chat_id, "items": []})
        result = await self._download_item(message)
        if result:
            entry["items"].append(result)
        task = self._tasks.get(key)
        if task:
            task.cancel()
        self._tasks[key] = asyncio.create_task(self._finalize_group(key, on_complete))
        return True

    async def send_payload(
        self, chat_id: int, payload: Payload, topic_id: Optional[int] = None
    ) -> None:
        await self._ensure_connected()
        if isinstance(payload, TextPayload):
            await self._client.send_message(
                chat_id, payload.text_html, parse_mode="html", reply_to=topic_id
            )
        elif isinstance(payload, MediaPayload):
            if not payload.media_id:
                return
            data = await self._repo.get(payload.media_id)
            if data:
                await self._client.send_file(
                    chat_id,
                    _named_buffer(data, payload.media_id, payload.media_type),
                    caption=payload.caption_html or None,
                    parse_mode="html",
                    reply_to=topic_id,
                )
        elif isinstance(payload, MediaGroupPayload):
            files, captions = [], []
            for item in payload.items:
                if not item.media_id:
                    continue
                data = await self._repo.get(item.media_id)
                if data:
                    files.append(_named_buffer(data, item.media_id, item.media_type))
                    captions.append(item.caption_html or "")
            if files:
                await self._client.send_file(
                    chat_id, files, caption=captions, parse_mode="html", reply_to=topic_id
                )

    async def send_text(self, chat_id: int, text: str, topic_id: Optional[int] = None) -> None:
        await self._ensure_connected()
        await self._client.send_message(chat_id, text, parse_mode="html", reply_to=topic_id)

    async def resolve_chat(self, text: str) -> Optional[dict]:
        await self._ensure_connected()
        text = text.strip()
        if text.lstrip("-").isdigit():
            return await self._resolve_by_id(int(text))
        try:
            entity = await self._client.get_entity(text)
        except Exception:
            return None
        chat_id = get_peer_id(entity)
        title = (
            getattr(entity, "title", None)
            or getattr(entity, "first_name", None)
            or str(chat_id)
        )
        return {"chat_id": chat_id, "title": title}

    async def get_entity_title(self, chat_id: int) -> str:
        await self._ensure_connected()
        result = await self._resolve_by_id(chat_id)
        return result["title"]

    async def shutdown(self) -> None:
        if self._tasks:
            log.info("Waiting for %d pending media group tasks...", len(self._tasks))
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)
            self._tasks.clear()
            self._groups.clear()

    async def _ensure_connected(self) -> None:
        if not self._client.is_connected():
            log.warning("Userbot disconnected — reconnecting...")
            await self._client.connect()

    async def _resolve_by_id(self, chat_id: int) -> dict:
        try:
            entity = await self._client.get_entity(chat_id)
            title = getattr(entity, "title", None) or str(chat_id)
        except Exception:
            title = str(chat_id)
        return {"chat_id": chat_id, "title": title}

    async def _save_media(
        self,
        media_obj,
        media_type: MediaType,
        default_ext: str,
        caption_html: str,
        caption_text: str,
        bot,
    ) -> tuple[MediaPayload, str]:
        fuid = media_obj.file_unique_id
        ext = _file_ext(getattr(media_obj, "file_name", None), default_ext)
        await self._save(media_obj, bot, fuid, f"{fuid}{ext}")
        return MediaPayload(media_type, fuid, caption_html), caption_text

    async def _download_item(self, message: Message) -> Optional[tuple[MediaPayload, str]]:
        caption_text = message.caption or ""
        caption_html = _to_html(caption_text, message.caption_entities)
        bot = message.bot

        if message.photo:
            return await self._save_media(message.photo[-1], MediaType.PHOTO, ".jpg", caption_html, caption_text, bot)
        if message.video:
            return await self._save_media(message.video, MediaType.VIDEO, ".mp4", caption_html, caption_text, bot)
        if message.animation:
            return await self._save_media(message.animation, MediaType.ANIMATION, ".mp4", caption_html, caption_text, bot)
        if message.document:
            media = message.document
            mime = media.mime_type or ""
            if mime.startswith("image/"):
                return await self._save_media(media, MediaType.PHOTO, ".jpg", caption_html, caption_text, bot)
            if mime == "video/mp4":
                return await self._save_media(media, MediaType.VIDEO, ".mp4", caption_html, caption_text, bot)
            if mime == "image/gif":
                return await self._save_media(media, MediaType.ANIMATION, ".gif", caption_html, caption_text, bot)
        return None

    async def _save(self, media_obj, bot, file_unique_id: str, filename: str) -> None:
        buf = BytesIO()
        await bot.download(media_obj, destination=buf)
        await self._repo.save(file_unique_id, filename, buf.getvalue())

    async def _finalize_group(self, key: tuple[int, str], on_complete: OnGroupComplete) -> None:
        try:
            await asyncio.sleep(1.0)
        except asyncio.CancelledError:
            return
        entry = self._groups.pop(key, None)
        self._tasks.pop(key, None)
        if not entry or not entry["items"]:
            return
        payload = MediaGroupPayload(
            items=[
                MediaGroupItem(
                    media_type=mp.media_type,
                    media_id=mp.media_id,
                    caption_html=mp.caption_html,
                )
                for mp, _ in entry["items"]
            ]
        )
        text_preview = entry["items"][0][1]
        await on_complete(entry["chat_id"], payload, text_preview)
