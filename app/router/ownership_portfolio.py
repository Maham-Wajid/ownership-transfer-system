from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional
from app.db.session import get_async_session
from app.services.portfolio import get_owner_portfolio

router = APIRouter(prefix="/api/v1/owners", tags=["Owners Portfolio"])

@router.get("/{owner_id}/portfolio")
async def owner_portfolio(
    owner_id: UUID,
    include_history: bool = False,
    status_filter: str = "current",
    date_range: Optional[str] = None,
    db: AsyncSession = Depends(get_async_session)
):
    return await get_owner_portfolio(owner_id, include_history, date_range, status_filter, db)