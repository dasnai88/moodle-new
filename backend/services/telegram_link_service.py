from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from models.telegram_link_code import TelegramLinkCode


class TelegramLinkService:
    ttl_seconds = 600

    @classmethod
    def create_code(cls, db: Session, user_id: int) -> tuple[str, int]:
        cls._cleanup(db)
        (
            db.query(TelegramLinkCode)
            .filter(TelegramLinkCode.user_id == user_id, TelegramLinkCode.used_at.is_(None))
            .delete(synchronize_session=False)
        )

        code = cls._generate_unique_code(db)
        entry = TelegramLinkCode(
            code=code,
            user_id=user_id,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=cls.ttl_seconds),
        )
        db.add(entry)
        db.commit()
        return code, cls.ttl_seconds

    @classmethod
    def consume_code(cls, db: Session, code: str) -> int | None:
        cls._cleanup(db)
        entry = (
            db.query(TelegramLinkCode)
            .filter(TelegramLinkCode.code == code.upper(), TelegramLinkCode.used_at.is_(None))
            .first()
        )
        if not entry:
            return None
        now = datetime.now(timezone.utc)
        expires_at = entry.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now:
            db.delete(entry)
            db.commit()
            return None
        entry.used_at = now
        user_id = entry.user_id
        db.commit()
        return user_id

    @classmethod
    def _cleanup(cls, db: Session) -> None:
        now = datetime.now(timezone.utc)
        (
            db.query(TelegramLinkCode)
            .filter(TelegramLinkCode.expires_at < now)
            .delete(synchronize_session=False)
        )
        db.commit()

    @classmethod
    def _generate_unique_code(cls, db: Session) -> str:
        while True:
            code = secrets.token_hex(3).upper()
            exists = db.query(TelegramLinkCode.id).filter(TelegramLinkCode.code == code).first()
            if not exists:
                return code
