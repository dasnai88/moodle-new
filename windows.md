# Запуск на Windows

## Что установить

- Docker Desktop
- Python 3.12+
- Node.js 22 LTS
- Flutter 3.38+, если нужен `mobile_app`

Проверка проекта выполнена на Windows с Python 3.14 для backend, desktop app и Telegram-бота. В Docker-контейнерах по-прежнему используется Python 3.12.

## Самый простой запуск

Из корня проекта:

```powershell
docker compose up --build
```

После старта откройте:

- `http://localhost:8000/docs`
- `http://localhost:3000`

## Файл `.env`

Проект теперь может стартовать и без `.env`, используя безопасные dev-значения по умолчанию.

Если нужно поменять настройки, скопируйте шаблон:

```powershell
Copy-Item .env.example .env
```

И отредактируйте `.env`.

Для KSTU Moodle по умолчанию уже используется:

```powershell
MOODLE_BASE_URL=https://moodle.kstu.ru
```

## Запуск Telegram-бота

Бот не входит в стандартный Docker-подъём, потому что ему нужен `TELEGRAM_BOT_TOKEN`.

1. Заполните токен в `.env`.
2. Запустите профиль бота:

```powershell
docker compose --profile bot up --build bot
```

## Локальный запуск без Docker

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-desktop.txt
$env:DATABASE_URL = "sqlite:///../storage/local_dev.db"
$env:JWT_SECRET = "local-dev-secret"
$env:STORAGE_ROOT = "../storage"
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### Web

```powershell
cd web
npm install
npm run build
npm run dev
```

### Desktop App

```powershell
cd desktop_app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:API_BASE_URL = "http://127.0.0.1:8000"
python main.py
```

### Telegram Bot

```powershell
cd telegram_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:API_BASE_URL = "http://127.0.0.1:8000"
$env:TELEGRAM_BOT_TOKEN = "your_token_here"
python main.py
```

### Mobile App

```powershell
cd mobile_app
flutter pub get
flutter analyze
flutter run
```

Поведение адреса API:

- Android emulator: по умолчанию `http://10.0.2.2:8000`
- Desktop Flutter: по умолчанию `http://127.0.0.1:8000`
- Физический телефон: передайте LAN IP вручную

Пример для телефона:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.0.10:8000
```
