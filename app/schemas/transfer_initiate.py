from pydantic import BaseModel, Field, condecimal, field_validator, model_validator
from uuid import UUID
import re
from datetime import date
from typing import List, Optional, Literal

EID_REGEX = re.compile(r"^784-\d{4}-\d{7}-\d{1}$")

class CurrentOwnerTransfer(BaseModel):
    owner_id: UUID
    ownership_percentage: condecimal(gt=0, le=100)
    transfer_percentage: condecimal(gt=0, le=100)

class NewOwnerData(BaseModel):
    full_name: str
    owner_type: Literal["individual", "corporate"]
    emirates_id: Optional[str] = None
    phone: Optional[str] = None
    company_name: Optional[str] = None
    trade_license_number: Optional[str] = None

    @field_validator("emirates_id")
    @classmethod
    def _validate_emirates_id_format(cls, v: Optional[str]):
        # Allow None / empty for corporates (checked in model validator)
        if v in (None, "", " "):
            return None
        if not EID_REGEX.match(v):
            raise ValueError("Invalid Emirates ID format (expected 784-YYYY-XXXXXXX-X)")
        return v

    @model_validator(mode="after")
    def _conditional_required_by_type(self):
        if self.owner_type == "individual":
            if not self.emirates_id:
                raise ValueError("emirates_id is required for individual owners")
        elif self.owner_type == "corporate":
            if not self.trade_license_number:
                raise ValueError("trade_license_number is required for corporate owners")
        return self

class NewOwnerTransfer(BaseModel):
    owner_data: NewOwnerData
    ownership_percentage: condecimal(gt=0, le=100)

class DocumentItem(BaseModel):
    document_id: UUID
    document_type: str  

class OwnershipTransferInitiateRequest(BaseModel):
    unit_id: UUID
    transfer_type: Literal["purchase", "inheritance", "gift", "court_order", "corporate_res"]
    current_owners: List[CurrentOwnerTransfer]
    new_owners: List[NewOwnerTransfer]
    transfer_date: date
    purchase_price: Optional[condecimal(gt=0)] = None
    legal_reason: Optional[str] = None
    documents: List[DocumentItem] = Field(default_factory=list)
