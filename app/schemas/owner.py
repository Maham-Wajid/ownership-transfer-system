from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal

class OwnerBase(BaseModel):
    full_name: str
    emirates_id: Optional[str] = Field(
        default=None,
        pattern=r'^784-\d{4}-\d{7}-\d{1}$'
    )
    phone: Optional[str]
    owner_type: Literal["individual", "corporate"]
    company_name: Optional[str]
    trade_license_number: Optional[str]

class OwnerCreate(OwnerBase):
    pass

class OwnerResponse(OwnerBase):
    owner_id: UUID
    created_at: datetime
    deleted_at: Optional[datetime]

    class Config:
        from_attributes = True  # Pydantic v2 equivalent of orm_mode
