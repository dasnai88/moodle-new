from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth.deps import require_role
from database.session import get_db
from models.attendance import Attendance
from models.course_assistant import CourseAssistant
from models.course import Course
from models.course_enrollment import CourseEnrollment
from models.group import Group
from models.enums import AttendanceStatus, UserRole
from models.homework import Homework, HomeworkSubmission
from models.homework_review import HomeworkReview
from models.notification import Notification
from models.user import User
from schemas.assistant import AssistantLinkRequest
from schemas.attendance import StudentAttendanceOut
from schemas.course import StudentCourseOut
from schemas.homework import StudentHomeworkOut
from schemas.notification import NotificationOut
from schemas.student import StudentBootstrapOut, StudentProfileOut
from services.assistant_service import AssistantService
from services.homework_service import HomeworkService
from services.moodle_service import MoodleService

router = APIRouter(prefix="/student", tags=["Student"])
student_read_access = require_role(UserRole.student)


def _raise_live_moodle_error(exc: RuntimeError) -> None:
    raise HTTPException(status_code=502, detail=str(exc) or "Не удалось загрузить живые данные Moodle") from exc


def _student_local_course_ids(db: Session, current_user: User) -> list[int]:
    course_ids: set[int] = set()

    if current_user.group_id:
        group = db.query(Group).filter(Group.id == current_user.group_id).first()
        if group and group.course_id:
            course_ids.add(group.course_id)

    course_ids.update(
        course_id
        for (course_id,) in db.query(CourseEnrollment.course_id)
        .filter(CourseEnrollment.user_id == current_user.id)
        .all()
    )

    return sorted(course_ids)


async def _get_student_snapshot_or_none(user_id: int, refresh: bool = False):
    try:
        return await MoodleService.get_student_snapshot(user_id, force=refresh)
    except RuntimeError:
        return None


@router.get("/profile", response_model=StudentProfileOut)
async def student_profile(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    group = db.query(Group).filter(Group.id == current_user.group_id).first() if current_user.group_id else None
    course_ids = _student_local_course_ids(db, current_user)
    attendance_rows = db.query(Attendance).filter(Attendance.student_id == current_user.id).all()
    present_count = sum(1 for row in attendance_rows if row.status == AttendanceStatus.present)
    attendance_percent = round((present_count / len(attendance_rows)) * 100, 2) if attendance_rows else 0.0
    homework_count = (
        db.query(func.count(Homework.id))
        .filter(Homework.course_id.in_(course_ids))  # type: ignore[arg-type]
        .scalar()
        if course_ids
        else 0
    ) or 0
    notifications_count = db.query(func.count(Notification.id)).filter(Notification.user_id == current_user.id).scalar() or 0
    assistant_courses_count = db.query(func.count(CourseAssistant.id)).filter(CourseAssistant.student_id == current_user.id).scalar() or 0

    snapshot = await _get_student_snapshot_or_none(current_user.id, refresh=refresh)
    if snapshot:
        live_profile = snapshot.profile
        live_attendance_percent = round(
            (
                sum(1 for row in snapshot.attendance if row.get("status") == "present")
                / len(snapshot.attendance)
            )
            * 100,
            2,
        ) if snapshot.attendance else attendance_percent
        return StudentProfileOut(
            id=current_user.id,
            name=current_user.name or str(live_profile.get("name") or current_user.email),
            email=current_user.email,
            group_id=current_user.group_id,
            group_name=group.name if group else None,
            telegram_id=current_user.telegram_id,
            courses_count=max(len(course_ids), len(snapshot.courses)),
            homework_count=max(homework_count, len(snapshot.homework)),
            attendance_percent=live_attendance_percent,
            notifications_count=max(notifications_count, len(snapshot.notifications)),
            assistant_courses_count=assistant_courses_count,
            data_source=snapshot.source,
            snapshot_captured_at=snapshot.captured_at,
        )

    return StudentProfileOut(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        group_id=current_user.group_id,
        group_name=group.name if group else None,
        telegram_id=current_user.telegram_id,
        courses_count=len(course_ids),
        homework_count=homework_count,
        attendance_percent=attendance_percent,
        notifications_count=notifications_count,
        assistant_courses_count=assistant_courses_count,
        data_source="local",
        snapshot_captured_at=None,
    )


@router.get("/bootstrap", response_model=StudentBootstrapOut)
async def student_bootstrap(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    profile = await student_profile(current_user=current_user, db=db, refresh=refresh)
    courses = await student_courses(current_user=current_user, db=db, refresh=refresh)
    homework = await student_homework(current_user=current_user, db=db, refresh=refresh)
    attendance = await student_attendance(current_user=current_user, db=db, refresh=refresh)
    notifications = await student_notifications(current_user=current_user, db=db, refresh=refresh)
    return StudentBootstrapOut(
        profile=profile,
        courses=courses,
        homework=homework,
        attendance=attendance,
        notifications=notifications,
    )


@router.post("/assistant/link")
def student_link_assistant(
    payload: AssistantLinkRequest,
    current_user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
):
    link = AssistantService.consume_invite(db, payload.code, current_user)
    return {"status": "привязан", "course_id": link.course_id}


@router.get("/courses", response_model=list[StudentCourseOut])
async def student_courses(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    group = db.query(Group).filter(Group.id == current_user.group_id).first() if current_user.group_id else None
    query = db.query(Course, User.name).outerjoin(User, User.id == Course.teacher_id)
    local_course_ids = _student_local_course_ids(db, current_user)

    if local_course_ids:
        rows = query.filter(Course.id.in_(local_course_ids)).order_by(Course.name.asc()).all()  # type: ignore[arg-type]
        return [
            StudentCourseOut(
                id=course.id,
                name=course.name,
                teacher_id=course.teacher_id,
                teacher_name=teacher_name,
                moodle_id=course.moodle_id,
                group_id=group.id if group and group.course_id == course.id else None,
                group_name=group.name if group and group.course_id == course.id else None,
            )
            for course, teacher_name in rows
        ]

    snapshot = await _get_student_snapshot_or_none(current_user.id, refresh=refresh)
    if snapshot:
        rows = snapshot.courses
        return [
            StudentCourseOut(
                id=int(item["id"]),
                name=str(item.get("displayname") or item.get("fullname") or f"Course #{item['id']}"),
                teacher_id=0,
                teacher_name="Moodle",
                moodle_id=str(item["id"]),
                group_id=None,
                group_name=None,
            )
            for item in rows
        ]

    return []


@router.get("/attendance", response_model=list[StudentAttendanceOut])
async def student_attendance(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    rows = (
        db.query(Attendance, Course.name)
        .join(Course, Course.id == Attendance.course_id)
        .filter(Attendance.student_id == current_user.id)
        .order_by(Attendance.date.desc())
        .all()
    )
    if rows:
        return [
            StudentAttendanceOut(
                id=attendance.id,
                student_id=attendance.student_id,
                course_id=attendance.course_id,
                course_name=course_name,
                date=attendance.date,
                status=attendance.status,
            )
            for attendance, course_name in rows
        ]

    snapshot = await _get_student_snapshot_or_none(current_user.id, refresh=refresh)
    if snapshot:
        live_rows = snapshot.attendance
        return [
            StudentAttendanceOut(
                id=int(item["id"]),
                student_id=current_user.id,
                course_id=int(item["course_id"]),
                course_name=str(item["course_name"]),
                date=item["date"],
                status=item["status"],
            )
            for item in live_rows
        ]

    return []


@router.get("/homework", response_model=list[StudentHomeworkOut])
async def student_homework(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    q = (
        db.query(
            Homework,
            Course.name,
            HomeworkSubmission.id,
            HomeworkSubmission.file_url,
            HomeworkSubmission.submitted_at,
            HomeworkReview.grade,
            HomeworkReview.feedback,
            HomeworkReview.graded_at,
        )
        .join(Course, Course.id == Homework.course_id)
        .outerjoin(
            HomeworkSubmission,
            (HomeworkSubmission.homework_id == Homework.id) & (HomeworkSubmission.student_id == current_user.id),
        )
        .outerjoin(HomeworkReview, HomeworkReview.submission_id == HomeworkSubmission.id)
    )
    course_ids = _student_local_course_ids(db, current_user)
    if course_ids:
        q = q.filter(Homework.course_id.in_(course_ids))  # type: ignore[arg-type]
    rows = q.order_by(Homework.created_at.desc()).all()
    if rows:
        return [
            StudentHomeworkOut(
                id=homework.id,
                course_id=homework.course_id,
                course_name=course_name,
                title=homework.title,
                description=homework.description,
                file_url=homework.file_url,
                created_at=homework.created_at,
                submission_id=submission_id,
                submission_file_url=submission_file_url,
                submitted_at=submitted_at,
                grade=float(grade) if grade is not None else None,
                feedback=feedback,
                graded_at=graded_at,
            )
            for homework, course_name, submission_id, submission_file_url, submitted_at, grade, feedback, graded_at in rows
        ]

    snapshot = await _get_student_snapshot_or_none(current_user.id, refresh=refresh)
    if snapshot:
        live_rows = snapshot.homework
        return [
            StudentHomeworkOut(
                id=int(item["id"]),
                course_id=int(item["course_id"]),
                course_name=str(item["course_name"]),
                title=str(item["title"]),
                description=str(item["description"]),
                file_url=item.get("file_url"),
                created_at=item["created_at"],
                submission_id=None,
                submission_file_url=None,
                submitted_at=None,
                grade=None,
                feedback=None,
                graded_at=None,
            )
            for item in live_rows
        ]

    return []


@router.get("/notifications", response_model=list[NotificationOut])
async def student_notifications(
    current_user: User = Depends(student_read_access),
    db: Session = Depends(get_db),
    refresh: bool = Query(default=False),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    if rows:
        return rows

    snapshot = await _get_student_snapshot_or_none(current_user.id, refresh=refresh)
    if snapshot:
        live_rows = snapshot.notifications
        return [
            NotificationOut(
                id=int(item["id"]),
                user_id=current_user.id,
                message=str(item["message"]),
                created_at=item["created_at"],
            )
            for item in live_rows
        ]

    return []


@router.post("/homework/{homework_id}/submit")
async def submit_homework(
    homework_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
):
    homework = db.query(Homework).filter(Homework.id == homework_id).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Домашнее задание не найдено")

    stored_file = await HomeworkService._store_file(file)
    if not stored_file:
        raise HTTPException(status_code=400, detail="Нужно прикрепить файл")

    submission = (
        db.query(HomeworkSubmission)
        .filter(HomeworkSubmission.homework_id == homework_id, HomeworkSubmission.student_id == current_user.id)
        .first()
    )
    if submission:
        HomeworkService._delete_file(submission.file_url)
        submission.file_url = stored_file
    else:
        submission = HomeworkSubmission(homework_id=homework_id, student_id=current_user.id, file_url=stored_file)
        db.add(submission)

    db.commit()
    db.refresh(submission)
    return {"status": "отправлено", "submission_id": submission.id}
