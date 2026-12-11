from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession, PaginationParams
from app.models.booking import BookingStatus
from app.schemas.booking import BookingCreate, BookingRead
from app.schemas.common import Page
from app.services import bookings as bookings_service

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingRead, status_code=201)
def create_booking(data: BookingCreate, db: DbSession, user: CurrentUser):
    return bookings_service.create_booking(db, user.id, data)


@router.get("", response_model=Page[BookingRead])
def list_bookings(
    db: DbSession,
    user: CurrentUser,
    pagination: PaginationParams,
    room_id: Annotated[int | None, Query()] = None,
    status: Annotated[BookingStatus | None, Query()] = None,
    starts_after: Annotated[datetime | None, Query()] = None,
    starts_before: Annotated[datetime | None, Query()] = None,
):
    items, total = bookings_service.list_bookings(
        db,
        user,
        limit=pagination.limit,
        offset=pagination.offset,
        room_id=room_id,
        status=status,
        starts_after=starts_after,
        starts_before=starts_before,
    )
    return Page[BookingRead](
        items=[BookingRead.model_validate(i) for i in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/{booking_id}", response_model=BookingRead)
def get_booking(booking_id: int, db: DbSession, user: CurrentUser):
    return bookings_service.get_booking(db, user, booking_id)


@router.post("/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(booking_id: int, db: DbSession, user: CurrentUser):
    return bookings_service.cancel_booking(db, user, booking_id)
