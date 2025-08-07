from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.schemas.transfer_initiate import OwnershipTransferInitiateRequest
from app.models import OwnershipTransfer, OwnershipHistory, Owner, DocumentTransfer
from app.utils.audit_log import create_audit_log
from datetime import datetime
from app.core.redis import redis_client

async def get_active_ownership(session: AsyncSession, unit_id, owner_id):
    result = await session.execute(
        select(OwnershipHistory)
        .where(
            OwnershipHistory.unit_id == unit_id,
            OwnershipHistory.owner_id == owner_id,
            OwnershipHistory.end_date.is_(None),
            OwnershipHistory.deleted_at.is_(None)
        )
    )
    return result.scalars().first()

async def update_ownership_end_date(session: AsyncSession, history_id, end_date):
    record = await session.get(OwnershipHistory, history_id)
    if not record:
        raise HTTPException(status_code=400, details=f"Ownership record {history_id} not found!")
    record.end_date = end_date
    session.add(record)

async def insert_ownership(session: AsyncSession, unit_id, owner_id, ownership_percentage, start_date, end_date=None):
    new_record = OwnershipHistory(
        unit_id=unit_id,
        owner_id=owner_id,
        ownership_percentage=ownership_percentage,
        start_date=start_date,
        end_date=end_date
    )
    session.add(new_record)

async def initiate_transfer(payload: OwnershipTransferInitiateRequest, db: AsyncSession):
    unit_id = payload.unit_id
    transfer_date = payload.transfer_date
    current_owners = payload.current_owners
    new_owners = payload.new_owners

    # -----------------------------
    # Step 1: Validate percentages
    # -----------------------------
    total_transfer_percentage = sum(o.transfer_percentage for o in current_owners)
    total_new_percentage = sum(o.ownership_percentage for o in new_owners)
    if total_new_percentage != total_transfer_percentage:
        raise HTTPException(status_code=400, details="New owners' Ownership percentages must be equals to current owners' transfer percentages!")
    
    # -----------------------------
    # Step 2: Validate current owners' ownership history
    # -----------------------------
    for owner in current_owners:
        record = await get_active_ownership(db, unit_id, owner.owner_id)
        if not record:
            raise HTTPException(f"{owner.owner_id} does not currently own unit {unit_id}")
        if record.ownership_percentage < owner.transfer_percentage:
            raise HTTPException(status_code=400, details=f"{owner.owner_id} cannot transfer more than they own!")
        
    # -----------------------------
    # Step 3: End old ownerships for current owners and update it
    # -----------------------------
    affected_owner_ids = set()
    for owner in current_owners:
        active_record = await get_active_ownership(db, unit_id, owner.owner_id)
        await update_ownership_end_date(db, active_record.history_id, transfer_date)
        remaining = float(active_record.ownership_percentage) - float(owner.transfer_percentage)
        if remaining > 0:
            await insert_ownership(
                session=db,
                unit_id=unit_id,
                owner_id=owner.owner_id,
                ownership_percentage=remaining,
                start_date=transfer_date,
                end_date=None
            )
        affected_owner_ids.add(owner.owner_id)

    # -----------------------------
    # Step 4: Assign new ownerships
    # -----------------------------
    for new_owner in new_owners:
        owner_data = new_owner.owner_data
        new_ownership_percentage = new_owner.ownership_percentage

        # Check if owner already exists (individual or corporate)
        if owner_data.owner_type == "individual":
            query = select(Owner).where(Owner.emirates_id == owner_data.emirates_id)
        else:
            query = select(Owner).where(Owner.trade_license_number == owner_data.trade_license_number)

        result = await db.execute(query)
        existing_owner = result.scalars().first()

        if existing_owner:
            owner_id = existing_owner.owner_id
        else:
            new_owner_record = Owner(**owner_data.dict())
            db.add(new_owner_record)
            await db.flush()
            owner_id = new_owner_record.owner_id
        
        affected_owner_ids.add(owner_id)

        # End any existing ownership (merge scenario)
        existing_active = await get_active_ownership(db, unit_id, owner_id)
        if existing_active:
            await update_ownership_end_date(db, existing_active.history_id, transfer_date)
            combined_percentage = float(existing_active.ownership_percentage) + float(new_ownership_percentage)
        else:
            combined_percentage = new_ownership_percentage

        await insert_ownership(
            session= db,
            unit_id=unit_id,
            owner_id=owner_id,
            ownership_percentage=combined_percentage,
            start_date=transfer_date,
            end_date=None,
        )

    # -----------------------------
    # Step 5: Record transfer
    # -----------------------------
    transfer = OwnershipTransfer(
        unit_id=unit_id,
        transfer_type=payload.transfer_type,
        transfer_date=payload.transfer_date,
        purchase_price=payload.purchase_price,
        legal_reason=payload.legal_reason,
    )
    db.add(transfer)
    await db.flush()
    await redis_client.set(
        f"transfer:status:{transfer.transfer_id}",
        "initiated",
        ex=3600  # 1 hour TTL
    )

    # -----------------------------
    # Step 6: Attach legal documents
    # -----------------------------
    if payload.documents:
        await db.execute(
            DocumentTransfer.__table__.update()
            .where(DocumentTransfer.document_id.in_(payload.documents))
            .values(transfer_id=transfer.transfer_id)
        )

    # -----------------------------
    # Step 7: Audit logs
    # -----------------------------
    for owner in affected_owner_ids:
        await create_audit_log(
            db=db,
            table_name="ownership_history",
            record_id=None,
            action="TRANSFER",
            description=f"Ownership changed for unit {unit_id} involving owner {owner_id}",
            created_at=datetime.utcnow()
        )

    # -----------------------------
    # Step 8: Redis cache invalidation 
    # -----------------------------
    for owner_id in affected_owner_ids:
        keys = await redis_client.keys(f"owner:portfolio:{owner_id}:*")
        if keys:
            await redis_client.delete(*keys)

    # -----------------------------
    # Step 9: Save to db & send response
    # -----------------------------
    await db.commit()

    return {
        "message": "Transfer successful",
        "transfer_id": str(transfer.transfer_id),
    }
