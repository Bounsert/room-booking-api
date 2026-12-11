from datetime import datetime

from app.core.exceptions import BusinessValidationError


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise BusinessValidationError(
            "Datetimes must include a timezone offset, e.g. 2026-12-10T09:00:00Z"
        )
    return value


def validate_interval(start: datetime, end: datetime) -> None:
    ensure_aware(start)
    ensure_aware(end)
    if end <= start:
        raise BusinessValidationError("end must be later than start")
