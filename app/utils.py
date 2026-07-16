import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from config import ADMIN_IDS

MSK = timezone(timedelta(hours=3))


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


def _parse_hhmm(value: str) -> Optional[int]:
    match = re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", value.strip())
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))


def parse_time_window(value: str) -> Optional[tuple[int, int]]:
    parts = value.strip().split("-")
    if len(parts) != 2:
        return None
    start, end = _parse_hhmm(parts[0]), _parse_hhmm(parts[1])
    if start is None or end is None or start == end:
        return None
    return start, end


def format_time_window(active_from: Optional[int], active_to: Optional[int]) -> str:
    if active_from is None or active_to is None:
        return "круглосуточно"
    return (
        f"{active_from // 60:02d}:{active_from % 60:02d}–"
        f"{active_to // 60:02d}:{active_to % 60:02d} МСК"
    )


def is_within_window(active_from: Optional[int], active_to: Optional[int], now_msk: datetime) -> bool:
    if active_from is None or active_to is None:
        return True
    minute_of_day = now_msk.hour * 60 + now_msk.minute
    if active_from <= active_to:
        return active_from <= minute_of_day < active_to
    return minute_of_day >= active_from or minute_of_day < active_to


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
