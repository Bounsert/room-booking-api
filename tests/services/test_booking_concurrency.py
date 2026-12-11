from concurrent.futures import ThreadPoolExecutor

from app.core.exceptions import ConflictError
from app.db.session import SessionLocal
from app.schemas.booking import BookingCreate
from app.services.bookings import create_booking
from tests.utils import slot


def test_concurrent_bookings_exactly_one_wins(user, room):
    start, end = slot(10, 2)
    data = BookingCreate(room_id=room["id"], start_time=start, end_time=end)

    def attempt(_: int) -> bool:
        with SessionLocal() as db:
            try:
                create_booking(db, user["id"], data)
                return True
            except ConflictError:
                return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))

    assert results.count(True) == 1
    assert results.count(False) == 7
