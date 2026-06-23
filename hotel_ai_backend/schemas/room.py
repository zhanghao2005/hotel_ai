from uuid import UUID

from pydantic import BaseModel


class RoomTypeOut(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    base_price: float
    max_occupancy: int
    bed_type: str | None = None
    amenities: dict | None = None

    model_config = {"from_attributes": True}


class RoomOut(BaseModel):
    id: UUID
    room_number: str
    room_type_id: UUID
    floor: int | None = None
    status: str
    version: int

    model_config = {"from_attributes": True}
