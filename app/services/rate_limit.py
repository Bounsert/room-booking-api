import logging
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.exceptions import TooManyRequestsError
from app.models.rate_limit import RateLimit

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC)


def hit(db: Session, key: str, *, limit: int, window_seconds: int) -> None:
    now = _now()
    window = int(now.timestamp()) // window_seconds * window_seconds
    window_start = datetime.fromtimestamp(window, UTC)

    count = db.execute(
        insert(RateLimit)
        .values(key=key, window_start=window_start, count=1)
        .on_conflict_do_update(
            index_elements=[RateLimit.key, RateLimit.window_start],
            set_={"count": RateLimit.count + 1},
        )
        .returning(RateLimit.count)
    ).scalar_one()

    if random.random() < 0.01:
        db.execute(
            delete(RateLimit).where(RateLimit.window_start < window_start - timedelta(days=1))
        )
    db.commit()

    if count > limit:
        logger.warning("rate limit exceeded", extra={"limit_key": key})
        retry_after = max(window + window_seconds - int(now.timestamp()), 1)
        raise TooManyRequestsError(
            "Too many requests, try again later", headers={"Retry-After": str(retry_after)}
        )
