from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_COURSES
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


@router.message(Command("courses"))
@router.message(F.text == LABEL_COURSES)
async def courses(message: Message):
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            rows = await client.list_student_courses(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    if not rows:
        await message.answer("Курсы не найдены.")
        return

    text = "Ваши курсы:\n" + "\n".join(f"- {item['name']}" for item in rows)
    await message.answer(text)
