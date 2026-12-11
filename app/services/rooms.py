from datetime import datetime

from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.db.pagination import paginate
from app.models.booking import Booking, BookingStatus
from app.models.room import Room
from app.schemas.room import RoomCreate, RoomUpdate
from app.services.intervals import validate_interval


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, UniqueViolation):
            raise ConflictError("A room with this name already exists") from exc
        if isinstance(exc.orig, ForeignKeyViolation):
            raise ConflictError("Room has bookings and cannot be deleted") from exc
        raise


def get_room(db: Session, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise NotFoundError("Room not found")
    return room


def list_rooms(
    db: Session,
    *,
    limit: int,
    offset: int,
    min_capacity: int | None = None,
    equipment: list[str] | None = None,
    q: str | None = None,
) -> tuple[list[Room], int]:
    stmt = select(Room)
    if min_capacity is not None:
        stmt = stmt.where(Room.capacity >= min_capacity)
    if equipment:
        stmt = stmt.where(Room.equipment.contains([e.strip().lower() for e in equipment]))
    if q:
        stmt = stmt.where(Room.name.icontains(q, autoescape=True))
    return paginate(db, stmt.order_by(Room.name, Room.id), limit, offset)


def find_available_rooms(
    db: Session,
    *,
    start: datetime,
    end: datetime,
    limit: int,
    offset: int,
    min_capacity: int | None = None,
) -> tuple[list[Room], int]:
    validate_interval(start, end)
    overlapping = (
        select(Booking.id)
        .where(
            Booking.room_id == Room.id,
            Booking.status == BookingStatus.ACTIVE.value,
            Booking.start_time < end,
            Booking.end_time > start,
        )
        .exists()
    )
    stmt = select(Room).where(~overlapping)
    if min_capacity is not None:
        stmt = stmt.where(Room.capacity >= min_capacity)
    return paginate(db, stmt.order_by(Room.capacity, Room.name), limit, offset)


def create_room(db: Session, data: RoomCreate) -> Room:
    room = Room(**data.model_dump())
    db.add(room)
    _commit(db)
    return room


def update_room(db: Session, room_id: int, data: RoomUpdate) -> Room:
    room = get_room(db, room_id)
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(room, field, value)
    _commit(db)
    return room


def delete_room(db: Session, room_id: int) -> None:
    room = get_room(db, room_id)
    db.delete(room)
    _commit(db)
