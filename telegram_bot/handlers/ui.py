from aiogram.types import BotCommand, KeyboardButton, ReplyKeyboardMarkup

LABEL_PROFILE = "Профиль"
LABEL_COURSES = "Курсы"
LABEL_HOMEWORK = "Задания"
LABEL_ATTENDANCE = "Посещаемость"
LABEL_UPDATES = "Обновления"
LABEL_REFRESH = "Обновить данные"


def main_menu_markup() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=LABEL_PROFILE), KeyboardButton(text=LABEL_COURSES)],
            [KeyboardButton(text=LABEL_HOMEWORK), KeyboardButton(text=LABEL_ATTENDANCE)],
            [KeyboardButton(text=LABEL_UPDATES), KeyboardButton(text=LABEL_REFRESH)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие или введите команду",
    )


def bot_commands() -> list[BotCommand]:
    return [
        BotCommand(command="start", description="Открыть меню"),
        BotCommand(command="register", description="Привязать Telegram к аккаунту"),
        BotCommand(command="stats", description="Показать статистику по профилю"),
        BotCommand(command="courses", description="Показать мои курсы"),
        BotCommand(command="homework", description="Показать последние задания"),
        BotCommand(command="attendance", description="Показать посещаемость"),
        BotCommand(command="updates", description="Показать последние уведомления"),
        BotCommand(command="refresh", description="Обновить данные из Moodle"),
    ]
