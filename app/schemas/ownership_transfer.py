from pydantic import BaseModel, condecimal
from uuid import UUID
from datetime import datetime, date
from typing import Optional

class OwnershipTransferBase(BaseModel):
    unit_id: UUID
    transfer_type: str
    transfer_date: date
    purchase_price: Optional[condecimal(gt=0)]
    legal_reason: Optional[str]

class OwnershipTransferCreate(OwnershipTransferBase):
    pass

class OwnershipTransferResponse(OwnershipTransferBase):
    transfer_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True
