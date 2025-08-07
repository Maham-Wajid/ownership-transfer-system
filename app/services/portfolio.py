from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_, or_
import json
from uuid import UUID
from typing import Optional
from datetime import date
from dateutil.parser import parse as parse_date
from app.models import Owner, Unit, OwnershipHistory, OwnershipTransfer
from app.core.redis import redis_client

async def get_owner_by_id(session: AsyncSession, owner_id: UUID):
    result = await session.execute(select(Owner).where(Owner.owner_id == owner_id))
    return result.scalars().first()

async def get_unit_by_id(session: AsyncSession, unit_id: UUID):
    result = await session.execute(select(Unit).where(Unit.unit_id == unit_id))
    return result.scalars().first()

async def get_other_active_owners(session: AsyncSession, unit_id: UUID, exclude_owner_id: UUID):
    result = await session.execute(
        select(OwnershipHistory, Owner)
        .join(Owner, OwnershipHistory.owner_id == Owner.owner_id)
        .where(
            OwnershipHistory.unit_id == unit_id,
            OwnershipHistory.owner_id != exclude_owner_id,
            OwnershipHistory.end_date.is_(None),
            OwnershipHistory.deleted_at.is_(None)
        )
    )
    return [
        {
            "owner_id": str(owner.owner_id),
            "name": owner.full_name,
            "percentage": float(ownership.ownership_percentage)
        }
        for ownership, owner in result.all()
    ]

async def get_owner_ownership_history(
    session: AsyncSession,
    owner_id: UUID,
    include_history: bool,
    status_filter: str,
    date_range: Optional[str]
):
    filters = [OwnershipHistory.owner_id == owner_id]

    if status_filter == "current":
        filters.append(OwnershipHistory.end_date.is_(None))
    elif status_filter == "historical":
        filters.append(OwnershipHistory.end_date.is_not(None))

    if date_range:
        try:
            start_str, end_str = date_range.split(" to ")
            start = parse_date(start_str.strip()).date()
            end = parse_date(end_str.strip()).date()
            filters.append(
                or_(
                    and_(OwnershipHistory.start_date >= start, OwnershipHistory.start_date <= end),
                    and_(OwnershipHistory.end_date != None, OwnershipHistory.end_date >= start)
                )
            )
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid date_range format. Use 'YYYY-MM-DD to YYYY-MM-DD'")

    result = await session.execute(
        select(OwnershipHistory).where(*filters)
    )
    ownerships = result.scalars().all()

    if not include_history:
        ownerships = [o for o in ownerships if o.end_date is None]

    return ownerships

async def get_owner_transfer_history(session: AsyncSession, owner_id: UUID):
    result = await session.execute(
        select(OwnershipTransfer)
        .join(OwnershipHistory, OwnershipTransfer.unit_id == OwnershipHistory.unit_id)
        .where(OwnershipHistory.owner_id == owner_id)
    )
    return result.scalars().all()

async def get_purchase_price_for_owner_unit(session: AsyncSession, owner_id: UUID, unit_id: UUID):
    result = await session.execute(
        select(OwnershipTransfer)
        .join(OwnershipHistory, OwnershipTransfer.unit_id == OwnershipHistory.unit_id)
        .where(
            OwnershipTransfer.unit_id == unit_id,
            OwnershipHistory.owner_id == owner_id
        )
        .order_by(OwnershipTransfer.transfer_date.desc())
    )
    transfer = result.scalars().first()
    return transfer.purchase_price if transfer else None

async def get_owner_portfolio(
    owner_id: UUID,
    include_history: bool,
    date_range: Optional[str],
    status_filter: str,
    db: AsyncSession
):
    response = {
        "owner_id": str(owner_id),
        "owner_name": None,
        "current_portfolio_value": 0.0,
        "ownership_timeline": [],
        "transactions": [],
        "metrics": {
            "num_transactions": 0,
            "average_holding_days": 0
        }
    }

    # --------------------------------------------------
    # Step 0: Try Redis cache first (For Optimization)
    # --------------------------------------------------
    cache_key = f"portfolio:{owner_id}:{include_history}:{status_filter}:{date_range or 'all'}"
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached) 

    # -------------------------------
    # Step 1: Fetch owner metadata
    # -------------------------------
    owner = await get_owner_by_id(db, owner_id)
    if not owner:
        raise HTTPException(404, detail="Owner not found")
    response["owner_name"] = owner.full_name

    # -------------------------------
    # Step 2: Fetch ownership history
    # -------------------------------
    ownerships = await get_owner_ownership_history(
        db, owner_id, include_history, status_filter, date_range
    )

    total_value = 0
    holding_days = []
    today = date.today()

    for record in ownerships:
        unit = await get_unit_by_id(db, record.unit_id)
        unit_value = unit.estimated_market_value or 0
        share_value = (record.ownership_percentage / 100) * unit_value
        total_value += share_value

        start = record.start_date
        end = record.end_date or today
        holding_period = (end - start).days
        holding_days.append(holding_period)

        joint_owners = await get_other_active_owners(db, record.unit_id, exclude_owner_id=owner_id)
        purchase_price = await get_purchase_price_for_owner_unit(db, owner_id, record.unit_id)
        roi = None
        if purchase_price and unit_value:
            roi = round(((share_value - purchase_price) / purchase_price) * 100, 2)

        response["ownership_timeline"].append({
            "unit_id": str(unit.unit_id),
            "building": unit.building_name,
            "unit_number": unit.unit_number,
            "ownership_percentage": float(record.ownership_percentage),
            "start_date": str(start),
            "end_date": str(record.end_date) if record.end_date else None,
            "estimated_value": round(share_value, 2),
            "joint_owners": joint_owners,
            "holding_days": holding_period,
            "roi": roi
        })

    response["current_portfolio_value"] = round(total_value, 2)

    # -------------------------------
    # Step 3: Fetch transaction history
    # -------------------------------
    transfers = await get_owner_transfer_history(db, owner_id)
    for t in transfers:
        response["transactions"].append({
            "transfer_id": str(t.transfer_id),
            "unit_id": str(t.unit_id),
            "transfer_type": t.transfer_type,
            "transfer_date": str(t.transfer_date),
            "ownership_percentage": None,  # optional: add if tracked per transfer
            "purchase_price": t.purchase_price
        })

    response["metrics"]["num_transactions"] = len(response["transactions"])
    if holding_days:
        response["metrics"]["average_holding_days"] = sum(holding_days) // len(holding_days)

    # --------------------------------------------------
    # Step 4: Cache response in Redis (🧠 smart caching)
    # --------------------------------------------------
    await redis_client.set(cache_key, json.dumps(response), ex=300)  # TTL = 5 minutes

    return response
