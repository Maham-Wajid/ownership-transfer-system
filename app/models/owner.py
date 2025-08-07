from sqlalchemy import Column, String, Enum, DateTime
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4
from datetime import datetime
from app.db.base import Base
import enum

class OwnerType(str, enum.Enum):
    individual = "individual"
    corporate = "corporate"

class Owner(Base):
    __tablename__ = "owners"

    owner_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    full_name = Column(String(255), nullable=False)
    emirates_id = Column(String(20), unique=True, nullable=True)
    phone = Column(String(255))
    owner_type = Column(Enum(OwnerType), nullable=False)
    company_name = Column(String(255), nullable=True) 
    trade_license_number = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)
