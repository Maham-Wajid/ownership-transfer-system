from sqlalchemy import Column, String, Text, DateTime
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4
from datetime import datetime
from app.db.base import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    action = Column(String(50), nullable=False)
    user_id = Column(UUID(as_uuid=True), nullable=True)
    table_name = Column(String(50))
    record_id = Column(UUID(as_uuid=True), nullable=True)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
