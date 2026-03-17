from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from models.attendance import Attendance
from database.session import get_db
from models.course import Course
from models.course_assistant import CourseAssistant
from models.course_enrollment import CourseEnrollment
from models.group import Group
from models.homework import Homework
from models.enums import AttendanceStatus
from models.notification import Notification
from models.user import User
from services.moodle_service import MoodleService

router = APIRouter(prefix="/bot", tags=["Bot"])


def _bot_local_course_ids(db: Session, student: User) -> list[int]:
    course_ids: set[int] = set()
    if student.group_id:
        group = db.query(Group).filter(Group.id == student.group_id).first()
        if group and group.course_id:
            course_ids.add(group.course_id)
    course_ids.update(
        course_id
        for (course_id,) in db.query(CourseEnrollment.course_id)
        .filter(CourseEnrollment.user_id == student.id)
        .all()
    )
    return sorted(course_ids)


async def _bot_student_snapshot(student_id: int, refresh: bool = False):
    try:
        return await MoodleService.get_student_snapshot(student_id, force=refresh)
    except RuntimeError as exc:
        if refresh:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return None


def _find_student_or_404(db: Session, telegram_id: str) -> User:
    student = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Студент не привязан")
    return student


@router.get("/student/courses/{telegram_id}")
async def bot_student_courses(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    items: list[dict] = []
    seen_ids: set[int] = set()

    if student.group_id:
        row = (
            db.query(Group, Course)
            .join(Course, Course.id == Group.course_id)
            .filter(Group.id == student.group_id)
            .first()
        )
        if row:
            group, course = row
            items.append({"id": course.id, "name": course.name, "group_name": group.name})
            seen_ids.add(course.id)

    rows = (
        db.query(Course)
        .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
        .filter(CourseEnrollment.user_id == student.id)
        .order_by(Course.name.asc())
        .all()
    )
    for course in rows:
        if course.id in seen_ids:
            continue
        items.append({"id": course.id, "name": course.name, "group_name": None})
        seen_ids.add(course.id)

    snapshot = await _bot_student_snapshot(student.id)
    if snapshot:
        for item in snapshot.courses:
            course_id = int(item["id"])
            if course_id in seen_ids:
                continue
            items.append(
                {
                    "id": course_id,
                    "name": str(item.get("displayname") or item.get("fullname") or f"Course #{item['id']}"),
                    "group_name": None,
                }
            )
            seen_ids.add(course_id)

    return items


@router.get("/student/homework/{telegram_id}")
async def bot_student_homework(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    course_ids = set(_bot_local_course_ids(db, student))
    if not course_ids:
        snapshot = await _bot_student_snapshot(student.id)
        if snapshot:
            live_rows = snapshot.homework
            return [{"id": int(item["id"]), "title": str(item["title"])} for item in live_rows]
        return []
    rows = (
        db.query(Homework)
        .filter(Homework.course_id.in_(list(course_ids)))  # type: ignore[arg-type]
        .order_by(Homework.created_at.desc())
        .all()
    )
    if rows:
        return [{"id": item.id, "title": item.title} for item in rows]

    snapshot = await _bot_student_snapshot(student.id)
    if snapshot:
        return [{"id": int(item["id"]), "title": str(item["title"])} for item in snapshot.homework]
    return []


@router.get("/student/stats/{telegram_id}")
async def bot_student_stats(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    group = db.query(Group).filter(Group.id == student.group_id).first() if student.group_id else None
    course_ids = _bot_local_course_ids(db, student)
    assistant_courses_count = db.query(func.count(CourseAssistant.id)).filter(CourseAssistant.student_id == student.id).scalar() or 0
    local_homework_count = (
        db.query(func.count(Homework.id)).filter(Homework.course_id.in_(course_ids)).scalar() if course_ids else 0
    ) or 0
    local_notifications_count = db.query(func.count(Notification.id)).filter(Notification.user_id == student.id).scalar() or 0
    attendance_rows = db.query(Attendance).filter(Attendance.student_id == student.id).all()
    local_attendance_percent = (
        round((sum(1 for row in attendance_rows if row.status == AttendanceStatus.present) / len(attendance_rows)) * 100, 2)
        if attendance_rows
        else 0.0
    )

    snapshot = await _bot_student_snapshot(student.id)
    attendance_percent = local_attendance_percent
    courses_count = len(course_ids)
    homework_count = local_homework_count
    notifications_count = local_notifications_count
    data_source = "local"
    updated_at = None

    if snapshot:
        courses_count = max(courses_count, len(snapshot.courses))
        homework_count = max(homework_count, len(snapshot.homework))
        notifications_count = max(notifications_count, len(snapshot.notifications))
        if snapshot.attendance:
            attendance_percent = round(
                (sum(1 for row in snapshot.attendance if row.get("status") == "present") / len(snapshot.attendance)) * 100,
                2,
            )
        data_source = snapshot.source
        updated_at = snapshot.captured_at

    return {
        "name": student.name,
        "email": student.email,
        "group_name": group.name if group else None,
        "telegram_id": student.telegram_id,
        "courses_count": courses_count,
        "homework_count": homework_count,
        "attendance_percent": attendance_percent,
        "notifications_count": notifications_count,
        "assistant_courses_count": assistant_courses_count,
        "data_source": data_source,
        "updated_at": updated_at,
    }


@router.get("/student/attendance/{telegram_id}")
async def bot_student_attendance(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    rows = (
        db.query(Attendance, Course.name)
        .join(Course, Course.id == Attendance.course_id)
        .filter(Attendance.student_id == student.id)
        .order_by(Attendance.date.desc())
        .limit(10)
        .all()
    )
    if rows:
        return [
            {
                "course_name": course_name,
                "date": attendance.date.isoformat(),
                "status": attendance.status.value,
            }
            for attendance, course_name in rows
        ]

    snapshot = await _bot_student_snapshot(student.id)
    if snapshot:
        return [
            {
                "course_name": str(item["course_name"]),
                "date": str(item["date"]),
                "status": str(item["status"]),
            }
            for item in snapshot.attendance[:10]
        ]
    return []


@router.get("/student/notifications/{telegram_id}")
async def bot_student_notifications(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == student.id)
        .order_by(Notification.created_at.desc())
        .limit(10)
        .all()
    )
    if rows:
        return [
            {
                "message": item.message,
                "created_at": item.created_at.isoformat(),
            }
            for item in rows
        ]

    snapshot = await _bot_student_snapshot(student.id)
    if snapshot:
        return [
            {
                "message": str(item["message"]),
                "created_at": str(item["created_at"]),
            }
            for item in snapshot.notifications[:10]
        ]
    return []


@router.post("/student/refresh/{telegram_id}")
async def bot_student_refresh(telegram_id: str, db: Session = Depends(get_db)):
    student = _find_student_or_404(db, telegram_id)
    snapshot = await _bot_student_snapshot(student.id, refresh=True)
    return {
        "status": "updated",
        "data_source": snapshot.source,
        "updated_at": snapshot.captured_at,
        "courses_count": len(snapshot.courses),
        "homework_count": len(snapshot.homework),
        "notifications_count": len(snapshot.notifications),
    }
