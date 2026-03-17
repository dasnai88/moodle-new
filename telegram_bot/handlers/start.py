from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from handlers.ui import main_menu_markup

router = Router()


@router.message(Command("start"))
@router.message(F.text == "Меню")
async def start(message: Message):
    await message.answer(
        "Бот SMART EDU JOURNAL\n\n"
        "Команды:\n"
        "/register - привязать студенческий аккаунт одноразовым кодом\n"
        "/stats или /profile - показать статистику по аккаунту\n"
        "/courses - показать ваши курсы\n"
        "/homework - показать последние задания\n"
        "/attendance - показать последние отметки посещаемости\n"
        "/updates - показать последние уведомления\n"
        "/refresh - принудительно обновить snapshot из Moodle",
        reply_markup=main_menu_markup(),
    )
