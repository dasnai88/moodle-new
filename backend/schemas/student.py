from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr

from schemas.attendance import StudentAttendanceOut
from schemas.course import StudentCourseOut
from schemas.homework import StudentHomeworkOut
from schemas.notification import NotificationOut


class StudentProfileOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    group_id: int | None
    group_name: str | None
    telegram_id: str | None
    courses_count: int
    homework_count: int
    attendance_percent: float
    notifications_count: int
    assistant_courses_count: int = 0
    data_source: str = "local"
    snapshot_captured_at: datetime | None = None


class StudentBootstrapOut(BaseModel):
    profile: StudentProfileOut
    courses: list[StudentCourseOut]
    homework: list[StudentHomeworkOut]
    attendance: list[StudentAttendanceOut]
    notifications: list[NotificationOut]
