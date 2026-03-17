from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_UPDATES
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


def _format_timestamp(value: str) -> str:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d.%m %H:%M")
    except ValueError:
        return value


@router.message(Command("updates"))
@router.message(Command("notifications"))
@router.message(F.text == LABEL_UPDATES)
async def updates(message: Message):
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            rows = await client.get_student_notifications(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    if not rows:
        await message.answer("Новых уведомлений пока нет.")
        return

    top = rows[:6]
    text = "Последние обновления:\n" + "\n".join(
        f"- {_format_timestamp(str(item['created_at']))}: {item['message']}"
        for item in top
    )
    await message.answer(text)
