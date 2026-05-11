import re
from datetime import datetime, timezone
from typing import Optional

from config import ADMIN_IDS


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def is_cancel(value: str) -> bool:
    return value.replace("❌", "").strip().lower() == "отмена"


def parse_interval(value: str) -> Optional[int]:
    match = re.match(r"^(\d+)\s*([smhdмчд])$", value.strip().lower())
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2)
    return amount * {"s": 1, "m": 60, "м": 60, "h": 3600, "ч": 3600, "d": 86400, "д": 86400}[unit]


def format_interval(seconds: int) -> str:
    for divisor, suffix in ((86400, "д"), (3600, "ч"), (60, "м")):
        if seconds % divisor == 0:
            return f"{seconds // divisor}{suffix}"
    return f"{seconds}с"


def format_dt(value: Optional[str]) -> str:
    if not value:
        return "нет"
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%d.%m.%Y %H:%M:%S UTC")
