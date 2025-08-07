from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional, Dict, Any

class AuditLogBase(BaseModel):
    entity_type: str
    entity_id: UUID
    action: str
    performed_by: Optional[UUID]
    details: Optional[Dict[str, Any]]

class AuditLogCreate(AuditLogBase):
    pass

class AuditLogResponse(AuditLogBase):
    log_id: UUID
    timestamp: datetime

    class Config:
        from_attributes = True
