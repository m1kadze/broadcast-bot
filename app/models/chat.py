from dataclasses import dataclass
from typing import Optional


@dataclass
class Chat:
    chat_id: int
    title: str
    interval_sec: int
    text: str
    payload_json: Optional[str]
    topic_id: Optional[int]
    enabled: bool
    sent_ok: int
    sent_fail: int
    last_sent_at: Optional[str]
    last_error: Optional[str]
    active_from: Optional[int] = None
    active_to: Optional[int] = None
    notify_errors: bool = False
