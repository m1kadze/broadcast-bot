from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    KeyboardButtonRequestChat,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from app.callbacks import (
    BulkToggleCb,
    ChatCb,
    ConfirmDeleteCb,
    DeleteCb,
    IntervalCb,
    NotifyErrorsCb,
    PageCb,
    TextCb,
    TimeWindowCb,
    ToggleCb,
    TopicCb,
)
from app.models.chat import Chat

_PAGE_SIZE = 8


def cancel_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def add_chat_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(
        KeyboardButton(
            text="📌 Выбрать группу",
            request_chat=KeyboardButtonRequestChat(request_id=1, chat_is_channel=False),
        )
    )
    builder.add(KeyboardButton(text="❌ Отмена"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def main_menu_kb(chats: list[Chat], page: int = 0) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    total_pages = max(1, (len(chats) + _PAGE_SIZE - 1) // _PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    page_chats = chats[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]

    for chat in page_chats:
        icon = "🟢" if chat.enabled else "🔴"
        builder.button(text=f"{icon} {chat.title}", callback_data=ChatCb(chat_id=chat.chat_id))

    nav_count = 0
    if total_pages > 1:
        if page > 0:
            builder.button(text="◀️", callback_data=PageCb(page=page - 1))
            nav_count += 1
        if page < total_pages - 1:
            builder.button(text="▶️", callback_data=PageCb(page=page + 1))
            nav_count += 1

    builder.button(text="✅ Включить все", callback_data=BulkToggleCb(enabled=True))
    builder.button(text="⛔ Выключить все", callback_data=BulkToggleCb(enabled=False))
    builder.button(text="➕ Добавить чат", callback_data="add_chat")

    row_widths = [2] * (len(page_chats) // 2) + ([1] if len(page_chats) % 2 else [])
    if nav_count:
        row_widths.append(nav_count)
    row_widths += [2, 1]
    builder.adjust(*row_widths)
    return builder.as_markup()


def chat_menu_kb(chat_id: int, enabled: bool, notify_errors: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔌 Выключить" if enabled else "🔌 Включить",
        callback_data=ToggleCb(chat_id=chat_id),
    )
    builder.button(text="⏱ Изменить интервал", callback_data=IntervalCb(chat_id=chat_id))
    builder.button(text="🕐 Часы отправки", callback_data=TimeWindowCb(chat_id=chat_id))
    builder.button(text="🧵 Изменить тему", callback_data=TopicCb(chat_id=chat_id))
    builder.button(text="✍️ Изменить текст", callback_data=TextCb(chat_id=chat_id))
    builder.button(
        text="🔔 Уведомления об ошибках: Вкл" if notify_errors else "🔕 Уведомления об ошибках: Выкл",
        callback_data=NotifyErrorsCb(chat_id=chat_id),
    )
    builder.button(text="🗑 Удалить чат", callback_data=DeleteCb(chat_id=chat_id))
    builder.button(text="⬅️ Назад", callback_data="back")
    builder.adjust(1)
    return builder.as_markup()


def confirm_delete_kb(chat_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да, удалить", callback_data=ConfirmDeleteCb(chat_id=chat_id))
    builder.button(text="◀️ Отмена", callback_data=ChatCb(chat_id=chat_id))
    builder.adjust(2)
    return builder.as_markup()
