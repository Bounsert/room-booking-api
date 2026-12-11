import logging
from datetime import UTC, datetime, timedelta

from psycopg.errors import ExclusionViolation, ForeignKeyViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.db.pagination import paginate
from app.models.booking import Booking, BookingStatus
from app.models.room import Room
from app.models.user import Role, User
from app.schemas.booking import BookingCreate
from app.services.intervals import ensure_aware, validate_interval

logger = logging.getLogger(__name__)

MAX_DURATION = timedelta(hours=8)


def create_booking(db: Session, user_id: int, data: BookingCreate) -> Booking:
    validate_interval(data.start_time, data.end_time)
    if data.start_time <= datetime.now(UTC):
        raise BusinessValidationError("Cannot book a time in the past")
    if data.end_time - data.start_time > MAX_DURATION:
        raise BusinessValidationError("A booking cannot be longer than 8 hours")
    if db.get(Room, data.room_id) is None:
        raise NotFoundError("Room not found")

    booking = Booking(
        room_id=data.room_id,
        user_id=user_id,
        start_time=data.start_time,
        end_time=data.end_time,
    )
    db.add(booking)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, ExclusionViolation):
            raise ConflictError("The room is already booked for this time interval") from exc
        if isinstance(exc.orig, ForeignKeyViolation):
            raise NotFoundError("Room not found") from exc
        raise
    logger.info(
        "booking created",
        extra={"booking_id": booking.id, "room_id": booking.room_id, "user_id": user_id},
    )
    return booking


def get_booking(db: Session, user: User, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None or (user.role != Role.ADMIN and booking.user_id != user.id):
        raise NotFoundError("Booking not found")
    return booking


def list_bookings(
    db: Session,
    user: User,
    *,
    limit: int,
    offset: int,
    room_id: int | None = None,
    status: BookingStatus | None = None,
    starts_after: datetime | None = None,
    starts_before: datetime | None = None,
) -> tuple[list[Booking], int]:
    stmt = select(Booking)
    if user.role != Role.ADMIN:
        stmt = stmt.where(Booking.user_id == user.id)
    if room_id is not None:
        stmt = stmt.where(Booking.room_id == room_id)
    if status is not None:
        stmt = stmt.where(Booking.status == status.value)
    if starts_after is not None:
        stmt = stmt.where(Booking.start_time >= ensure_aware(starts_after))
    if starts_before is not None:
        stmt = stmt.where(Booking.start_time < ensure_aware(starts_before))
    stmt = stmt.order_by(Booking.start_time.desc(), Booking.id.desc())
    return paginate(db, stmt, limit, offset)


def cancel_booking(db: Session, user: User, booking_id: int) -> Booking:
    booking = get_booking(db, user, booking_id)
    if booking.status == BookingStatus.CANCELLED:
        raise ConflictError("Booking is already cancelled")
    if booking.end_time <= datetime.now(UTC):
        raise ConflictError("A finished booking cannot be cancelled")
    booking.status = BookingStatus.CANCELLED.value
    db.commit()
    logger.info("booking cancelled", extra={"booking_id": booking.id, "user_id": user.id})
    return booking
