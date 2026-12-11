from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, PaginationParams, get_current_user, require_admin
from app.schemas.common import Page
from app.schemas.room import RoomCreate, RoomRead, RoomUpdate
from app.services import rooms as rooms_service

router = APIRouter(prefix="/rooms", tags=["rooms"], dependencies=[Depends(get_current_user)])
admin_only = [Depends(require_admin)]


@router.get("", response_model=Page[RoomRead])
def list_rooms(
    db: DbSession,
    pagination: PaginationParams,
    min_capacity: Annotated[int | None, Query(ge=1)] = None,
    equipment: Annotated[list[str] | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
):
    items, total = rooms_service.list_rooms(
        db,
        limit=pagination.limit,
        offset=pagination.offset,
        min_capacity=min_capacity,
        equipment=equipment,
        q=q,
    )
    return Page[RoomRead](
        items=[RoomRead.model_validate(i) for i in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/available", response_model=Page[RoomRead])
def available_rooms(
    db: DbSession,
    pagination: PaginationParams,
    start: datetime,
    end: datetime,
    min_capacity: Annotated[int | None, Query(ge=1)] = None,
):
    items, total = rooms_service.find_available_rooms(
        db,
        start=start,
        end=end,
        limit=pagination.limit,
        offset=pagination.offset,
        min_capacity=min_capacity,
    )
    return Page[RoomRead](
        items=[RoomRead.model_validate(i) for i in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/{room_id}", response_model=RoomRead)
def get_room(room_id: int, db: DbSession):
    return rooms_service.get_room(db, room_id)


@router.post("", response_model=RoomRead, status_code=201, dependencies=admin_only)
def create_room(data: RoomCreate, db: DbSession):
    return rooms_service.create_room(db, data)


@router.patch("/{room_id}", response_model=RoomRead, dependencies=admin_only)
def update_room(room_id: int, data: RoomUpdate, db: DbSession):
    return rooms_service.update_room(db, room_id, data)


@router.delete("/{room_id}", status_code=204, dependencies=admin_only)
def delete_room(room_id: int, db: DbSession) -> None:
    rooms_service.delete_room(db, room_id)
