from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

class UnitBase(BaseModel):
    unique_key: str
    building_name: str
    unit_number: str

class UnitCreate(UnitBase):
    pass

class UnitResponse(UnitBase):
    unit_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True
