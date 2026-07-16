from typing import Optional

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup


class AddChatStates(StatesGroup):
    choose = State()


class EditChatStates(StatesGroup):
    interval = State()
    text = State()
    topic = State()
    time_window = State()


async def get_chat_id(state: FSMContext) -> Optional[int]:
    data = await state.get_data()
    val = data.get("chat_id")
    return int(val) if val is not None else None


async def set_chat_id(state: FSMContext, chat_id: int) -> None:
    await state.update_data(chat_id=chat_id)
