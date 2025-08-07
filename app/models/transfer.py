from sqlalchemy import Column, String, Float, Date, ForeignKey, Text, DateTime
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4
from datetime import datetime
from app.db.base import Base

class OwnershipTransfer(Base):
    __tablename__ = "ownership_transfers"

    transfer_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    unit_id = Column(UUID(as_uuid=True), ForeignKey("units.unit_id"))
    transfer_type = Column(String(20), nullable=False)
    transfer_date = Column(Date, nullable=False)
    purchase_price = Column(Float, nullable=True)
    legal_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class DocumentTransfer(Base):
    __tablename__ = "transfer_documents"

    document_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    document_url = Column(Text, nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    transfer_id = Column(UUID(as_uuid=True), ForeignKey("ownership_transfers.transfer_id"), nullable=True)
