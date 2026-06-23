from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class GuestCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    phone: str = Field(..., min_length=6, max_length=20, pattern=r"^\d+$")
    email: str | None = Field(None, max_length=100)
    id_number: str | None = Field(None, min_length=15, max_length=18)
    gender: str | None = Field(None, max_length=10)


class GuestOut(BaseModel):
    id: UUID
    name: str
    phone: str
    email: str | None = None
    id_number: str | None = None
    gender: str | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
