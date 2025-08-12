# app/schemas/joint.py
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Literal, Dict, Any, Union
from uuid import UUID
from datetime import date
from decimal import Decimal

class OwnerData(BaseModel):
    full_name: str
    owner_type: Literal["individual", "corporate"]
    emirates_id: Optional[str] = Field(
        default=None, pattern=r"^784-\d{4}-\d{7}-\d{1}$"
    )
    company_name: Optional[str] = None
    trade_license_number: Optional[str] = None
    phone: Optional[str] = None

    @field_validator("owner_type")
    def validate_owner_fields(cls, v, info):
        data = info.data
        if v == "individual":
            if not data.get("emirates_id"):
                raise ValueError("emirates_id is required for individual owners")
        else:
            if not data.get("trade_license_number"):
                raise ValueError("trade_license_number is required for corporate owners")
        return v

class SplitRecipientExisting(BaseModel):
    owner_id: UUID
    percentage: Decimal = Field(gt=0, le=100)

class SplitRecipientNew(BaseModel):
    owner_data: OwnerData
    percentage: Decimal = Field(gt=0, le=100)

SplitRecipient = Union[SplitRecipientExisting, SplitRecipientNew]

class SplitOwnershipRequest(BaseModel):
    unit_id: UUID
    current_owner_id: UUID
    split_percentages: List[Dict[str, Any]]
    transfer_date: Optional[date] = None
    transfer_type: Literal["gift", "purchase", "inheritance", "court_order", "corporate_res"] = "gift"
    purchase_price: Optional[Decimal] = None
    legal_reason: Optional[str] = "Split ownership"
    documents: List[UUID] = []

class ConsolidateOwnershipRequest(BaseModel):
    unit_id: UUID
    owners_to_consolidate: List[UUID]         
    new_owner_id: UUID                
    transfer_date: Optional[date] = None
    transfer_type: Literal["purchase", "gift", "court_order", "corporate_res"] = "purchase"
    purchase_price: Optional[Decimal] = None
    legal_reason: Optional[str] = "Consolidate ownership"
    documents: List[UUID] = []

class RedistributeOwnershipRequest(BaseModel):
    unit_id: UUID
    new_distribution: Dict[UUID, Decimal]
    transfer_date: Optional[date] = None
    transfer_type: Literal["gift", "purchase", "court_order", "corporate_res"] = "gift"
    purchase_price: Optional[Decimal] = None
    legal_reason: Optional[str] = "Redistribute ownership"
    documents: List[UUID] = []

class TransferResult(BaseModel):
    ok: bool
    message: str
    transfer_id: Optional[UUID] = None
    validation: Optional[Dict[str, Any]] = None
