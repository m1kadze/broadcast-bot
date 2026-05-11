from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Union


class MediaType(str, Enum):
    PHOTO = "photo"
    VIDEO = "video"
    ANIMATION = "animation"


@dataclass
class TextPayload:
    text_html: str

    @property
    def type(self) -> str:
        return "text"


@dataclass
class MediaPayload:
    media_type: MediaType
    media_id: str
    caption_html: str

    @property
    def type(self) -> str:
        return self.media_type.value


@dataclass
class MediaGroupItem:
    media_type: MediaType
    media_id: str
    caption_html: str


@dataclass
class MediaGroupPayload:
    items: list[MediaGroupItem]

    @property
    def type(self) -> str:
        return "media_group"


Payload = Union[TextPayload, MediaPayload, MediaGroupPayload]


def payload_from_json(raw: str) -> Payload:
    data = json.loads(raw)
    t = data["type"]
    if t == "text":
        return TextPayload(text_html=data["text_html"])
    if t == "media_group":
        return MediaGroupPayload(
            items=[
                MediaGroupItem(
                    media_type=MediaType(item["type"]),
                    media_id=item.get("media_id", ""),
                    caption_html=item.get("caption_html", ""),
                )
                for item in data["items"]
            ]
        )
    try:
        return MediaPayload(
            media_type=MediaType(t),
            media_id=data.get("media_id", ""),
            caption_html=data.get("caption_html", ""),
        )
    except ValueError:
        raise ValueError(f"Unknown payload type: {t!r}")


def payload_to_json(payload: Payload) -> str:
    if isinstance(payload, TextPayload):
        return json.dumps({"type": "text", "text_html": payload.text_html}, ensure_ascii=False)
    if isinstance(payload, MediaPayload):
        return json.dumps(
            {
                "type": payload.media_type.value,
                "media_id": payload.media_id,
                "caption_html": payload.caption_html,
            },
            ensure_ascii=False,
        )
    if isinstance(payload, MediaGroupPayload):
        return json.dumps(
            {
                "type": "media_group",
                "items": [
                    {
                        "type": i.media_type.value,
                        "media_id": i.media_id,
                        "caption_html": i.caption_html,
                    }
                    for i in payload.items
                ],
            },
            ensure_ascii=False,
        )
    raise TypeError(f"Unknown payload: {payload!r}")
