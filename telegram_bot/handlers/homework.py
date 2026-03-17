from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_HOMEWORK
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


@router.message(Command("homework"))
@router.message(F.text == LABEL_HOMEWORK)
async def homework(message: Message):
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            rows = await client.list_student_homework(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    if not rows:
        await message.answer("Домашних заданий пока нет.")
        return

    top = rows[:5]
    text = "Последние задания:\n" + "\n".join(f"- {item['title']}" for item in top)
    await message.answer(text)
