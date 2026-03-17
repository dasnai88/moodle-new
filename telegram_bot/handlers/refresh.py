from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_REFRESH
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


def _format_timestamp(value: str | None) -> str:
    if not value:
        return "нет данных"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


@router.message(Command("refresh"))
@router.message(F.text == LABEL_REFRESH)
async def refresh(message: Message):
    await message.answer("Обновляю данные из Moodle...")
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            payload = await client.refresh_student_snapshot(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    text = (
        "Обновление завершено.\n"
        f"Курсы: {payload.get('courses_count', 0)}\n"
        f"Задания: {payload.get('homework_count', 0)}\n"
        f"Уведомления: {payload.get('notifications_count', 0)}\n"
        f"Время: {_format_timestamp(payload.get('updated_at'))}"
    )
    await message.answer(text)
