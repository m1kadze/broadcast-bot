from aiogram.filters.callback_data import CallbackData


class ChatCb(CallbackData, prefix="chat"):
    chat_id: int


class ToggleCb(CallbackData, prefix="toggle"):
    chat_id: int


class IntervalCb(CallbackData, prefix="interval"):
    chat_id: int


class TopicCb(CallbackData, prefix="topic"):
    chat_id: int


class TextCb(CallbackData, prefix="text"):
    chat_id: int


class TimeWindowCb(CallbackData, prefix="timewin"):
    chat_id: int


class NotifyErrorsCb(CallbackData, prefix="notify_err"):
    chat_id: int


class DeleteCb(CallbackData, prefix="delete"):
    chat_id: int


class ConfirmDeleteCb(CallbackData, prefix="confirm_delete"):
    chat_id: int


class PageCb(CallbackData, prefix="page"):
    page: int


class BulkToggleCb(CallbackData, prefix="bulk_toggle"):
    enabled: bool
