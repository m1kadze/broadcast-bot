from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.db.repository import ChatRepository
from app.services.media import MediaService


class DependencyMiddleware(BaseMiddleware):
    def __init__(self, chat_repo: ChatRepository, media_service: MediaService) -> None:
        self.chat_repo = chat_repo
        self.media_service = media_service

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["chat_repo"] = self.chat_repo
        data["media_service"] = self.media_service
        return await handler(event, data)
