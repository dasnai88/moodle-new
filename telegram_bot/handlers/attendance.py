from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from handlers.ui import LABEL_ATTENDANCE
from services.api_client import BackendClient, BackendClientError

router = Router()
client = BackendClient()


def _format_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d.%m.%Y")
    except ValueError:
        return value


STATUS_MAP = {
    "present": "присутствовал",
    "late": "опоздал",
    "absent": "отсутствовал",
}


@router.message(Command("attendance"))
@router.message(F.text == LABEL_ATTENDANCE)
async def attendance(message: Message):
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            rows = await client.get_student_attendance(message.from_user.id)
    except BackendClientError as exc:
        await message.answer(exc.message)
        return

    if not rows:
        await message.answer("Записей посещаемости пока нет.")
        return

    top = rows[:8]
    text = "Последняя посещаемость:\n" + "\n".join(
        f"- {_format_date(str(item['date']))}: {item['course_name']} - {STATUS_MAP.get(str(item['status']), str(item['status']))}"
        for item in top
    )
    await message.answer(text)
