import html
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ErrorEvent, Message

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
from app.db.repository import ChatRepository
from app.keyboards import (
    add_chat_kb,
    cancel_kb,
    chat_menu_kb,
    confirm_delete_kb,
    main_menu_kb,
)
from app.models.chat import Chat
from app.models.payload import payload_from_json, payload_to_json
from app.services.media import MediaService
from app.states import AddChatStates, EditChatStates, get_chat_id, set_chat_id
from app.utils import (
    format_dt,
    format_interval,
    format_time_window,
    is_admin,
    is_cancel,
    parse_interval,
    parse_time_window,
)

log = logging.getLogger(__name__)
router = Router()

_MIN_INTERVAL = 60

_PAYLOAD_LABELS: dict[str, str] = {
    "text": "текст",
    "photo": "фото",
    "video": "видео",
    "animation": "gif",
    "media_group": "альбом",
}


def _render_chat_text(chat: Chat) -> str:
    payload_type = None
    if chat.payload_json:
        try:
            payload_type = payload_from_json(chat.payload_json).type
        except Exception:
            pass

    has_content = chat.text.strip() or payload_type
    topic_line = f"• Тема: <code>{chat.topic_id}</code>\n" if chat.topic_id else ""
    type_line = f"• Тип: <b>{_PAYLOAD_LABELS[payload_type]}</b>\n" if payload_type else ""
    error_line = (
        f"• Последняя ошибка: <code>{html.escape(chat.last_error[:120])}</code>\n"
        if chat.last_error else ""
    )

    return (
        "<b>🧩 Карточка чата</b>\n"
        f"• Название: <b>{html.escape(chat.title)}</b>\n"
        f"• ID: <code>{chat.chat_id}</code>\n"
        f"{topic_line}"
        f"• Интервал: <b>{format_interval(chat.interval_sec)}</b>\n"
        f"• Часы отправки: <b>{format_time_window(chat.active_from, chat.active_to)}</b>\n"
        f"• Увед. об ошибках: <b>{'включены' if chat.notify_errors else 'выключены'}</b>\n"
        f"• Текст: <b>{'задан' if has_content else 'не задан'}</b>\n"
        f"{type_line}\n"
        "<b>📈 Отправки</b>\n"
        f"• Успешно: <b>{chat.sent_ok}</b>\n"
        f"• Ошибок: <b>{chat.sent_fail}</b>\n"
        f"• Последняя: <b>{format_dt(chat.last_sent_at)}</b>\n"
        f"{error_line}"
    )


async def _show_main_menu(
    target: Message | CallbackQuery, chat_repo: ChatRepository, page: int = 0
) -> None:
    total, sent_ok, sent_fail = await chat_repo.get_stats()
    text = (
        "<b>🏠 Главное меню</b>\n\n"
        "<b>📊 Статистика</b>\n"
        f"• Всего чатов: <b>{total}</b>\n"
        f"• Успешно отправлено: <b>{sent_ok}</b>\n"
        f"• Неуспешно отправлено: <b>{sent_fail}</b>"
    )
    kb = main_menu_kb(await chat_repo.list_all(), page)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=kb)
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb)


async def _show_chat_menu(
    chat_id: int, target: Message | CallbackQuery, chat_repo: ChatRepository
) -> None:
    chat = await chat_repo.get(chat_id)
    if not chat:
        msg = "❗ Чат не найден."
        if isinstance(target, CallbackQuery):
            await target.answer(msg, show_alert=True)
        else:
            await target.answer(msg)
        return
    kb = chat_menu_kb(chat_id, chat.enabled, chat.notify_errors)
    text = _render_chat_text(chat)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=kb)
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb)


@router.error()
async def handle_error(event: ErrorEvent) -> None:
    log.error("Unhandled exception in handler", exc_info=event.exception)


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, chat_repo: ChatRepository) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return
    await state.clear()
    await _show_main_menu(message, chat_repo)


@router.message(Command("status"))
async def cmd_status(
    message: Message, chat_repo: ChatRepository, media_service: MediaService
) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return

    now = datetime.now(timezone.utc)
    chats = await chat_repo.list_enabled()
    active = sum(1 for c in chats if c.payload_json or c.text.strip())

    next_send: Optional[datetime] = None
    for chat in chats:
        if not chat.payload_json and not chat.text.strip():
            continue
        if not chat.last_sent_at:
            next_send = now
            break
        try:
            last = datetime.fromisoformat(chat.last_sent_at)
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            due = last + timedelta(seconds=chat.interval_sec)
            if next_send is None or due < next_send:
                next_send = due
        except ValueError:
            next_send = now
            break

    conn = media_service.is_connected
    conn_line = f"{'🟢' if conn else '🔴'} <b>{'подключён' if conn else 'отключён'}</b>"

    if next_send is None:
        next_str = "нет активных задач"
    elif next_send <= now:
        next_str = "сейчас"
    else:
        next_str = format_dt(next_send.isoformat())

    await message.answer(
        "<b>📡 Статус</b>\n\n"
        f"• Юзербот: {conn_line}\n"
        f"• Активных чатов: <b>{active}</b>\n"
        f"• Ближайшая отправка: <b>{next_str}</b>"
    )


@router.callback_query(F.data == "back")
async def cb_back(callback: CallbackQuery, chat_repo: ChatRepository) -> None:
    await _show_main_menu(callback, chat_repo)


@router.callback_query(PageCb.filter())
async def cb_page(
    callback: CallbackQuery, callback_data: PageCb, chat_repo: ChatRepository
) -> None:
    await _show_main_menu(callback, chat_repo, page=callback_data.page)


@router.callback_query(ChatCb.filter())
async def cb_open_chat(
    callback: CallbackQuery, callback_data: ChatCb, chat_repo: ChatRepository
) -> None:
    await _show_chat_menu(callback_data.chat_id, callback, chat_repo)


@router.callback_query(BulkToggleCb.filter())
async def cb_bulk_toggle(
    callback: CallbackQuery, callback_data: BulkToggleCb, chat_repo: ChatRepository
) -> None:
    await chat_repo.set_all_enabled(callback_data.enabled)
    await _show_main_menu(callback, chat_repo)


@router.callback_query(F.data == "add_chat")
async def cb_add_chat(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Нет доступа.", show_alert=True)
        return
    await state.set_state(AddChatStates.choose)
    await callback.message.answer(
        "<b>➕ Добавление чата</b>\n"
        "Нажмите кнопку ниже и выберите группу.\n"
        "<blockquote>Если не сработало, можно отправить ID/username вручную.</blockquote>",
        reply_markup=add_chat_kb(),
    )
    await callback.answer()


@router.message(AddChatStates.choose)
async def msg_add_chat(
    message: Message,
    state: FSMContext,
    chat_repo: ChatRepository,
    media_service: MediaService,
) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return
    text = (message.text or "").strip()
    if is_cancel(text):
        await state.clear()
        await _show_main_menu(message, chat_repo)
        return

    if message.chat_shared:
        chat_id = message.chat_shared.chat_id
        title = getattr(message.chat_shared, "title", None) or await media_service.get_entity_title(chat_id)
        resolved = {"chat_id": chat_id, "title": title}
    elif message.forward_from_chat:
        resolved = {
            "chat_id": message.forward_from_chat.id,
            "title": message.forward_from_chat.title or str(message.forward_from_chat.id),
        }
    else:
        resolved = await media_service.resolve_chat(text)

    if not resolved:
        await message.answer(
            "🔎 Не смог найти чат. Перешлите сообщение из группы/канала или отправьте ID/username."
        )
        return

    await chat_repo.add_or_update(resolved["chat_id"], resolved["title"])
    await state.clear()
    await _show_chat_menu(resolved["chat_id"], message, chat_repo)


@router.callback_query(ToggleCb.filter())
async def cb_toggle(
    callback: CallbackQuery, callback_data: ToggleCb, chat_repo: ChatRepository
) -> None:
    chat = await chat_repo.get(callback_data.chat_id)
    if not chat:
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await chat_repo.set_enabled(callback_data.chat_id, not chat.enabled)
    await _show_chat_menu(callback_data.chat_id, callback, chat_repo)


@router.callback_query(NotifyErrorsCb.filter())
async def cb_toggle_notify_errors(
    callback: CallbackQuery, callback_data: NotifyErrorsCb, chat_repo: ChatRepository
) -> None:
    chat = await chat_repo.get(callback_data.chat_id)
    if not chat:
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await chat_repo.set_notify_errors(callback_data.chat_id, not chat.notify_errors)
    await _show_chat_menu(callback_data.chat_id, callback, chat_repo)


@router.callback_query(DeleteCb.filter())
async def cb_delete(callback: CallbackQuery, callback_data: DeleteCb) -> None:
    await callback.message.edit_text(
        "⚠️ Удалить чат из рассылки?\nЭто действие необратимо.",
        reply_markup=confirm_delete_kb(callback_data.chat_id),
    )
    await callback.answer()


@router.callback_query(ConfirmDeleteCb.filter())
async def cb_confirm_delete(
    callback: CallbackQuery, callback_data: ConfirmDeleteCb, chat_repo: ChatRepository
) -> None:
    await chat_repo.delete(callback_data.chat_id)
    await _show_main_menu(callback, chat_repo)


@router.callback_query(IntervalCb.filter())
async def cb_edit_interval(
    callback: CallbackQuery,
    callback_data: IntervalCb,
    state: FSMContext,
    chat_repo: ChatRepository,
) -> None:
    if not await chat_repo.get(callback_data.chat_id):
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await set_chat_id(state, callback_data.chat_id)
    await state.set_state(EditChatStates.interval)
    await callback.message.answer(
        "⏱ Введите интервал, например 1м, 2ч, 1д.\n"
        "<blockquote>Минимум — 1 минута. Поддерживаются с/м/ч/д</blockquote>",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(EditChatStates.interval)
async def msg_save_interval(
    message: Message, state: FSMContext, chat_repo: ChatRepository
) -> None:
    text = (message.text or "").strip()
    if is_cancel(text):
        await state.clear()
        await _show_main_menu(message, chat_repo)
        return
    interval = parse_interval(text)
    if interval is None:
        await message.answer("❗ Неверный формат. Пример: 15м, 2ч, 1д.")
        return
    if interval < _MIN_INTERVAL:
        await message.answer("❗ Минимальный интервал — 1 минута.")
        return
    chat_id = await get_chat_id(state)
    if chat_id is None:
        await state.clear()
        await message.answer("❗ Чат не найден.")
        return
    await chat_repo.update_interval(chat_id, interval)
    await state.clear()
    await _show_chat_menu(chat_id, message, chat_repo)


@router.callback_query(TimeWindowCb.filter())
async def cb_edit_time_window(
    callback: CallbackQuery,
    callback_data: TimeWindowCb,
    state: FSMContext,
    chat_repo: ChatRepository,
) -> None:
    if not await chat_repo.get(callback_data.chat_id):
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await set_chat_id(state, callback_data.chat_id)
    await state.set_state(EditChatStates.time_window)
    await callback.message.answer(
        "🕐 Укажите часы отправки по МСК в формате <code>09:00-22:00</code>.\n"
        "<blockquote>Окно может переходить через полночь, например 22:00-06:00. "
        "Чтобы убрать ограничение и слать круглосуточно, отправьте 0.</blockquote>",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(EditChatStates.time_window)
async def msg_save_time_window(
    message: Message, state: FSMContext, chat_repo: ChatRepository
) -> None:
    text = (message.text or "").strip()
    if is_cancel(text):
        await state.clear()
        await _show_main_menu(message, chat_repo)
        return

    chat_id = await get_chat_id(state)
    if chat_id is None:
        await state.clear()
        await message.answer("❗ Чат не найден.")
        return

    if text in {"0", "сброс"}:
        await chat_repo.update_time_window(chat_id, None, None)
        await state.clear()
        await _show_chat_menu(chat_id, message, chat_repo)
        return

    window = parse_time_window(text)
    if window is None:
        await message.answer("❗ Неверный формат. Пример: 09:00-22:00. Для сброса — 0.")
        return

    await chat_repo.update_time_window(chat_id, window[0], window[1])
    await state.clear()
    await _show_chat_menu(chat_id, message, chat_repo)


@router.callback_query(TopicCb.filter())
async def cb_edit_topic(
    callback: CallbackQuery,
    callback_data: TopicCb,
    state: FSMContext,
    chat_repo: ChatRepository,
) -> None:
    if not await chat_repo.get(callback_data.chat_id):
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await set_chat_id(state, callback_data.chat_id)
    await state.set_state(EditChatStates.topic)
    await callback.message.answer(
        "🧵 Укажите тему (топик).\n"
        "<blockquote>Перешлите сообщение из нужной темы или отправьте ID темы. Для сброса: 0</blockquote>",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(EditChatStates.topic)
async def msg_save_topic(
    message: Message, state: FSMContext, chat_repo: ChatRepository
) -> None:
    text = (message.text or "").strip()
    if is_cancel(text):
        await state.clear()
        await _show_main_menu(message, chat_repo)
        return

    lowered = text.lower()
    if message.message_thread_id:
        topic_id = message.message_thread_id
    elif lowered in {"0", "сброс"}:
        topic_id = None
    elif text.isdigit():
        topic_id = int(text)
    else:
        await message.answer(
            "❗ Не удалось определить тему. Перешлите сообщение из темы или отправьте ID темы."
        )
        return

    chat_id = await get_chat_id(state)
    if chat_id is None:
        await state.clear()
        await message.answer("❗ Чат не найден.")
        return
    await chat_repo.update_topic(chat_id, topic_id)
    await state.clear()
    await _show_chat_menu(chat_id, message, chat_repo)


@router.callback_query(TextCb.filter())
async def cb_edit_text(
    callback: CallbackQuery,
    callback_data: TextCb,
    state: FSMContext,
    chat_repo: ChatRepository,
) -> None:
    if not await chat_repo.get(callback_data.chat_id):
        await callback.answer("❗ Чат не найден.", show_alert=True)
        return
    await set_chat_id(state, callback_data.chat_id)
    await state.set_state(EditChatStates.text)
    await callback.message.answer(
        "✍️ Отправьте текст или медиа (фото, gif, видео, медиагруппа).\n"
        "<blockquote>Форматирование и premium-эмодзи сохраняются.</blockquote>",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(EditChatStates.text)
async def msg_save_text(
    message: Message,
    state: FSMContext,
    chat_repo: ChatRepository,
    media_service: MediaService,
) -> None:
    if is_cancel((message.text or "").strip()):
        await state.clear()
        await _show_main_menu(message, chat_repo)
        return

    chat_id = await get_chat_id(state)
    if chat_id is None:
        await state.clear()
        await message.answer("❗ Чат не найден.")
        return

    async def on_group_complete(gid: int, group_payload, text_preview: str) -> None:
        await chat_repo.update_payload(gid, text_preview, payload_to_json(group_payload))
        await _show_chat_menu(gid, message, chat_repo)

    if await media_service.handle_media_group(message, chat_id, on_group_complete):
        return

    result = await media_service.build_payload(message)
    if not result:
        await message.answer("⚠️ Пришлите текст, фото, gif, видео или медиагруппу.")
        return

    payload, text_preview = result
    await chat_repo.update_payload(chat_id, text_preview, payload_to_json(payload))
    await state.clear()
    await _show_chat_menu(chat_id, message, chat_repo)
