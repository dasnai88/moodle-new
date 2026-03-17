from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import main_menu_markup
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


class RegisterStates(StatesGroup):
    waiting_link_code = State()


@router.message(Command("register"))
async def register_start(message: Message, state: FSMContext):
    await state.set_state(RegisterStates.waiting_link_code)
    await message.answer("Введите одноразовый код привязки из веб-профиля:")


@router.message(RegisterStates.waiting_link_code, F.text)
async def register_finish(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    if len(code) < 4:
        await message.answer("Код выглядит слишком коротким. Попробуйте ещё раз.")
        return

    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            result = await client.link_telegram(code, message.from_user.id)
        await message.answer(
            f"Привязка завершена: {result.get('status', 'ok')}",
            reply_markup=main_menu_markup(),
        )
    except BackendClientError as exc:
        await message.answer(exc.message)
    finally:
        await state.clear()
