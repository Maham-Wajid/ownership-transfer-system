import json
from app.models.audit import AuditLog
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from uuid import UUID
from typing import Optional
from app.core.redis import redis_client

async def create_audit_log(
    db: AsyncSession,
    table_name: str,
    record_id: UUID,
    action: str,
    description: str,
    user_id: Optional[UUID] = None,
    created_at: Optional[datetime] = None
):
    log = AuditLog(
        table_name=table_name,
        record_id=record_id,
        action=action,
        description=description,
        user_id=user_id,
        created_at=created_at or datetime.utcnow()
    )
    db.add(log)
    await db.flush()
    
    # Push to Redis (recent logs)
    await redis_client.lpush("audit_logs", json.dumps({
        "action": action,
        "table_name": table_name,
        "record_id": str(record_id),
        "description": description,
        "timestamp": str(created_at),
        "user_id": str(user_id) if user_id else None
    }))
    await redis_client.ltrim("audit_logs", 0, 49)
