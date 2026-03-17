import os

import httpx


class BackendClientError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BackendClient:
    def __init__(self) -> None:
        self.base_url = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
        self.timeout = httpx.Timeout(8.0, connect=3.0)

    async def _request(self, method: str, path: str, **kwargs):
        try:
            async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
                response = await client.request(method, f"{self.base_url}{path}", **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            raise BackendClientError("Backend отвечает слишком долго. Попробуйте ещё раз через несколько секунд.") from exc
        except httpx.HTTPStatusError as exc:
            detail = None
            text_preview = None
            try:
                data = exc.response.json()
                if isinstance(data, dict):
                    detail = data.get("detail")
            except ValueError:
                text_preview = (exc.response.text or "").strip()
            status = exc.response.status_code
            if detail:
                message = str(detail)
            elif text_preview:
                message = f"Backend {status}: {text_preview[:160]}"
            else:
                message = f"Backend {status} по адресу {self.base_url} вернул ошибку"
            raise BackendClientError(message) from exc
        except httpx.RequestError as exc:
            raise BackendClientError(
                f"Не удалось подключиться к backend по адресу {self.base_url}. Проверьте, что API запущен."
            ) from exc

    async def list_student_courses(self, telegram_id: int):
        return await self._request("GET", f"/bot/student/courses/{telegram_id}")

    async def list_student_homework(self, telegram_id: int):
        return await self._request("GET", f"/bot/student/homework/{telegram_id}")

    async def get_student_stats(self, telegram_id: int):
        return await self._request("GET", f"/bot/student/stats/{telegram_id}")

    async def get_student_attendance(self, telegram_id: int):
        return await self._request("GET", f"/bot/student/attendance/{telegram_id}")

    async def get_student_notifications(self, telegram_id: int):
        return await self._request("GET", f"/bot/student/notifications/{telegram_id}")

    async def refresh_student_snapshot(self, telegram_id: int):
        return await self._request("POST", f"/bot/student/refresh/{telegram_id}")

    async def link_telegram(self, code: str, telegram_id: int):
        return await self._request(
            "POST",
            "/auth/telegram/link",
            json={"code": code, "telegram_id": str(telegram_id)},
        )
