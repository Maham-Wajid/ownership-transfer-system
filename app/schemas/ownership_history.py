from pydantic import BaseModel, condecimal
from uuid import UUID
from datetime import datetime, date
from typing import Optional

class OwnershipHistoryBase(BaseModel):
    unit_id: UUID
    owner_id: UUID
    ownership_percentage: condecimal(gt=0, le=100)
    start_date: date
    end_date: Optional[date]

class OwnershipHistoryCreate(OwnershipHistoryBase):
    pass

class OwnershipHistoryResponse(OwnershipHistoryBase):
    history_id: UUID
    created_at: datetime
    deleted_at: Optional[datetime]

    class Config:
        from_attributes = True
