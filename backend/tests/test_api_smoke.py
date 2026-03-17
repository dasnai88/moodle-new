from __future__ import annotations

import os
import sys
import unittest
import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DB_PATH = Path(__file__).resolve().with_name("test_api_smoke.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["STORAGE_ROOT"] = str((BACKEND_ROOT / "storage").as_posix())
os.environ["MOODLE_BASE_URL"] = "https://moodle.kstu.ru"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fastapi.testclient import TestClient

from api.main import app
from auth.security import create_access_token, hash_password
from database.session import Base, SessionLocal, engine
from models.attendance import Attendance
from models.course import Course
from models.course_assistant import CourseAssistant
from models.course_enrollment import CourseEnrollment
from models.enums import AttendanceStatus, UserRole
from models.group import Group
from models.homework import Homework
from models.notification import Notification
from models.student_snapshot_cache import StudentSnapshotCache
from models.user import User
from services.moodle_service import MoodleService, MoodleStudentSnapshot
from services.refresh_session_service import RefreshSessionService


class DummyClient:
    async def aclose(self) -> None:
        return None


class ApiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()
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

    def _headers_for(self, user_id: int) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}

    def _create_user(
        self,
        *,
        name: str,
        email: str,
        role: UserRole,
        group_id: int | None = None,
        telegram_id: str | None = None,
    ) -> int:
        with SessionLocal() as db:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password("secret"),
                role=role,
                group_id=group_id,
                telegram_id=telegram_id,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            return user.id

    def _store_snapshot_cache(
        self,
        user_id: int,
        *,
        courses: list[dict] | None = None,
        homework: list[dict] | None = None,
        attendance: list[dict] | None = None,
        notifications: list[dict] | None = None,
        profile: dict | None = None,
    ) -> None:
        with SessionLocal() as db:
            db.add(
                StudentSnapshotCache(
                    user_id=user_id,
                    source="live",
                    payload=json.dumps(
                        {
                            "profile": profile or {"name": "Snapshot Student"},
                            "courses": courses or [],
                            "homework": homework or [],
                            "attendance": attendance or [],
                            "notifications": notifications or [],
                        },
                        ensure_ascii=False,
                    ),
                    captured_at=datetime(2026, 3, 17, 19, 0, tzinfo=timezone.utc),
                )
            )
            db.commit()

    def test_student_bootstrap_returns_local_state(self) -> None:
        with SessionLocal() as db:
            teacher = User(
                name="Преподаватель",
                email="teacher@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.teacher,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)

            course = Course(name="Математика", teacher_id=teacher.id, moodle_id="101")
            db.add(course)
            db.commit()
            db.refresh(course)

            group = Group(name="ИВТ-101", course_id=course.id)
            db.add(group)
            db.commit()
            db.refresh(group)

            student = User(
                name="Студент",
                email="student@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.student,
                group_id=group.id,
                telegram_id="tg-101",
            )
            db.add(student)
            db.commit()
            db.refresh(student)

            db.add(
                Homework(
                    course_id=course.id,
                    title="Лабораторная работа 1",
                    description="Решить задачи",
                )
            )
            db.add(
                Attendance(
                    student_id=student.id,
                    course_id=course.id,
                    date=date(2026, 3, 17),
                    status=AttendanceStatus.present,
                )
            )
            db.add(Notification(user_id=student.id, message="Новое объявление"))
            db.commit()
            student_id = student.id

        response = self.client.get("/student/bootstrap", headers=self._headers_for(student_id))
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["profile"]["name"], "Студент")
        self.assertEqual(payload["profile"]["courses_count"], 1)
        self.assertEqual(payload["profile"]["homework_count"], 1)
        self.assertEqual(payload["profile"]["notifications_count"], 1)
        self.assertEqual(payload["courses"][0]["name"], "Математика")
        self.assertEqual(payload["homework"][0]["title"], "Лабораторная работа 1")
        self.assertEqual(payload["attendance"][0]["status"], "present")
        self.assertEqual(payload["notifications"][0]["message"], "Новое объявление")

    def test_student_bootstrap_rejects_teacher_role(self) -> None:
        teacher_id = self._create_user(
            name="Преподаватель",
            email="teacher-only@example.com",
            role=UserRole.teacher,
        )

        response = self.client.get("/student/bootstrap", headers=self._headers_for(teacher_id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "Недостаточно прав")

    def test_student_profile_uses_cached_snapshot_without_live_session(self) -> None:
        student_id = self._create_user(
            name="Snapshot Student",
            email="snapshot-student@example.com",
            role=UserRole.student,
        )
        self._store_snapshot_cache(
            student_id,
            courses=[{"id": 501, "fullname": "Алгоритмы"}],
            homework=[{"id": 601, "course_id": 501, "course_name": "Алгоритмы", "title": "Практика", "description": "Сдать", "created_at": "2026-03-17T10:00:00+00:00"}],
            attendance=[{"id": 701, "course_id": 501, "course_name": "Алгоритмы", "date": "2026-03-17", "status": "present"}],
            notifications=[{"id": 801, "message": "Новое объявление", "created_at": "2026-03-17T11:00:00+00:00"}],
        )

        response = self.client.get("/student/profile", headers=self._headers_for(student_id))
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["courses_count"], 1)
        self.assertEqual(payload["homework_count"], 1)
        self.assertEqual(payload["notifications_count"], 1)
        self.assertEqual(payload["attendance_percent"], 100.0)
        self.assertEqual(payload["data_source"], "cached")

    def test_local_login_and_me_flow(self) -> None:
        user_id = self._create_user(
            name="Локальный пользователь",
            email="local-login@example.com",
            role=UserRole.student,
        )

        response = self.client.post(
            "/auth/login",
            json={"email": "local-login@example.com", "password": "secret"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(bool(payload["access_token"]))
        self.assertTrue(bool(payload["refresh_token"]))
        self.assertIn("refresh_token", response.cookies)

        me_response = self.client.get(
            "/auth/me",
            headers=self._headers_for(user_id),
        )
        self.assertEqual(me_response.status_code, 200, me_response.text)
        self.assertEqual(me_response.json()["email"], "local-login@example.com")

    def test_assistant_student_sees_only_linked_teacher_homework(self) -> None:
        with SessionLocal() as db:
            teacher = User(
                name="Преподаватель",
                email="owner@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.teacher,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)

            assistant = User(
                name="Ассистент",
                email="assistant@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.student,
            )
            db.add(assistant)
            db.commit()
            db.refresh(assistant)

            course_linked = Course(name="Физика", teacher_id=teacher.id, moodle_id="201")
            course_other = Course(name="Химия", teacher_id=teacher.id, moodle_id="202")
            db.add_all([course_linked, course_other])
            db.commit()
            db.refresh(course_linked)
            db.refresh(course_other)

            db.add(
                CourseAssistant(
                    course_id=course_linked.id,
                    teacher_id=teacher.id,
                    student_id=assistant.id,
                )
            )
            db.add_all(
                [
                    Homework(course_id=course_linked.id, title="Физика ДЗ", description="Сдать отчёт"),
                    Homework(course_id=course_other.id, title="Химия ДЗ", description="Подготовить конспект"),
                ]
            )
            db.commit()
            assistant_id = assistant.id

        response = self.client.get("/teacher/homework", headers=self._headers_for(assistant_id))
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["title"], "Физика ДЗ")

    def test_bot_courses_include_direct_enrollments(self) -> None:
        with SessionLocal() as db:
            teacher = User(
                name="Преподаватель",
                email="courses-owner@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.teacher,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)

            student = User(
                name="Телеграм студент",
                email="telegram-student@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.student,
                telegram_id="5555",
            )
            db.add(student)
            db.commit()
            db.refresh(student)

            course = Course(name="Базы данных", teacher_id=teacher.id, moodle_id="301")
            db.add(course)
            db.commit()
            db.refresh(course)

            db.add(CourseEnrollment(course_id=course.id, user_id=student.id, source="local"))
            db.commit()
            course_id = course.id

        response = self.client.get("/bot/student/courses/5555")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload, [{"id": course_id, "name": "Базы данных", "group_name": None}])

    def test_bot_homework_uses_live_fallback_without_local_data(self) -> None:
        student_id = self._create_user(
            name="Live Student",
            email="live-homework@example.com",
            role=UserRole.student,
            telegram_id="7777",
        )

        snapshot = MoodleStudentSnapshot(
            captured_at=datetime.now(timezone.utc),
            profile={},
            courses=[],
            homework=[{"id": 9001, "title": "Moodle essay"}],
            attendance=[],
            notifications=[],
            source="live",
        )
        with patch.object(
            MoodleService,
            "get_student_snapshot",
            new=AsyncMock(return_value=snapshot),
        ):
            response = self.client.get("/bot/student/homework/7777")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), [{"id": 9001, "title": "Moodle essay"}])
        self.assertIsInstance(student_id, int)

    def test_bot_homework_uses_snapshot_when_local_courses_have_no_homework(self) -> None:
        with SessionLocal() as db:
            teacher = User(
                name="Bot Homework Teacher",
                email="bot-homework-teacher@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.teacher,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)

            course = Course(name="Bot Homework Course", teacher_id=teacher.id, moodle_id="501")
            db.add(course)
            db.commit()
            db.refresh(course)

            group = Group(name="BOT-501", course_id=course.id)
            db.add(group)
            db.commit()
            db.refresh(group)

            student = User(
                name="Bot Homework Student",
                email="bot-homework-student@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.student,
                group_id=group.id,
                telegram_id="8890",
            )
            db.add(student)
            db.commit()
            db.refresh(student)
            student_id = student.id

        snapshot = MoodleStudentSnapshot(
            captured_at=datetime.now(timezone.utc),
            profile={},
            courses=[{"id": 501, "fullname": "Bot Homework Course"}],
            homework=[{"id": 9002, "title": "Snapshot homework"}],
            attendance=[],
            notifications=[],
            source="live",
        )
        with patch.object(
            MoodleService,
            "get_student_snapshot",
            new=AsyncMock(return_value=snapshot),
        ):
            response = self.client.get("/bot/student/homework/8890")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), [{"id": 9002, "title": "Snapshot homework"}])
        self.assertIsInstance(student_id, int)

    def test_bot_stats_use_cached_snapshot(self) -> None:
        student_id = self._create_user(
            name="Stats Student",
            email="stats-student@example.com",
            role=UserRole.student,
            telegram_id="8888",
        )
        with SessionLocal() as db:
            teacher = User(
                name="Stats Teacher",
                email="stats-teacher@example.com",
                password_hash=hash_password("secret"),
                role=UserRole.teacher,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)

            course = Course(name="Stats Course", teacher_id=teacher.id, moodle_id="1")
            db.add(course)
            db.commit()
            db.refresh(course)

            db.add(CourseAssistant(course_id=course.id, teacher_id=teacher.id, student_id=student_id))
            db.commit()

        self._store_snapshot_cache(
            student_id,
            courses=[{"id": 1, "fullname": "Сети"}],
            homework=[{"id": 2, "course_id": 1, "course_name": "Сети", "title": "Лаба", "description": "", "created_at": "2026-03-17T10:00:00+00:00"}],
            attendance=[{"id": 3, "course_id": 1, "course_name": "Сети", "date": "2026-03-17", "status": "present"}],
            notifications=[{"id": 4, "message": "Проверка", "created_at": "2026-03-17T11:00:00+00:00"}],
        )

        response = self.client.get("/bot/student/stats/8888")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["courses_count"], 1)
        self.assertEqual(payload["homework_count"], 1)
        self.assertEqual(payload["notifications_count"], 1)
        self.assertEqual(payload["attendance_percent"], 100.0)
        self.assertEqual(payload["assistant_courses_count"], 1)
        self.assertEqual(payload["data_source"], "cached")

    def test_telegram_link_code_flow_updates_user(self) -> None:
        user_id = self._create_user(
            name="Telegram User",
            email="telegram-link@example.com",
            role=UserRole.student,
        )

        code_response = self.client.post(
            "/auth/telegram/link-code",
            headers=self._headers_for(user_id),
        )
        self.assertEqual(code_response.status_code, 200, code_response.text)
        code = code_response.json()["code"]

        link_response = self.client.post(
            "/auth/telegram/link",
            json={"code": code, "telegram_id": "123456789"},
        )
        self.assertEqual(link_response.status_code, 200, link_response.text)
        self.assertEqual(link_response.json()["status"], "привязан")

        with SessionLocal() as db:
            user = db.query(User).filter(User.id == user_id).first()
            self.assertIsNotNone(user)
            self.assertEqual(user.telegram_id, "123456789")

    def test_generating_new_telegram_code_invalidates_previous_one(self) -> None:
        user_id = self._create_user(
            name="Telegram Rotating User",
            email="telegram-rotate@example.com",
            role=UserRole.student,
        )

        first = self.client.post("/auth/telegram/link-code", headers=self._headers_for(user_id))
        second = self.client.post("/auth/telegram/link-code", headers=self._headers_for(user_id))
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        first_code = first.json()["code"]
        second_code = second.json()["code"]
        self.assertNotEqual(first_code, second_code)

        invalid = self.client.post(
            "/auth/telegram/link",
            json={"code": first_code, "telegram_id": "111"},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json()["detail"], "Неверный или истёкший код привязки Telegram")

        valid = self.client.post(
            "/auth/telegram/link",
            json={"code": second_code, "telegram_id": "222"},
        )
        self.assertEqual(valid.status_code, 200, valid.text)

    def test_cannot_link_same_telegram_to_another_user(self) -> None:
        first_user_id = self._create_user(
            name="Telegram One",
            email="telegram-one@example.com",
            role=UserRole.student,
        )
        second_user_id = self._create_user(
            name="Telegram Two",
            email="telegram-two@example.com",
            role=UserRole.student,
        )

        first_code = self.client.post("/auth/telegram/link-code", headers=self._headers_for(first_user_id)).json()["code"]
        second_code = self.client.post("/auth/telegram/link-code", headers=self._headers_for(second_user_id)).json()["code"]

        first_link = self.client.post(
            "/auth/telegram/link",
            json={"code": first_code, "telegram_id": "555000"},
        )
        self.assertEqual(first_link.status_code, 200, first_link.text)

        second_link = self.client.post(
            "/auth/telegram/link",
            json={"code": second_code, "telegram_id": "555000"},
        )
        self.assertEqual(second_link.status_code, 409)
        self.assertEqual(second_link.json()["detail"], "Этот Telegram уже привязан к другому аккаунту")

    def test_refresh_endpoint_rotates_token_without_datetime_errors(self) -> None:
        user_id = self._create_user(
            name="Refresh User",
            email="refresh-endpoint@example.com",
            role=UserRole.student,
        )

        with SessionLocal() as db:
            refresh_token, _ = RefreshSessionService.create(db, user_id)

        response = self.client.post("/auth/refresh", json={"refresh_token": refresh_token})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(bool(payload["access_token"]))
        self.assertTrue(bool(payload["refresh_token"]))

    def test_admin_cannot_assign_student_as_course_teacher(self) -> None:
        admin_id = self._create_user(
            name="Администратор",
            email="admin@example.com",
            role=UserRole.admin,
        )
        student_id = self._create_user(
            name="Не преподаватель",
            email="not-teacher@example.com",
            role=UserRole.student,
        )

        response = self.client.post(
            "/admin/courses",
            headers=self._headers_for(admin_id),
            json={"name": "Новый курс", "teacher_id": student_id, "moodle_id": None},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"],
            "Выбранного пользователя нельзя назначить преподавателем курса",
        )

    def test_moodle_login_endpoint_preserves_student_role_choice(self) -> None:
        self._create_user(
            name="Бывший преподаватель",
            email="student-moodle@example.com",
            role=UserRole.teacher,
        )

        fake_auth = AsyncMock(
            return_value=(
                DummyClient(),
                "<html></html>",
                {"name": "Студент Moodle", "email": "student-moodle@example.com"},
            )
        )
        fake_warm = AsyncMock(return_value=None)
        fake_sync = AsyncMock(return_value=0)

        with patch.object(MoodleService, "authenticate_user_with_session", new=fake_auth), patch.object(
            MoodleService, "register_live_credentials", return_value=None
        ), patch.object(MoodleService, "warm_live_student_snapshot", new=fake_warm), patch.object(
            MoodleService, "sync_courses", new=fake_sync
        ):
            response = self.client.post(
                "/auth/moodle/login",
                json={"username": "248821", "password": "secret", "role": "student"},
            )

        self.assertEqual(response.status_code, 200, response.text)
        fake_warm.assert_awaited_once()
        fake_sync.assert_not_awaited()

        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "student-moodle@example.com").first()
            self.assertIsNotNone(user)
            self.assertEqual(user.role, UserRole.student)


if __name__ == "__main__":
    unittest.main()
