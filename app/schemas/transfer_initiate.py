from pydantic import BaseModel, Field, condecimal
from uuid import UUID
from datetime import date
from typing import List, Optional, Literal

class CurrentOwnerTransfer(BaseModel):
    owner_id: UUID
    ownership_percentage: condecimal(gt=0, le=100)
    transfer_percentage: condecimal(gt=0, le=100)

class NewOwnerData(BaseModel):
    full_name: str
    emirates_id: Optional[str] = Field(
        default=None,
        pattern=r'^784-\d{4}-\d{7}-\d{1}$'
    )
    phone: Optional[str]
    owner_type: Literal["individual", "corporate"]
    trade_license_number: Optional[str]
    company_name: Optional[str]

class NewOwnerTransfer(BaseModel):
    owner_data: NewOwnerData
    ownership_percentage: condecimal(gt=0, le=100)

class OwnershipTransferInitiateRequest(BaseModel):
    unit_id: UUID
    transfer_type: Literal["purchase", "inheritance", "gift", "court_order", "corporate_res"]
    current_owners: List[CurrentOwnerTransfer]
    new_owners: List[NewOwnerTransfer]
    transfer_date: date
    purchase_price: Optional[condecimal(gt=0)]
    legal_reason: Optional[str]
    documents: List[UUID]
