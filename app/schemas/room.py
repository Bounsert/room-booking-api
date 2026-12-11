from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_name(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("name must not be blank")
    return value


def _clean_equipment(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    cleaned = {item.strip().lower() for item in value if item.strip()}
    if any(len(item) > 50 for item in cleaned):
        raise ValueError("each equipment item must be at most 50 characters")
    return sorted(cleaned)


class RoomCreate(BaseModel):
    name: str = Field(max_length=100)
    capacity: int = Field(gt=0, le=1000)
    equipment: list[str] = Field(default_factory=list, max_length=20)

    _name = field_validator("name")(_clean_name)
    _equipment = field_validator("equipment")(_clean_equipment)


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    capacity: int | None = Field(default=None, gt=0, le=1000)
    equipment: list[str] | None = Field(default=None, max_length=20)

    _name = field_validator("name")(_clean_name)
    _equipment = field_validator("equipment")(_clean_equipment)


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int
    equipment: list[str]
    created_at: datetime
