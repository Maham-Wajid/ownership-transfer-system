from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.schemas.transfer_initiate import OwnershipTransferInitiateRequest
from app.models import Owner, OwnershipHistory
import re
from uuid import UUID
from decimal import Decimal


# Utility: validate Emirates ID format
def valid_emirates_id(eid: str) -> bool:
    pattern = r"^784-\d{4}-\d{7}-\d{1}$"
    return re.match(pattern, eid) is not None


# Utility: simulate or fetch owner ID (used for validation only)
async def simulate_or_fetch_owner_id(session: AsyncSession, owner_data) -> UUID:
    if owner_data.owner_type == "individual":
        query = select(Owner).where(Owner.emirates_id == owner_data.emirates_id)
    else:
        query = select(Owner).where(
            Owner.trade_license_number == owner_data.trade_license_number
        )

    result = await session.execute(query)
    existing = result.scalars().first()

    return (
        existing.owner_id if existing else UUID("00000000-0000-0000-0000-000000000000")
    )


# Utility: get active ownership (used in validation and logic)
async def get_active_ownership(session: AsyncSession, unit_id: UUID, owner_id: UUID):
    result = await session.execute(
        select(OwnershipHistory).where(
            OwnershipHistory.unit_id == unit_id,
            OwnershipHistory.owner_id == owner_id,
            OwnershipHistory.end_date.is_(None),
            OwnershipHistory.deleted_at.is_(None),
        )
    )
    return result.scalars().first()


# Main validation function
async def validate_transfer(
    payload: OwnershipTransferInitiateRequest, db: AsyncSession
):
    errors = []
    suggestions = []

    unit_id = payload.unit_id
    transfer_date = payload.transfer_date
    current_owners = payload.current_owners
    new_owners = payload.new_owners
    transfer_type = payload.transfer_type
    documents = payload.documents

    # -----------------------------
    # 1. Validate ownership percentages
    # -----------------------------
    total_out = sum(o.transfer_percentage for o in current_owners)
    total_in = sum(o.ownership_percentage for o in new_owners)

    if round(total_out, 2) != round(total_in, 2):
        errors.append(
            "New owners' percentages do not match current owners' transfer percentages."
        )
        suggestions.append("Ensure transfer in = transfer out (e.g., 60% → 60%)")

    if total_out > 100:
        errors.append("Total ownership being transferred exceeds 100%.")
        suggestions.append("Split transfer into smaller parts or check values.")

    # -----------------------------
    # 2. Validate current owners
    # -----------------------------
    for owner in current_owners:
        active_record = await get_active_ownership(db, unit_id, owner.owner_id)
        if not active_record:
            errors.append(f"Owner {owner.owner_id} does not currently own this unit.")
            suggestions.append("Check `ownership_history` for active record.")
        elif active_record.ownership_percentage < owner.transfer_percentage:
            errors.append(
                f"Owner {owner.owner_id} owns only {active_record.ownership_percentage}%, trying to transfer {owner.transfer_percentage}%."
            )
            suggestions.append("Correct transfer percentage or adjust owner list.")

    # -----------------------------
    # 3. Validate new owners
    # -----------------------------
    for new in new_owners:
        data = new.owner_data
        new_percentage = new.ownership_percentage

        # 3.1 Validate Emirates ID (for individual)
        if data.owner_type == "individual":
            if not valid_emirates_id(data.emirates_id):
                errors.append(f"Invalid Emirates ID format for {data.full_name}")
                suggestions.append("Format must be: 784-YYYY-XXXXXXX-X")

        # 3.2 Check if owner already owns the unit
        new_owner_id = await simulate_or_fetch_owner_id(db, data)
        if new_owner_id.int != 0:
            existing = await get_active_ownership(db, unit_id, new_owner_id)
            if existing:
                combined = float(existing.ownership_percentage) + float(new_percentage)
                # Skip "already owns" check if this owner is also transferring out in current_owners
                if existing and all(
                    co.owner_id != new_owner_id for co in current_owners
                ):
                    combined = float(existing.ownership_percentage) + float(
                        new_percentage
                    )
                    if combined > 100.0:
                        errors.append(
                            f"{data.full_name} already owns {existing.ownership_percentage}%, "
                            f"cannot receive additional {new_percentage}% (would exceed 100%)."
                        )
                        suggestions.append("Adjust new ownership percentage.")

    # -----------------------------
    # 4. Validate logical transfer dates
    # -----------------------------
    for owner in current_owners:
        active_record = await get_active_ownership(db, unit_id, owner.owner_id)
        if active_record and transfer_date < active_record.start_date:
            errors.append(
                f"Transfer date {transfer_date} is before ownership start date for owner {owner.owner_id}."
            )
            suggestions.append("Use a transfer date after ownership starts.")

    # -----------------------------
    # 5. Validate legal document presence
    # -----------------------------
    if transfer_type in ["purchase", "court_order", "inheritance", "corporate_res"]:
        if not documents or len(documents) == 0:
            errors.append(
                f"Transfer type '{transfer_type}' requires legal documentation."
            )
            suggestions.append("Attach at least one legal document.")

    # -----------------------------
    # 6. Final result
    # -----------------------------
    return {"is_valid": len(errors) == 0, "errors": errors, "suggestions": suggestions}
