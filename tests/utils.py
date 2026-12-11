from datetime import UTC, datetime, timedelta

PASSWORD = "correct-horse-battery"


def slot(start_hour: int, hours: int = 1) -> tuple[datetime, datetime]:
    base = (datetime.now(UTC) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
    start = base + timedelta(hours=start_hour)
    return start, start + timedelta(hours=hours)


def slot_body(room_id: int, start_hour: int, hours: int = 1) -> dict:
    start, end = slot(start_hour, hours)
    return {"room_id": room_id, "start_time": start.isoformat(), "end_time": end.isoformat()}
