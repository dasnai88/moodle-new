import asyncio
import os
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

from handlers.attendance import router as attendance_router
from handlers.courses import router as courses_router
from handlers.homework import router as homework_router
from handlers.refresh import router as refresh_router
from handlers.register import router as register_router
from handlers.start import router as start_router
from handlers.stats import router as stats_router
from handlers.ui import bot_commands
from handlers.updates import router as updates_router

load_dotenv(dotenv_path=Path(__file__).with_name(".env"))


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(start_router)
    dp.include_router(register_router)
    dp.include_router(stats_router)
    dp.include_router(courses_router)
    dp.include_router(homework_router)
    dp.include_router(attendance_router)
    dp.include_router(updates_router)
    dp.include_router(refresh_router)
    return dp


async def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("Переменная TELEGRAM_BOT_TOKEN не задана")

    bot = Bot(token=token)
    await bot.delete_webhook(drop_pending_updates=True)
    await bot.set_my_commands(bot_commands())
    dp = build_dispatcher()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
