from __future__ import annotations

import asyncio
import hashlib
import json
import re
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from api.config import settings
from auth.security import hash_password
from database.session import SessionLocal
from models.course import Course
from models.course_enrollment import CourseEnrollment
from models.enums import UserRole
from models.student_snapshot_cache import StudentSnapshotCache
from models.user import User


EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+", re.IGNORECASE)
COURSE_ID_RE = re.compile(r"/course/view\.php\?id=(\d+)", re.IGNORECASE)
ASSIGN_ID_RE = re.compile(r"/mod/assign/view\.php\?id=(\d+)", re.IGNORECASE)
DATETIME_PATTERNS = (
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
)


@dataclass
class MoodleCredentialContext:
    username: str
    password: str
    cached_at: datetime


@dataclass
class MoodleStudentSnapshot:
    captured_at: datetime
    profile: dict[str, Any]
    courses: list[dict[str, Any]]
    homework: list[dict[str, Any]]
    attendance: list[dict[str, Any]]
    notifications: list[dict[str, Any]]
    source: str = "live"


class MoodleService:
    _credential_ttl = timedelta(hours=12)
    _snapshot_ttl = timedelta(seconds=90)
    _live_snapshot_timeout_seconds = 12.0
    _live_credentials: dict[int, MoodleCredentialContext] = {}
    _student_snapshots: dict[int, MoodleStudentSnapshot] = {}
    _student_snapshot_locks: dict[int, asyncio.Lock] = {}

    @staticmethod
    def auth_mode() -> str:
        if settings.moodle_token and settings.moodle_token != "CHANGE_ME":
            return "token"
        if settings.moodle_username and settings.moodle_password:
            return "credentials"
        return "not_configured"

    @staticmethod
    def register_live_credentials(user_id: int, username: str, password: str) -> None:
        MoodleService._live_credentials[user_id] = MoodleCredentialContext(
            username=username,
            password=password,
            cached_at=datetime.now(timezone.utc),
        )
        MoodleService.invalidate_live_snapshot(user_id)

    @staticmethod
    def clear_live_credentials(user_id: int) -> None:
        MoodleService._live_credentials.pop(user_id, None)
        MoodleService.invalidate_live_snapshot(user_id)

    @staticmethod
    def has_live_credentials(user_id: int) -> bool:
        return MoodleService._get_live_credentials(user_id) is not None

    @staticmethod
    def get_live_credentials(user_id: int) -> tuple[str, str] | None:
        return MoodleService._get_live_credentials(user_id)

    @staticmethod
    def invalidate_live_snapshot(user_id: int) -> None:
        MoodleService._student_snapshots.pop(user_id, None)

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _json_default(value: Any) -> str:
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        raise TypeError(f"Unsupported JSON value: {type(value)!r}")

    @staticmethod
    def _serialize_snapshot(snapshot: MoodleStudentSnapshot) -> str:
        payload = {
            "profile": snapshot.profile,
            "courses": snapshot.courses,
            "homework": snapshot.homework,
            "attendance": snapshot.attendance,
            "notifications": snapshot.notifications,
        }
        return json.dumps(payload, ensure_ascii=False, default=MoodleService._json_default)

    @staticmethod
    def _persist_snapshot_cache(user_id: int, snapshot: MoodleStudentSnapshot) -> None:
        payload = MoodleService._serialize_snapshot(snapshot)
        captured_at = MoodleService._as_utc(snapshot.captured_at)
        db = SessionLocal()
        try:
            row = db.query(StudentSnapshotCache).filter(StudentSnapshotCache.user_id == user_id).first()
            if not row:
                row = StudentSnapshotCache(
                    user_id=user_id,
                    source=snapshot.source,
                    payload=payload,
                    captured_at=captured_at,
                )
                db.add(row)
            else:
                row.source = snapshot.source
                row.payload = payload
                row.captured_at = captured_at
            db.commit()
        finally:
            db.close()

    @staticmethod
    def _load_cached_snapshot(user_id: int) -> MoodleStudentSnapshot | None:
        db = SessionLocal()
        try:
            row = db.query(StudentSnapshotCache).filter(StudentSnapshotCache.user_id == user_id).first()
            if not row:
                return None
            try:
                payload = json.loads(row.payload)
            except json.JSONDecodeError:
                db.delete(row)
                db.commit()
                return None
            return MoodleStudentSnapshot(
                captured_at=MoodleService._as_utc(row.captured_at),
                profile=payload.get("profile") or {},
                courses=payload.get("courses") or [],
                homework=payload.get("homework") or [],
                attendance=payload.get("attendance") or [],
                notifications=payload.get("notifications") or [],
                source="cached",
            )
        finally:
            db.close()

    @staticmethod
    def _get_snapshot_lock(user_id: int) -> asyncio.Lock:
        lock = MoodleService._student_snapshot_locks.get(user_id)
        if lock is None:
            lock = asyncio.Lock()
            MoodleService._student_snapshot_locks[user_id] = lock
        return lock

    @staticmethod
    def _is_fresh_snapshot(snapshot: MoodleStudentSnapshot | None) -> bool:
        return bool(
            snapshot
            and datetime.now(timezone.utc) - snapshot.captured_at <= MoodleService._snapshot_ttl
        )

    @staticmethod
    async def test_connection() -> tuple[bool, str]:
        try:
            courses = await MoodleService.fetch_courses()
            return True, f"Подключение успешно. Видимых курсов: {len(courses)}"
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def _build_client() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=30,
            follow_redirects=True,
            headers={
                "User-Agent": "SMART-EDU-JOURNAL/1.0",
                "Accept-Language": "ru,en;q=0.8",
            },
        )

    @staticmethod
    def _absolute_url(path: str) -> str:
        return urljoin(f"{settings.moodle_base_url.rstrip('/')}/", path)

    @staticmethod
    def _clean_text(value: str) -> str:
        return " ".join(value.split())

    @staticmethod
    def _fallback_email_from_username(username: str) -> str:
        normalized = re.sub(r"[^a-z0-9_.-]", "", username.lower())
        if not normalized:
            normalized = hashlib.sha1(username.encode("utf-8")).hexdigest()[:12]
        return f"moodle_{normalized}@moodle-user.example.com"

    @staticmethod
    def _fallback_email_from_name(course_id: int | str, fullname: str) -> str:
        seed = f"{course_id}:{fullname}".encode("utf-8")
        digest = hashlib.sha1(seed).hexdigest()[:16]
        return f"moodle_user_{digest}@moodle-user.example.com"

    @staticmethod
    def _synthetic_id(seed: str) -> int:
        return int(hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8], 16)

    @staticmethod
    def _extract_login_token(soup: BeautifulSoup) -> str:
        node = soup.select_one('form#login input[name="logintoken"], input[name="logintoken"]')
        return node.get("value", "") if node else ""

    @staticmethod
    def _extract_login_error(soup: BeautifulSoup) -> str | None:
        for selector in ("#loginerrormessage", ".loginerrors", ".alert-danger", ".errorbox", ".errormessage"):
            node = soup.select_one(selector)
            if node:
                text = MoodleService._clean_text(node.get_text(" ", strip=True))
                if text:
                    return text
        return None

    @staticmethod
    def _looks_like_login_page(soup: BeautifulSoup, url: str) -> bool:
        has_login_form = bool(
            soup.select_one("form#login")
            or soup.select_one('input[name="username"]')
            and soup.select_one('input[name="password"]')
        )
        return "/login/index.php" in url and has_login_form

    @staticmethod
    def _has_authenticated_indicators(soup: BeautifulSoup) -> bool:
        if soup.select_one('a[href*="/login/logout.php"]'):
            return True
        if soup.select_one('a[href*="/user/profile.php?id="]'):
            return True
        for node in soup.select(".logininfo"):
            text = MoodleService._clean_text(node.get_text(" ", strip=True)).lower()
            if text and "не вошли" not in text and "вход" not in text:
                return True
            if "гостевой доступ" in text:
                return True
        return False

    @staticmethod
    async def _login_client_with_credentials(username: str, password: str) -> tuple[httpx.AsyncClient, str]:
        client = MoodleService._build_client()
        login_url = MoodleService._absolute_url("/login/index.php")

        resp = await client.get(login_url)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        logintoken = MoodleService._extract_login_token(soup)

        payload = {"username": username, "password": password}
        if logintoken:
            payload["logintoken"] = logintoken

        auth_resp = await client.post(login_url, data=payload)
        auth_resp.raise_for_status()
        auth_soup = BeautifulSoup(auth_resp.text, "html.parser")

        if MoodleService._looks_like_login_page(auth_soup, str(auth_resp.url)):
            error_message = MoodleService._extract_login_error(auth_soup)
            await client.aclose()
            raise RuntimeError(error_message or "Не удалось войти в Moodle. Проверьте логин и пароль")

        if not MoodleService._has_authenticated_indicators(auth_soup):
            await client.aclose()
            raise RuntimeError("Moodle не создал авторизованную сессию")

        return client, auth_resp.text

    @staticmethod
    async def _login_client() -> httpx.AsyncClient:
        client, _ = await MoodleService._login_client_with_credentials(
            settings.moodle_username,
            settings.moodle_password,
        )
        return client

    @staticmethod
    def _extract_hidden_input(soup: BeautifulSoup, name: str) -> str:
        node = soup.select_one(f'form#login input[name="{name}"], input[name="{name}"]')
        return node.get("value", "") if node else ""

    @staticmethod
    def _has_authenticated_indicators(soup: BeautifulSoup) -> bool:
        if soup.select_one('a[href*="/login/logout.php"]'):
            return True
        if soup.select_one('a[href*="/user/profile.php?id="]'):
            return True
        if soup.select_one(".usermenu"):
            return True
        for node in soup.select(".logininfo"):
            text = MoodleService._clean_text(node.get_text(" ", strip=True)).lower()
            if text and "не вошли" not in text and "вход" not in text:
                return True
            if "гостевой доступ" in text:
                return True
        return False

    @staticmethod
    def _has_moodle_session_cookie(client: httpx.AsyncClient) -> bool:
        return any(cookie_name.lower().startswith("moodlesession") for cookie_name in client.cookies.keys())

    @staticmethod
    async def _resolve_authenticated_page(
        client: httpx.AsyncClient,
        auth_resp: httpx.Response,
    ) -> tuple[httpx.Response, BeautifulSoup]:
        auth_soup = BeautifulSoup(auth_resp.text, "html.parser")
        if (
            not MoodleService._looks_like_login_page(auth_soup, str(auth_resp.url))
            and (
                MoodleService._has_authenticated_indicators(auth_soup)
                or MoodleService._has_moodle_session_cookie(client)
            )
        ):
            return auth_resp, auth_soup

        for path in ("/my/", "/my/courses.php", "/"):
            resp = await client.get(MoodleService._absolute_url(path))
            if not resp.is_success:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            if MoodleService._looks_like_login_page(soup, str(resp.url)):
                continue
            if MoodleService._has_authenticated_indicators(soup) or MoodleService._has_moodle_session_cookie(client):
                return resp, soup

        return auth_resp, auth_soup

    @staticmethod
    async def _login_client_with_credentials(username: str, password: str) -> tuple[httpx.AsyncClient, str]:
        client = MoodleService._build_client()
        login_url = MoodleService._absolute_url("/login/index.php")

        resp = await client.get(login_url)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        logintoken = MoodleService._extract_login_token(soup)
        anchor = MoodleService._extract_hidden_input(soup, "anchor")

        payload = {"username": username, "password": password, "anchor": anchor}
        if logintoken:
            payload["logintoken"] = logintoken

        auth_resp = await client.post(
            login_url,
            data=payload,
            headers={
                "Referer": login_url,
                "Origin": settings.moodle_base_url.rstrip("/"),
            },
        )
        auth_resp.raise_for_status()
        landing_resp, landing_soup = await MoodleService._resolve_authenticated_page(client, auth_resp)

        if MoodleService._looks_like_login_page(landing_soup, str(landing_resp.url)):
            error_message = MoodleService._extract_login_error(landing_soup)
            await client.aclose()
            raise RuntimeError(error_message or "Не удалось войти в Moodle. Проверьте логин и пароль")

        if not (
            MoodleService._has_authenticated_indicators(landing_soup)
            or MoodleService._has_moodle_session_cookie(client)
        ):
            await client.aclose()
            raise RuntimeError(
                f"Moodle не создал авторизованную сессию (final_url={landing_resp.url})"
            )

        return client, landing_resp.text

    @staticmethod
    def _is_guest_context(soup: BeautifulSoup) -> bool:
        title = MoodleService._clean_text(soup.title.get_text(" ", strip=True)).lower() if soup.title else ""
        if "гость" in title or "(guest)" in title:
            return True

        for node in soup.select(".logininfo"):
            text = MoodleService._clean_text(node.get_text(" ", strip=True)).lower()
            if "гостевой доступ" in text or "guest access" in text:
                return True

        body_text = MoodleService._clean_text(soup.get_text(" ", strip=True)).lower()
        return "гостевой доступ" in body_text or "(гость)" in body_text

    @staticmethod
    async def _resolve_authenticated_page(
        client: httpx.AsyncClient,
        auth_resp: httpx.Response,
    ) -> tuple[httpx.Response, BeautifulSoup]:
        auth_soup = BeautifulSoup(auth_resp.text, "html.parser")
        if not MoodleService._looks_like_login_page(auth_soup, str(auth_resp.url)):
            return auth_resp, auth_soup

        for path in ("/my/", "/my/courses.php", "/"):
            resp = await client.get(MoodleService._absolute_url(path))
            if not resp.is_success:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            if not MoodleService._looks_like_login_page(soup, str(resp.url)):
                return resp, soup

        return auth_resp, auth_soup

    @staticmethod
    async def _login_client_with_credentials(username: str, password: str) -> tuple[httpx.AsyncClient, str]:
        client = MoodleService._build_client()
        login_url = MoodleService._absolute_url("/login/index.php")

        resp = await client.get(login_url)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        logintoken = MoodleService._extract_login_token(soup)
        anchor = MoodleService._extract_hidden_input(soup, "anchor")

        payload = {"username": username, "password": password, "anchor": anchor}
        if logintoken:
            payload["logintoken"] = logintoken

        auth_resp = await client.post(
            login_url,
            data=payload,
            headers={
                "Referer": login_url,
                "Origin": settings.moodle_base_url.rstrip("/"),
            },
        )
        auth_resp.raise_for_status()
        auth_soup = BeautifulSoup(auth_resp.text, "html.parser")

        if MoodleService._looks_like_login_page(auth_soup, str(auth_resp.url)):
            error_message = MoodleService._extract_login_error(auth_soup)
            await client.aclose()
            raise RuntimeError(error_message or "Не удалось войти в Moodle. Проверьте логин и пароль")

        landing_resp, landing_soup = await MoodleService._resolve_authenticated_page(client, auth_resp)
        if MoodleService._looks_like_login_page(landing_soup, str(landing_resp.url)):
            error_message = MoodleService._extract_login_error(landing_soup)
            await client.aclose()
            raise RuntimeError(
                error_message or f"Moodle returned to the login page (final_url={landing_resp.url})"
            )

        if MoodleService._is_guest_context(landing_soup) and username.strip().lower() != "guest":
            await client.aclose()
            raise RuntimeError("Moodle открыл гостевой доступ вместо авторизации под указанным аккаунтом")

        return client, landing_resp.text

    @staticmethod
    def _get_live_credentials(user_id: int) -> tuple[str, str] | None:
        context = MoodleService._live_credentials.get(user_id)
        if not context:
            return None
        if datetime.now(timezone.utc) - context.cached_at > MoodleService._credential_ttl:
            MoodleService.clear_live_credentials(user_id)
            return None
        return context.username, context.password

    @staticmethod
    def _resolve_credentials(
        username: str | None = None,
        password: str | None = None,
    ) -> tuple[str, str] | None:
        if username and password:
            return username, password
        if settings.moodle_username and settings.moodle_password:
            return settings.moodle_username, settings.moodle_password
        return None

    @staticmethod
    def _extract_user_profile(soup: BeautifulSoup, username: str) -> dict[str, str | None]:
        name = ""
        email = ""
        profile_url = None

        for selector in (
            ".usermenu .usertext",
            "span.usertext",
            '.logininfo a[href*="/user/profile.php?id="]',
            'a[href*="/user/profile.php?id="] span',
        ):
            node = soup.select_one(selector)
            if node:
                text = MoodleService._clean_text(node.get_text(" ", strip=True))
                if text:
                    name = text
                    break

        if not name:
            profile_node = soup.select_one('a[href*="/user/profile.php?id="]')
            if profile_node:
                name = MoodleService._clean_text(profile_node.get_text(" ", strip=True))

        email_link = soup.select_one('a[href^="mailto:"]')
        if email_link:
            email = email_link.get_text(strip=True) or email_link.get("href", "").replace("mailto:", "").strip()

        profile_node = soup.select_one('a[href*="/user/profile.php?id="]')
        if profile_node:
            profile_url = MoodleService._absolute_url(profile_node.get("href", ""))

        return {
            "username": username,
            "name": name or username,
            "email": (email or MoodleService._fallback_email_from_username(username)).lower(),
            "profile_url": profile_url,
        }

    @staticmethod
    async def authenticate_user(username: str, password: str) -> dict[str, str]:
        client, html, profile = await MoodleService.authenticate_user_with_session(username, password)
        try:
            return {
                "username": username,
                "name": str(profile["name"] or username),
                "email": str(profile["email"] or MoodleService._fallback_email_from_username(username)).lower(),
            }
        finally:
            await client.aclose()

    @staticmethod
    async def authenticate_user_with_session(
        username: str,
        password: str,
    ) -> tuple[httpx.AsyncClient, str, dict[str, str | None]]:
        client, html = await MoodleService._login_client_with_credentials(username, password)
        soup = BeautifulSoup(html, "html.parser")
        profile = MoodleService._extract_user_profile(soup, username)
        profile_url = profile.get("profile_url")

        if profile_url and (
            profile["email"] == MoodleService._fallback_email_from_username(username).lower()
            or profile["name"] == username
        ):
            profile_resp = await client.get(str(profile_url))
            if profile_resp.is_success:
                profile = MoodleService._extract_user_profile(
                    BeautifulSoup(profile_resp.text, "html.parser"),
                    username,
                )

        return client, html, profile

    @staticmethod
    def _extract_courses_from_soup(soup: BeautifulSoup) -> list[dict[str, Any]]:
        courses: list[dict[str, Any]] = []
        seen_ids: set[int] = set()

        for link in soup.select('a[href*="/course/view.php?id="]'):
            href = link.get("href", "")
            match = COURSE_ID_RE.search(href)
            if not match:
                continue

            course_id = int(match.group(1))
            if course_id in seen_ids:
                continue

            text_candidates = [
                MoodleService._clean_text(link.get_text(" ", strip=True)),
                MoodleService._clean_text(link.get("title", "")),
                MoodleService._clean_text(link.get("aria-label", "")),
            ]
            name = next((value for value in text_candidates if value), "")
            if not name:
                parent = link.find_parent(["div", "article", "li", "section"])
                if parent:
                    name = MoodleService._clean_text(parent.get_text(" ", strip=True))

            if not name or len(name) < 2:
                continue

            seen_ids.add(course_id)
            courses.append(
                {
                    "id": course_id,
                    "displayname": name,
                    "fullname": name,
                    "url": MoodleService._absolute_url(href),
                }
            )

        return courses

    @staticmethod
    async def _fetch_courses_with_client(
        client: httpx.AsyncClient,
        landing_html: str | None = None,
    ) -> list[dict[str, Any]]:
        collected: dict[int, dict[str, Any]] = {}
        pages: list[tuple[str, str | None]] = [
            ("landing", landing_html),
            ("/my/courses.php", None),
            ("/my/", None),
            ("/", None),
        ]

        for path, html in pages:
            if html is None and path != "landing":
                resp = await client.get(MoodleService._absolute_url(path))
                if not resp.is_success:
                    continue
                html = resp.text

            if not html:
                continue

            for course in MoodleService._extract_courses_from_soup(BeautifulSoup(html, "html.parser")):
                collected[course["id"]] = course

        return list(collected.values())

    @staticmethod
    async def fetch_courses(
        username: str | None = None,
        password: str | None = None,
    ) -> list[dict[str, Any]]:
        if username and password:
            client, html = await MoodleService._login_client_with_credentials(username, password)
            try:
                return await MoodleService._fetch_courses_with_client(client, landing_html=html)
            finally:
                await client.aclose()

        if settings.moodle_token and settings.moodle_token != "CHANGE_ME":
            params = {
                "wstoken": settings.moodle_token,
                "wsfunction": "core_course_get_courses",
                "moodlewsrestformat": "json",
            }
            async with MoodleService._build_client() as client:
                resp = await client.get(
                    MoodleService._absolute_url("/webservice/rest/server.php"),
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()
                if isinstance(data, dict) and data.get("exception"):
                    return []
                return data if isinstance(data, list) else []

        credentials = MoodleService._resolve_credentials()
        if not credentials:
            return []

        client, html = await MoodleService._login_client_with_credentials(*credentials)
        try:
            return await MoodleService._fetch_courses_with_client(client, landing_html=html)
        finally:
            await client.aclose()

    @staticmethod
    def _extract_participants_from_soup(
        soup: BeautifulSoup,
        moodle_course_id: str,
    ) -> list[dict[str, str]]:
        users: list[dict[str, str]] = []
        seen_keys: set[str] = set()

        for row in soup.select("table tbody tr"):
            cells = row.select("td")
            if not cells:
                continue

            fullname = ""
            email = ""
            profile_link = row.select_one('a[href*="/user/view.php?id="], a[href*="/user/profile.php?id="]')
            if profile_link:
                fullname = MoodleService._clean_text(profile_link.get_text(" ", strip=True))
            if not fullname:
                fullname = MoodleService._clean_text(cells[0].get_text(" ", strip=True))

            mailto = row.select_one('a[href^="mailto:"]')
            if mailto:
                email = mailto.get_text(strip=True) or mailto.get("href", "").replace("mailto:", "").strip()

            if not email:
                for cell in cells:
                    match = EMAIL_RE.search(cell.get_text(" ", strip=True))
                    if match:
                        email = match.group(0)
                        break

            if not fullname:
                continue

            email = (email or MoodleService._fallback_email_from_name(moodle_course_id, fullname)).lower()
            key = f"{fullname.lower()}::{email}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            users.append({"fullname": fullname, "email": email})

        return users

    @staticmethod
    async def _fetch_enrollments_with_client(
        client: httpx.AsyncClient,
        moodle_course_id: str,
    ) -> list[dict[str, str]]:
        for path in (
            f"/user/index.php?id={moodle_course_id}&perpage=5000",
            f"/user/index.php?id={moodle_course_id}",
        ):
            resp = await client.get(MoodleService._absolute_url(path))
            if not resp.is_success:
                continue

            rows = MoodleService._extract_participants_from_soup(
                BeautifulSoup(resp.text, "html.parser"),
                moodle_course_id,
            )
            if rows:
                return rows

        return []

    @staticmethod
    async def fetch_enrollments(
        moodle_course_id: str,
        username: str | None = None,
        password: str | None = None,
    ) -> list[dict[str, str]]:
        if username and password:
            client, _ = await MoodleService._login_client_with_credentials(username, password)
            try:
                return await MoodleService._fetch_enrollments_with_client(client, moodle_course_id)
            finally:
                await client.aclose()

        if settings.moodle_token and settings.moodle_token != "CHANGE_ME":
            params = {
                "wstoken": settings.moodle_token,
                "wsfunction": "core_enrol_get_enrolled_users",
                "moodlewsrestformat": "json",
                "courseid": moodle_course_id,
            }
            async with MoodleService._build_client() as client:
                resp = await client.get(
                    MoodleService._absolute_url("/webservice/rest/server.php"),
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()
                return data if isinstance(data, list) else []

        credentials = MoodleService._resolve_credentials()
        if not credentials:
            return []

        client, _ = await MoodleService._login_client_with_credentials(*credentials)
        try:
            return await MoodleService._fetch_enrollments_with_client(client, moodle_course_id)
        finally:
            await client.aclose()

    @staticmethod
    def _parse_datetime_from_text(text: str) -> datetime | None:
        normalized = text.replace(",", " ")
        match = re.search(r"(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}(?:\s+\d{1,2}:\d{2})?)", normalized)
        if not match:
            return None

        value = match.group(1).replace("-", ".").replace("/", ".")
        for pattern in DATETIME_PATTERNS:
            try:
                parsed = datetime.strptime(value, pattern)
                return parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        return None

    @staticmethod
    def _extract_assignment_items(
        soup: BeautifulSoup,
        course_id: int,
        course_name: str,
    ) -> list[dict[str, Any]]:
        assignments: list[dict[str, Any]] = []
        seen_ids: set[int] = set()

        for link in soup.select('a[href*="/mod/assign/view.php?id="]'):
            href = link.get("href", "")
            match = ASSIGN_ID_RE.search(href)
            if not match:
                continue

            assignment_id = int(match.group(1))
            if assignment_id in seen_ids:
                continue

            title = MoodleService._clean_text(link.get_text(" ", strip=True))
            if not title or len(title) < 2 or title.lower() in {"просмотр", "view"}:
                continue

            container = link.find_parent(["tr", "li", "article", "div"])
            container_text = (
                MoodleService._clean_text(container.get_text(" ", strip=True))
                if container
                else title
            )
            description = container_text.replace(title, "", 1).strip(" -|") or f"Moodle assignment in {course_name}"
            created_at = MoodleService._parse_datetime_from_text(container_text) or datetime.now(timezone.utc)

            seen_ids.add(assignment_id)
            assignments.append(
                {
                    "id": assignment_id,
                    "course_id": course_id,
                    "course_name": course_name,
                    "title": title,
                    "description": description,
                    "file_url": MoodleService._absolute_url(href),
                    "created_at": created_at,
                }
            )

        return assignments

    @staticmethod
    async def _fetch_assignments_with_client(
        client: httpx.AsyncClient,
        courses: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        items: dict[int, dict[str, Any]] = {}

        for course in courses[:40]:
            course_id = int(course["id"])
            course_name = str(course.get("displayname") or course.get("fullname") or f"Course #{course_id}")

            for path in (
                f"/mod/assign/index.php?id={course_id}",
                f"/course/view.php?id={course_id}",
            ):
                resp = await client.get(MoodleService._absolute_url(path))
                if not resp.is_success:
                    continue

                parsed = MoodleService._extract_assignment_items(
                    BeautifulSoup(resp.text, "html.parser"),
                    course_id,
                    course_name,
                )
                for item in parsed:
                    items[item["id"]] = item
                if parsed:
                    break

        if items:
            return sorted(items.values(), key=lambda item: item["created_at"], reverse=True)

        resp = await client.get(MoodleService._absolute_url("/calendar/view.php?view=upcoming"))
        if resp.is_success:
            calendar_soup = BeautifulSoup(resp.text, "html.parser")
            for course in courses:
                course_id = int(course["id"])
                course_name = str(course.get("displayname") or course.get("fullname") or f"Course #{course_id}")
                for item in MoodleService._extract_assignment_items(calendar_soup, course_id, course_name):
                    items[item["id"]] = item

        return sorted(items.values(), key=lambda item: item["created_at"], reverse=True)

    @staticmethod
    def _extract_attendance_status(text: str) -> str | None:
        lowered = text.lower()
        if any(token in lowered for token in ("present", "присутств", "посещ")):
            return "present"
        if any(token in lowered for token in ("late", "опозд")):
            return "late"
        if any(token in lowered for token in ("absent", "отсутств", "не был")):
            return "absent"
        return None

    @staticmethod
    def _extract_attendance_rows(
        soup: BeautifulSoup,
        course_id: int,
        course_name: str,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        seen_keys: set[str] = set()

        for row in soup.select("table tbody tr"):
            text = MoodleService._clean_text(row.get_text(" ", strip=True))
            if not text:
                continue

            status = MoodleService._extract_attendance_status(text)
            parsed_datetime = MoodleService._parse_datetime_from_text(text)
            if not status or not parsed_datetime:
                continue

            row_date = parsed_datetime.date()
            key = f"{course_id}:{row_date.isoformat()}:{status}"
            if key in seen_keys:
                continue
            seen_keys.add(key)

            rows.append(
                {
                    "id": MoodleService._synthetic_id(key),
                    "course_id": course_id,
                    "course_name": course_name,
                    "date": row_date,
                    "status": status,
                }
            )

        return rows

    @staticmethod
    async def _fetch_attendance_with_client(
        client: httpx.AsyncClient,
        courses: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []

        for course in courses[:40]:
            course_id = int(course["id"])
            course_name = str(course.get("displayname") or course.get("fullname") or f"Course #{course_id}")
            resp = await client.get(MoodleService._absolute_url(f"/mod/attendance/index.php?id={course_id}"))
            if not resp.is_success:
                continue

            records.extend(
                MoodleService._extract_attendance_rows(
                    BeautifulSoup(resp.text, "html.parser"),
                    course_id,
                    course_name,
                )
            )

        return sorted(records, key=lambda item: item["date"], reverse=True)

    @staticmethod
    def _extract_notifications_from_soup(soup: BeautifulSoup) -> list[dict[str, Any]]:
        notifications: list[dict[str, Any]] = []
        seen_messages: set[str] = set()

        for selector in ('[data-region="notification"]', '[data-region="event-item"]', ".event-list-item", ".list-group-item"):
            for node in soup.select(selector):
                text = MoodleService._clean_text(node.get_text(" ", strip=True))
                if not text or len(text) < 8 or text in seen_messages:
                    continue
                seen_messages.add(text)
                notifications.append(
                    {
                        "id": MoodleService._synthetic_id(text),
                        "message": text,
                        "created_at": MoodleService._parse_datetime_from_text(text) or datetime.now(timezone.utc),
                    }
                )
            if notifications:
                break

        return notifications

    @staticmethod
    async def _fetch_notifications_with_client(
        client: httpx.AsyncClient,
        homework: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        notifications: dict[int, dict[str, Any]] = {}

        for path in ("/message/output/popup/notifications.php", "/calendar/view.php?view=upcoming", "/my/"):
            resp = await client.get(MoodleService._absolute_url(path))
            if not resp.is_success:
                continue

            for item in MoodleService._extract_notifications_from_soup(BeautifulSoup(resp.text, "html.parser")):
                notifications[item["id"]] = item
            if notifications:
                break

        if not notifications:
            for item in homework[:10]:
                message = f"Новое задание Moodle: {item['title']}"
                synthetic_id = MoodleService._synthetic_id(message)
                notifications[synthetic_id] = {
                    "id": synthetic_id,
                    "message": message,
                    "created_at": item["created_at"],
                }

        return sorted(notifications.values(), key=lambda item: item["created_at"], reverse=True)

    @staticmethod
    async def _build_live_student_snapshot(user_id: int) -> MoodleStudentSnapshot:
        credentials = MoodleService._get_live_credentials(user_id)
        if not credentials:
            raise RuntimeError("Для этого пользователя нет активной Moodle-сессии")

        client, landing_html = await MoodleService._login_client_with_credentials(*credentials)
        try:
            return await MoodleService._capture_live_student_snapshot(
                user_id,
                credentials[0],
                client,
                landing_html,
            )
        finally:
            await client.aclose()

    @staticmethod
    async def _capture_live_student_snapshot(
        user_id: int,
        username: str,
        client: httpx.AsyncClient,
        landing_html: str,
    ) -> MoodleStudentSnapshot:
        soup = BeautifulSoup(landing_html, "html.parser")
        profile = MoodleService._extract_user_profile(soup, username)
        courses = await MoodleService._fetch_courses_with_client(client, landing_html=landing_html)
        homework = await MoodleService._fetch_assignments_with_client(client, courses)
        attendance = await MoodleService._fetch_attendance_with_client(client, courses)
        notifications = await MoodleService._fetch_notifications_with_client(client, homework)

        snapshot = MoodleStudentSnapshot(
            captured_at=datetime.now(timezone.utc),
            profile=profile,
            courses=courses,
            homework=homework,
            attendance=attendance,
            notifications=notifications,
            source="live",
        )
        MoodleService._student_snapshots[user_id] = snapshot
        MoodleService._persist_snapshot_cache(user_id, snapshot)
        return snapshot

    @staticmethod
    async def warm_live_student_snapshot(
        user_id: int,
        username: str,
        client: httpx.AsyncClient,
        landing_html: str,
    ) -> MoodleStudentSnapshot:
        async with MoodleService._get_snapshot_lock(user_id):
            snapshot = MoodleService._student_snapshots.get(user_id)
            if MoodleService._is_fresh_snapshot(snapshot):
                return snapshot

            return await MoodleService._capture_live_student_snapshot(
                user_id,
                username,
                client,
                landing_html,
            )

    @staticmethod
    async def get_live_student_snapshot(user_id: int, force: bool = False) -> MoodleStudentSnapshot:
        snapshot = MoodleService._student_snapshots.get(user_id)
        if snapshot and not force and MoodleService._is_fresh_snapshot(snapshot):
            return snapshot

        async with MoodleService._get_snapshot_lock(user_id):
            snapshot = MoodleService._student_snapshots.get(user_id)
            if snapshot and not force and MoodleService._is_fresh_snapshot(snapshot):
                return snapshot

            return await MoodleService._build_live_student_snapshot(user_id)

    @staticmethod
    async def get_student_snapshot(user_id: int, force: bool = False) -> MoodleStudentSnapshot:
        live_snapshot = MoodleService._student_snapshots.get(user_id)
        cached_snapshot = MoodleService._load_cached_snapshot(user_id)

        if not force:
            if MoodleService._is_fresh_snapshot(live_snapshot):
                return live_snapshot
            if cached_snapshot:
                return cached_snapshot

        if MoodleService.has_live_credentials(user_id):
            try:
                return await asyncio.wait_for(
                    MoodleService.get_live_student_snapshot(user_id, force=force),
                    timeout=MoodleService._live_snapshot_timeout_seconds,
                )
            except asyncio.TimeoutError as exc:
                if cached_snapshot:
                    return cached_snapshot
                if live_snapshot:
                    return live_snapshot
                raise RuntimeError("Moodle отвечает слишком долго. Попробуйте обновить данные ещё раз.") from exc
            except RuntimeError:
                if cached_snapshot:
                    return cached_snapshot
                if live_snapshot:
                    return live_snapshot
                raise

        if cached_snapshot:
            return cached_snapshot

        if force:
            raise RuntimeError("Для обновления в реальном времени заново войдите через Moodle в веб-приложении")
        raise RuntimeError("Нет сохранённого снимка Moodle. Сначала войдите через Moodle")

    @staticmethod
    async def fetch_live_student_courses(user_id: int) -> list[dict[str, Any]]:
        snapshot = await MoodleService.get_live_student_snapshot(user_id)
        return snapshot.courses

    @staticmethod
    async def fetch_live_student_homework(user_id: int) -> list[dict[str, Any]]:
        snapshot = await MoodleService.get_live_student_snapshot(user_id)
        return snapshot.homework

    @staticmethod
    async def fetch_live_student_attendance(user_id: int) -> list[dict[str, Any]]:
        snapshot = await MoodleService.get_live_student_snapshot(user_id)
        return snapshot.attendance

    @staticmethod
    async def fetch_live_student_notifications(user_id: int) -> list[dict[str, Any]]:
        snapshot = await MoodleService.get_live_student_snapshot(user_id)
        return snapshot.notifications

    @staticmethod
    async def fetch_live_student_profile(user_id: int) -> dict[str, Any]:
        snapshot = await MoodleService.get_live_student_snapshot(user_id)
        return snapshot.profile

    @staticmethod
    def _sync_course_enrollments(
        db: Session,
        course: Course,
        participants: list[dict[str, str]],
        teacher_user_id: int,
    ) -> None:
        teacher = db.query(User).filter(User.id == teacher_user_id).first()
        teacher_email = teacher.email.lower() if teacher else ""
        active_user_ids: set[int] = set()

        for participant in participants:
            fullname = MoodleService._clean_text(participant.get("fullname", ""))
            email = (participant.get("email") or "").strip().lower()
            if not fullname:
                continue

            if not email:
                email = MoodleService._fallback_email_from_name(course.moodle_id or course.id, fullname)
            if email == teacher_email:
                continue

            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(
                    name=fullname,
                    email=email,
                    password_hash=hash_password(secrets.token_urlsafe(24)),
                    role=UserRole.student,
                )
                db.add(user)
                db.flush()
            else:
                user.name = fullname or user.name
                if user.role not in (UserRole.admin, UserRole.teacher):
                    user.role = UserRole.student

            active_user_ids.add(user.id)
            enrollment = (
                db.query(CourseEnrollment)
                .filter(CourseEnrollment.course_id == course.id, CourseEnrollment.user_id == user.id)
                .first()
            )
            if not enrollment:
                db.add(CourseEnrollment(course_id=course.id, user_id=user.id, source="moodle"))

        stale_enrollments = (
            db.query(CourseEnrollment)
            .filter(CourseEnrollment.course_id == course.id, CourseEnrollment.source == "moodle")
            .all()
        )
        for enrollment in stale_enrollments:
            if enrollment.user_id not in active_user_ids:
                db.delete(enrollment)

    @staticmethod
    async def sync_courses(
        db: Session,
        default_teacher_id: int | None = None,
        username: str | None = None,
        password: str | None = None,
        sync_enrollments: bool = False,
    ) -> int:
        courses = await MoodleService.fetch_courses(username=username, password=password)
        synced = 0

        for item in courses:
            moodle_id = str(item.get("id"))
            name = item.get("displayname") or item.get("fullname") or "Курс Moodle без названия"
            existing = db.query(Course).filter(Course.moodle_id == moodle_id).first()

            if existing:
                existing.name = name
                if default_teacher_id:
                    existing.teacher_id = default_teacher_id
                course = existing
            elif default_teacher_id:
                course = Course(name=name, teacher_id=default_teacher_id, moodle_id=moodle_id)
                db.add(course)
                db.flush()
            else:
                synced += 1
                continue

            if sync_enrollments and default_teacher_id:
                participants = await MoodleService.fetch_enrollments(
                    moodle_id,
                    username=username,
                    password=password,
                )
                MoodleService._sync_course_enrollments(db, course, participants, default_teacher_id)

            synced += 1

        db.commit()
        return synced
