import asyncio
import getpass
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

from config import API_HASH, API_ID, BOT_TOKEN, DB_PATH, SESSION_NAME
from app.db.repository import ChatRepository, MediaRepository
from app.handlers import router
from app.middleware import DependencyMiddleware
from app.services.media import MediaService
from app.services.sender import SenderService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
# Подавляем шум от библиотек
for _lib in ("aiogram", "telethon", "aiosqlite"):
    logging.getLogger(_lib).setLevel(logging.WARNING)

log = logging.getLogger(__name__)


async def _authorize(client: TelegramClient) -> None:
    if not client.is_connected():
        await client.connect()
    if await client.is_user_authorized():
        return
    print("=" * 50)
    print("Telegram userbot authorization")
    print("=" * 50)
    phone = input("Phone number (with country code, e.g. +79991234567): ").strip()
    sent = await client.send_code_request(phone)
    code = input("Code from Telegram: ").strip().replace(" ", "")
    try:
        await client.sign_in(phone=phone, code=code, phone_code_hash=sent.phone_code_hash)
    except SessionPasswordNeededError:
        password = getpass.getpass("2FA password: ")
        await client.sign_in(password=password)
    me = await client.get_me()
    log.info("Logged in as: %s (@%s) id=%s", me.first_name, me.username, me.id)


async def main() -> None:
    chat_repo = ChatRepository(DB_PATH)
    media_repo = MediaRepository(DB_PATH)
    await chat_repo.init()
    await media_repo.init()

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await _authorize(client)

    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    media_service = MediaService(client, media_repo)
    sender_service = SenderService(chat_repo, media_service, bot)

    dp = Dispatcher()
    dp.include_router(router)
    dp.update.middleware(DependencyMiddleware(chat_repo, media_service))

    sender_task = asyncio.create_task(sender_service.run())
    log.info("Bot started")
    try:
        await dp.start_polling(bot)
    finally:
        sender_task.cancel()
        await asyncio.gather(sender_task, return_exceptions=True)
        await media_service.shutdown()
        await chat_repo.close()
        await media_repo.close()
        await client.disconnect()
        log.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
