from sqlalchemy import Column, String, Float, Date, Enum, ForeignKey, Text, CheckConstraint, DateTime
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4
from datetime import datetime
from app.db.base import Base

class OwnershipHistory(Base):
    __tablename__ = "ownership_history"

    history_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    unit_id = Column(UUID(as_uuid=True), ForeignKey("units.unit_id"))
    owner_id = Column(UUID(as_uuid=True), ForeignKey("owners.owner_id"))
    ownership_percentage = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint("ownership_percentage > 0 AND ownership_percentage <= 100" , name="check_valid_percentage"),
    )
