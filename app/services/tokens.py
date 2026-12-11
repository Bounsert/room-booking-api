import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token
from app.models.refresh_token import RefreshToken
from app.schemas.user import Token

logger = logging.getLogger(__name__)


def _hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _invalid() -> UnauthorizedError:
    return UnauthorizedError("Invalid refresh token", headers={"WWW-Authenticate": "Bearer"})


def _add_refresh_token(db: Session, user_id: int, family_id: uuid.UUID) -> str:
    raw_token = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=_hash(raw_token),
            family_id=family_id,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    return raw_token


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def create_token_pair(db: Session, user_id: int) -> Token:
    refresh_token = _add_refresh_token(db, user_id, uuid.uuid4())
    db.commit()
    return Token(access_token=create_access_token(user_id), refresh_token=refresh_token)


def rotate_refresh_token(db: Session, raw_token: str) -> Token:
    now = datetime.now(UTC)
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _hash(raw_token)))
    if token is None or token.expires_at <= now:
        raise _invalid()

    user_id, family_id = token.user_id, token.family_id
    claimed = db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == token.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
        .returning(RefreshToken.id)
    ).first()
    if claimed is None:
        _revoke_family(db, family_id)
        logger.warning(
            "refresh token reuse detected", extra={"user_id": user_id, "family_id": str(family_id)}
        )
        raise _invalid()

    new_refresh_token = _add_refresh_token(db, user_id, family_id)
    db.commit()
    return Token(access_token=create_access_token(user_id), refresh_token=new_refresh_token)


def revoke_refresh_token(db: Session, raw_token: str) -> None:
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _hash(raw_token)))
    if token is not None:
        _revoke_family(db, token.family_id)
