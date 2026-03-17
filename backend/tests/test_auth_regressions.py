from __future__ import annotations

import asyncio
import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DB_PATH = Path(__file__).resolve().with_name("test_suite.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["STORAGE_ROOT"] = str((BACKEND_ROOT / "storage").as_posix())
os.environ["MOODLE_BASE_URL"] = "https://moodle.kstu.ru"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from auth.deps import require_role
from auth.security import hash_password
from database.session import Base, SessionLocal, engine
from fastapi import HTTPException
from models.enums import UserRole
from models.refresh_session import RefreshSession
from models.telegram_link_code import TelegramLinkCode
from models.user import User
from schemas.auth import MoodleLoginRequest
from services.auth_service import AuthService
from services.moodle_service import MoodleService
from services.refresh_session_service import RefreshSessionService
from services.telegram_link_service import TelegramLinkService


class DummyClient:
    async def aclose(self) -> None:
        return None


class AuthRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Base.metadata.create_all(bind=engine)

    @classmethod
    def tearDownClass(cls) -> None:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()

    def setUp(self) -> None:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        MoodleService._live_credentials.clear()
        MoodleService._student_snapshots.clear()
        MoodleService._student_snapshot_locks.clear()
        with SessionLocal() as db:
            db.query(TelegramLinkCode).delete()
            db.commit()

    def _create_user(self, *, email: str, role: UserRole) -> User:
        with SessionLocal() as db:
            user = User(
                name="Test User",
                email=email,
                password_hash=hash_password("secret"),
                role=role,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            user_id = user.id

        with SessionLocal() as db:
            return db.query(User).filter(User.id == user_id).first()

    def test_student_login_downgrades_existing_teacher_role(self) -> None:
        self._create_user(email="student@example.com", role=UserRole.teacher)
        sync_calls = {"count": 0}

        original_auth = MoodleService.authenticate_user_with_session
        original_sync = MoodleService.sync_courses
        original_register = MoodleService.register_live_credentials
        original_warm = MoodleService.warm_live_student_snapshot

        async def fake_auth(username: str, password: str):
            return DummyClient(), "<html></html>", {"name": "Student", "email": "student@example.com"}

        async def fake_sync(*args, **kwargs):
            sync_calls["count"] += 1
            return 0

        def fake_register(*args, **kwargs):
            return None

        async def fake_warm(*args, **kwargs):
            return None

        MoodleService.authenticate_user_with_session = staticmethod(fake_auth)
        MoodleService.sync_courses = staticmethod(fake_sync)
        MoodleService.register_live_credentials = staticmethod(fake_register)
        MoodleService.warm_live_student_snapshot = staticmethod(fake_warm)

        try:
            with SessionLocal() as db:
                payload = MoodleLoginRequest(username="248821", password="secret", role=UserRole.student)
                asyncio.run(AuthService.moodle_login(db, payload))

            with SessionLocal() as db:
                user = db.query(User).filter(User.email == "student@example.com").first()
                self.assertIsNotNone(user)
                self.assertEqual(user.role, UserRole.student)
                self.assertEqual(sync_calls["count"], 0)
        finally:
            MoodleService.authenticate_user_with_session = original_auth
            MoodleService.sync_courses = original_sync
            MoodleService.register_live_credentials = original_register
            MoodleService.warm_live_student_snapshot = original_warm

    def test_teacher_login_promotes_and_syncs(self) -> None:
        self._create_user(email="teacher@example.com", role=UserRole.student)
        sync_calls = {"count": 0}

        original_auth = MoodleService.authenticate_user_with_session
        original_sync = MoodleService.sync_courses
        original_register = MoodleService.register_live_credentials

        async def fake_auth(username: str, password: str):
            return DummyClient(), "<html></html>", {"name": "Teacher", "email": "teacher@example.com"}

        async def fake_sync(*args, **kwargs):
            sync_calls["count"] += 1
            return 3

        def fake_register(*args, **kwargs):
            return None

        MoodleService.authenticate_user_with_session = staticmethod(fake_auth)
        MoodleService.sync_courses = staticmethod(fake_sync)
        MoodleService.register_live_credentials = staticmethod(fake_register)

        try:
            with SessionLocal() as db:
                payload = MoodleLoginRequest(username="teach01", password="secret", role=UserRole.teacher)
                asyncio.run(AuthService.moodle_login(db, payload))

            with SessionLocal() as db:
                user = db.query(User).filter(User.email == "teacher@example.com").first()
                self.assertIsNotNone(user)
                self.assertEqual(user.role, UserRole.teacher)
                self.assertEqual(sync_calls["count"], 1)
        finally:
            MoodleService.authenticate_user_with_session = original_auth
            MoodleService.sync_courses = original_sync
            MoodleService.register_live_credentials = original_register

    def test_teacher_login_survives_sync_failure(self) -> None:
        self._create_user(email="syncfail@example.com", role=UserRole.student)

        original_auth = MoodleService.authenticate_user_with_session
        original_sync = MoodleService.sync_courses
        original_register = MoodleService.register_live_credentials

        async def fake_auth(username: str, password: str):
            return DummyClient(), "<html></html>", {"name": "Teacher", "email": "syncfail@example.com"}

        async def fake_sync(*args, **kwargs):
            raise RuntimeError("temporary sync failure")

        def fake_register(*args, **kwargs):
            return None

        MoodleService.authenticate_user_with_session = staticmethod(fake_auth)
        MoodleService.sync_courses = staticmethod(fake_sync)
        MoodleService.register_live_credentials = staticmethod(fake_register)

        try:
            with SessionLocal() as db:
                payload = MoodleLoginRequest(username="teach02", password="secret", role=UserRole.teacher)
                tokens = asyncio.run(AuthService.moodle_login(db, payload))
                self.assertTrue(bool(tokens.access_token))

            with SessionLocal() as db:
                user = db.query(User).filter(User.email == "syncfail@example.com").first()
                self.assertIsNotNone(user)
                self.assertEqual(user.role, UserRole.teacher)
        finally:
            MoodleService.authenticate_user_with_session = original_auth
            MoodleService.sync_courses = original_sync
            MoodleService.register_live_credentials = original_register

    def test_refresh_rotation_handles_naive_sqlite_datetime(self) -> None:
        user = self._create_user(email="refresh@example.com", role=UserRole.student)

        with SessionLocal() as db:
            token, jti = RefreshSessionService.create(db, user.id)
            session = db.query(RefreshSession).filter(RefreshSession.jti == jti).first()
            self.assertIsNotNone(session)
            session.expires_at = datetime.now() + timedelta(days=1)
            db.commit()

            user_id, next_token = RefreshSessionService.rotate(db, token)
            self.assertEqual(user_id, user.id)
            self.assertTrue(bool(next_token))

    def test_student_routes_require_student_role(self) -> None:
        teacher = self._create_user(email="teacher-only@example.com", role=UserRole.teacher)
        student = self._create_user(email="student-only@example.com", role=UserRole.student)
        student_gate = require_role(UserRole.student)

        with self.assertRaises(HTTPException) as exc:
            student_gate(teacher)
        self.assertEqual(exc.exception.status_code, 403)

        allowed = student_gate(student)
        self.assertEqual(allowed.id, student.id)


if __name__ == "__main__":
    unittest.main()
