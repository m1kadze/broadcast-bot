from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN: str = os.environ["BOT_TOKEN"]
API_ID: int = int(os.environ["API_ID"])
API_HASH: str = os.environ["API_HASH"]
ADMIN_IDS: frozenset[int] = frozenset(int(x) for x in os.environ["ADMIN_IDS"].split(","))
SESSION_NAME: str = os.getenv("SESSION_NAME", "userbot")
DB_PATH: str = os.getenv("DB_PATH", "bot.db")
