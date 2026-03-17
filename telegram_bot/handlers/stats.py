from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_PROFILE
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


def _format_timestamp(value: str | None) -> str:
    if not value:
        return "нет данных"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return moment.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


@router.message(Command("stats"))
@router.message(Command("profile"))
@router.message(F.text == LABEL_PROFILE)
async def stats(message: Message):
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            payload = await client.get_student_stats(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    source_map = {
        "live": "live Moodle",
        "cached": "кэш Moodle",
        "local": "локальная база",
    }
    source = source_map.get(str(payload.get("data_source")), str(payload.get("data_source")))
    text = (
        f"Профиль: {payload.get('name', 'Студент')}\n"
        f"Почта: {payload.get('email') or 'не указана'}\n"
        f"Группа: {payload.get('group_name') or 'не назначена'}\n"
        f"Курсы: {payload.get('courses_count', 0)}\n"
        f"Задания: {payload.get('homework_count', 0)}\n"
        f"Посещаемость: {payload.get('attendance_percent', 0)}%\n"
        f"Обновления: {payload.get('notifications_count', 0)}\n"
        f"Ассистентство: {payload.get('assistant_courses_count', 0)}\n"
        f"Источник: {source}\n"
        f"Обновлено: {_format_timestamp(payload.get('updated_at'))}"
    )
    await message.answer(text)
