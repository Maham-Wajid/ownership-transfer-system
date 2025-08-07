from sqlalchemy import Column, String, DateTime, Float
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4
from datetime import datetime
from app.db.base import Base

class Unit(Base):
    __tablename__ = "units"

    unit_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    unique_key = Column(String(255), unique=True, nullable=False)
    building_name = Column(String(255), nullable=False)
    estimated_market_value = Column(Float, nullable=True)
    unit_number = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    