# app/services/validate_transfer.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.schemas.transfer_initiate import OwnershipTransferInitiateRequest
from app.models import Owner, OwnershipHistory
from uuid import UUID
from decimal import Decimal
import re
from typing import Any, Dict, List, Optional, Set

# -----------------------------
# Utilities
# -----------------------------

def valid_emirates_id(eid: Optional[str]) -> bool:
    pattern = r"^784-\d{4}-\d{7}-\d{1}$"
    return bool(eid) and re.match(pattern, eid) is not None

def _owner_type_str(owner_type) -> str:
    if hasattr(owner_type, "value"):
        return str(owner_type.value).lower()
    return str(owner_type or "").lower()

async def simulate_or_fetch_owner_id(session: AsyncSession, owner_data) -> UUID:
    otype = _owner_type_str(getattr(owner_data, "owner_type", None))
    if otype == "individual":
        eid = getattr(owner_data, "emirates_id", None)
        if not eid:
            return UUID("00000000-0000-0000-0000-000000000000")
        query = select(Owner).where(Owner.emirates_id == eid)
    elif otype == "corporate":
        tl = getattr(owner_data, "trade_license_number", None)
        if not tl:
            return UUID("00000000-0000-0000-0000-000000000000")
        query = select(Owner).where(Owner.trade_license_number == tl)
    else:
        return UUID("00000000-0000-0000-0000-000000000000")

    res = await session.execute(query)
    existing = res.scalars().first()
    return existing.owner_id if existing else UUID("00000000-0000-0000-0000-000000000000")

async def get_active_ownership(session: AsyncSession, unit_id: UUID, owner_id: UUID):
    res = await session.execute(
        select(OwnershipHistory).where(
            OwnershipHistory.unit_id == unit_id,
            OwnershipHistory.owner_id == owner_id,
            OwnershipHistory.end_date.is_(None),
            OwnershipHistory.deleted_at.is_(None),
        )
    )
    return res.scalars().first()

def _extract_document_types(documents: Optional[List[Any]]) -> Set[str]:
    types: Set[str] = set()
    if not documents:
        return types
    for d in documents:
        doc_type = None
        if isinstance(d, dict):
            doc_type = d.get("doc_type") or d.get("document_type")
        else:
            doc_type = getattr(d, "doc_type", None) or getattr(d, "document_type", None)
        if doc_type:
            types.add(str(doc_type).strip().lower())
    return types

# -----------------------------
# Helpers for structured doc results
# -----------------------------
def _add_result(results: List[Dict[str, str]], rule: str, severity: str, passed: bool, message: str):
    results.append({
        "rule": rule,
        "severity": severity,            # ERROR | WARNING | INFO
        "status": "passed" if passed else "failed",
        "message": message
    })

def _compute_overall_status(results: List[Dict[str, str]]) -> str:
    # invalid if any ERROR failed
    if any(r["severity"] == "ERROR" and r["status"] == "failed" for r in results):
        return "invalid"
    # warning if any WARNING failed (and no ERROR failed)
    if any(r["severity"] == "WARNING" and r["status"] == "failed" for r in results):
        return "warning"
    return "valid"

# -----------------------------
# Main validation
# -----------------------------
async def validate_transfer(payload: OwnershipTransferInitiateRequest, db: AsyncSession):
    """
    Returns:
    {
      "is_valid": bool,
      "errors": [str, ...],
      "suggestions": [str, ...],
      "warnings": [str, ...],
      "validation_results": [
        {"rule": str, "severity": "ERROR|WARNING|INFO", "status": "passed|failed", "message": str}
      ],
      "overall_status": "valid|invalid|warning"
    }
    """
    errors: List[str] = []
    suggestions: List[str] = []
    warnings: List[str] = []
    validation_results: List[Dict[str, str]] = []

    unit_id = payload.unit_id
    transfer_date = payload.transfer_date
    current_owners = payload.current_owners
    new_owners = payload.new_owners
    transfer_type = payload.transfer_type
    documents = payload.documents or []
    purchase_price = getattr(payload, "purchase_price", None)

    # -----------------------------
    # 1. Validate ownership percentages
    # -----------------------------
    total_out = sum(Decimal(str(o.transfer_percentage)) for o in current_owners)
    total_in  = sum(Decimal(str(o.ownership_percentage)) for o in new_owners)
    if total_out.quantize(Decimal("0.01")) != total_in.quantize(Decimal("0.01")):
        errors.append("New owners' percentages do not match current owners' transfer percentages.")
        suggestions.append("Ensure transfer in = transfer out (e.g., 60% → 60%).")
    if total_out > Decimal("100"):
        errors.append("Total ownership being transferred exceeds 100%.")
        suggestions.append("Split transfer into smaller parts or check values.")

    # -----------------------------
    # 2. Validate current owners
    # -----------------------------
    for owner in current_owners:
        active = await get_active_ownership(db, unit_id, owner.owner_id)
        if not active:
            errors.append(f"Owner {owner.owner_id} does not currently own this unit.")
            suggestions.append("Check `ownership_history` for active record.")
            continue
        if Decimal(str(active.ownership_percentage)) < Decimal(str(owner.transfer_percentage)):
            errors.append(
                f"Owner {owner.owner_id} owns only {active.ownership_percentage}%, "
                f"trying to transfer {owner.transfer_percentage}%."
            )
            suggestions.append("Correct transfer percentage or adjust owner list.")

    # -----------------------------
    # 3. Validate new owners
    # -----------------------------
    current_owner_ids = {co.owner_id for co in current_owners}
    for new in new_owners:
        data = new.owner_data
        new_pct = Decimal(str(new.ownership_percentage))
        if _owner_type_str(getattr(data, "owner_type", None)) == "individual":
            if not valid_emirates_id(getattr(data, "emirates_id", None)):
                errors.append(f"Invalid Emirates ID format for {getattr(data, 'full_name', 'owner')}")
                suggestions.append("Format must be: 784-YYYY-XXXXXXX-X")
        # 3.2 Check if owner already owns the unit
        new_owner_id = await simulate_or_fetch_owner_id(db, data)
        if new_owner_id.int != 0:
            existing = await get_active_ownership(db, unit_id, new_owner_id)
            if existing and (new_owner_id not in current_owner_ids):
                combined = Decimal(str(existing.ownership_percentage)) + new_pct
                if combined > Decimal("100"):
                    errors.append(
                        f"{getattr(data, 'full_name', 'Owner')} already owns {existing.ownership_percentage}%, "
                        f"cannot receive additional {new_pct}% (would exceed 100%)."
                    )
                    suggestions.append("Adjust new ownership percentage.")

    # -----------------------------
    # 4. Validate logical transfer dates
    # -----------------------------
    for owner in current_owners:
        active = await get_active_ownership(db, unit_id, owner.owner_id)
        if active and transfer_date < active.start_date:
            errors.append(
                f"Transfer date {transfer_date} is before ownership start date for owner {owner.owner_id}."
            )
            suggestions.append("Use a transfer date after ownership starts.")

    # -----------------------------
    # 5. Validate legal document presence
    # -----------------------------
    if transfer_type in ["purchase", "court_order", "inheritance", "corporate_res"]:
        if not documents:
            errors.append(f"Transfer type '{transfer_type}' requires legal documentation.")
            suggestions.append("Attach at least one legal document.")

    # 6) Structured document rules (threshold-based)
    if purchase_price is not None:
        doc_types = _extract_document_types(documents)
        is_corporate_buyer = any(_owner_type_str(no.owner_data.owner_type) == "corporate" for no in new_owners)

        # 6.1 Individual (or any buyer) > 5,000,000 AED → bank_financing_approval required
        if not is_corporate_buyer and Decimal(str(purchase_price)) > Decimal("5000000"):
            has_bank = "bank_financing_approval" in doc_types
            _add_result(
                validation_results,
                rule="bank_financing_approval",
                severity="ERROR",
                passed=has_bank,
                message="Transfers above 5,000,000 AED must include a 'bank_financing_approval' document."
            )
            if not has_bank:
                # Also surface in legacy lists
                errors.append("For purchases above 5,000,000 AED, 'bank_financing_approval' document is required.")
                suggestions.append("Attach a document with document_type='bank_financing_approval'.")

        # 6.2 Corporate buyer > 10,000,000 AED → NONE=ERROR, ONE=WARNING, BOTH=INFO
        
        if is_corporate_buyer and Decimal(str(purchase_price)) > Decimal("10000000"):
            has_board = "board_resolution" in doc_types
            has_capacity = "financial_capacity_certificate" in doc_types
            provided = int(has_board) + int(has_capacity)

            if provided == 0:
                _add_result(
                    validation_results,
                    rule="corporate_high_value_docs",
                    severity="ERROR",
                    passed=False,
                    message="Corporate purchases above 10,000,000 AED require at least one: 'board_resolution' or 'financial_capacity_certificate'."
                )
                errors.append(
                    "For corporate purchases above 10,000,000 AED, provide at least one of: 'board_resolution' or 'financial_capacity_certificate'."
                )
                suggestions.append("Attach 'board_resolution' and/or 'financial_capacity_certificate' (both preferred).")
            elif provided == 1:
                missing = "financial_capacity_certificate" if has_board else "board_resolution"
                _add_result(
                    validation_results,
                    rule="corporate_high_value_docs",
                    severity="WARNING",
                    passed=True,   
                    message=f"One corporate document provided; recommended to also include '{missing}'."
                )
                warnings.append(
                    f"For corporate purchases above 10,000,000 AED, both documents are recommended; missing '{missing}'."
                )
            else:
                _add_result(
                    validation_results,
                    rule="corporate_high_value_docs",
                    severity="INFO",
                    passed=True,
                    message="Both corporate documents provided."
                )

    # -----------------------------
    # 6. Final result
    # -----------------------------
    overall_status = _compute_overall_status(validation_results)
    is_valid = len(errors) == 0 and overall_status != "invalid"

    return {
        "is_valid": is_valid,                
        "errors": errors,                    
        "suggestions": suggestions,          
        "warnings": warnings,               
        "overall_status": overall_status,    
        "validation_results": validation_results  
    }
