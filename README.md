# SMART EDU JOURNAL

Educational platform with:
- FastAPI backend
- Next.js web panel
- PySide6 desktop app for teachers
- Flutter mobile app for students
- Telegram bot
- PostgreSQL and Redis

## Project Structure

```text
backend/
desktop_app/
mobile_app/
telegram_bot/
web/
storage/
```

## Recommended Runtime

- Docker Desktop 4+
- Node.js 22+ for local `web`
- Flutter 3.38+ for local `mobile_app`
- Python 3.12+ for local Python modules

The repository was checked on Windows with Python 3.14 for backend, desktop app, and Telegram bot. Docker still uses Python 3.12 inside containers.

## Quick Start With Docker

1. Optional: copy `.env.example` to `.env` and adjust values if you need custom settings.
2. Start the main stack:

```bash
docker compose up --build
```

3. Open:
- Backend docs: `http://localhost:8000/docs`
- Web admin: `http://localhost:3000`

The Telegram bot is disabled by default in Docker because it needs a valid `TELEGRAM_BOT_TOKEN`. Start it explicitly after setting the token:

```bash
docker compose --profile bot up --build bot
```

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-desktop.txt
set DATABASE_URL=sqlite:///../storage/local_dev.db
set JWT_SECRET=local-dev-secret
set STORAGE_ROOT=../storage
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### Web

```bash
cd web
npm install
npm run build
npm run dev
```

### Desktop App

Run the backend first, then:

```bash
cd desktop_app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set API_BASE_URL=http://127.0.0.1:8000
python main.py
```

### Telegram Bot

Run the backend first, then:

```bash
cd telegram_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set API_BASE_URL=http://127.0.0.1:8000
set TELEGRAM_BOT_TOKEN=your_token_here
python main.py
```

### Mobile App

```bash
cd mobile_app
flutter pub get
flutter analyze
flutter run
```

The mobile app now uses real student backend endpoints and supports both local student login and Moodle student login.

API base URL behavior:
- Android emulator: defaults to `http://10.0.2.2:8000`
- iOS simulator / desktop Flutter: defaults to `http://127.0.0.1:8000`
- Real phone: pass your computer LAN IP explicitly

Example for a real phone:

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.0.10:8000
```

## Notes

- Homework files are stored in `storage/homework/`.
- Docker web builds now receive `NEXT_PUBLIC_API_BASE_URL` during image build.
- `run_mac.command` expects `.env.example` to exist and now works with the provided template.
- Moodle parsing mode is now prepared for `https://moodle.kstu.ru` by default.
- `POST /auth/moodle/login` now keeps a live Moodle session in backend memory for the current app session and can serve student data from parsed Moodle pages when local records are empty.
- Teacher Moodle login now attempts to sync courses and enrolled students into local tables through parsed Moodle pages.
- Windows-specific instructions are in `windows.md`.
