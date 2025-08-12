# app/services/joint_ownership.py
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import date as DateType
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException

from app.schemas.joint import TransferResult
from app.schemas.transfer_initiate import (
    OwnershipTransferInitiateRequest,
    CurrentOwnerTransfer,
    NewOwnerTransfer,
    NewOwnerData,
)
from app.models import OwnershipHistory, Owner
from app.services.ownership_transfer import initiate_transfer
from app.services.validate_transfer import validate_transfer


class JointOwnershipManager:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def _get_active_ownership(
        self, unit_id: UUID, owner_id: UUID
    ) -> Optional[OwnershipHistory]:
        q = select(OwnershipHistory).where(
            OwnershipHistory.unit_id == unit_id,
            OwnershipHistory.owner_id == owner_id,
            OwnershipHistory.end_date.is_(None),
            OwnershipHistory.deleted_at.is_(None),
        )
        res = await self.db.execute(q)
        return res.scalars().first()

    async def _find_owner_by_identity(self, data: Dict[str, Any]) -> Optional[Owner]:
        if data.get("owner_type") == "individual" and data.get("emirates_id"):
            q = select(Owner).where(Owner.emirates_id == data["emirates_id"])
        elif data.get("owner_type") == "corporate" and data.get("trade_license_number"):
            q = select(Owner).where(
                Owner.trade_license_number == data["trade_license_number"]
            )
        else:
            return None
        res = await self.db.execute(q)
        return res.scalars().first()

    async def split_ownership(
        self,
        unit_id: UUID,
        current_owner_id: UUID,
        split_percentages: List[Dict[str, Any]],
        *,
        transfer_date: Optional[DateType] = None,
        transfer_type: str = "gift",
        purchase_price: Optional[Decimal] = None,
        legal_reason: Optional[str] = "Split ownership",
        documents: Optional[List[UUID]] = None,
    ) -> TransferResult:
        """
        Split ownership among multiple new owners
        Example: 100% owner splits to 60% + 40% between two people
        """
        documents = documents or []

        # ----------------------------------------------
        # 1) Validate current owner’s active record
        # ----------------------------------------------
        active = await self._get_active_ownership(unit_id, current_owner_id)
        if not active:
            return TransferResult(
                ok=False,
                message="Current owner has no active ownership for this unit",
                validation=None,
            )

        # ----------------------------------------------
        # Convert all percentages to Decimal
        # ----------------------------------------------
        outgoing = [Decimal(str(item["percentage"])) for item in split_percentages]
        total_out = sum(outgoing)

        current_pct = Decimal(str(active.ownership_percentage))
        if total_out <= 0 or total_out > 100:
            return TransferResult(
                ok=False,
                message=f"Outgoing total {total_out}% is invalid",
                validation=None,
            )
        if total_out > current_pct:
            return TransferResult(
                ok=False,
                message=f"Owner only has {current_pct}%, cannot transfer {total_out}%",
                validation=None,
            )

        # ----------------------------------------------
        # 2) Build current_owners for initiate payload
        # ----------------------------------------------
        current_owners = [
            CurrentOwnerTransfer(
                owner_id=current_owner_id,
                ownership_percentage=current_pct,
                transfer_percentage=total_out,
            )
        ]

        # ----------------------------------------------
        # 3) Build new_owners for initiate payload
        # ----------------------------------------------
        new_owners: List[NewOwnerTransfer] = []
        for item in split_percentages:
            pct = Decimal(str(item["percentage"]))
            if "owner_id" in item and item["owner_id"]:
                owner_row = await self.db.get(Owner, item["owner_id"])
                if not owner_row:
                    return TransferResult(
                        ok=False,
                        message=f"Owner {item['owner_id']} not found",
                        validation=None,
                    )

                nod = NewOwnerData(
                    full_name=owner_row.full_name,
                    owner_type=(
                        owner_row.owner_type.value
                        if hasattr(owner_row.owner_type, "value")
                        else owner_row.owner_type
                    ),
                    emirates_id=owner_row.emirates_id,
                    phone=owner_row.phone,
                    company_name=owner_row.company_name,
                    trade_license_number=owner_row.trade_license_number,
                )
                new_owners.append(
                    NewOwnerTransfer(owner_data=nod, ownership_percentage=pct)
                )
            elif "owner_data" in item and item["owner_data"]:
                # New owner
                data = item["owner_data"]
                # Try to find if already exists to avoid duplication
                existing = await self._find_owner_by_identity(data) or None

                nod = NewOwnerData(
                    full_name=(
                        data["full_name"] if existing is None else existing.full_name
                    ),
                    owner_type=(
                        data["owner_type"]
                        if existing is None
                        else (
                            existing.owner_type.value
                            if hasattr(existing.owner_type, "value")
                            else existing.owner_type
                        )
                    ),
                    emirates_id=(
                        data.get("emirates_id")
                        if existing is None
                        else existing.emirates_id
                    ),
                    phone=data.get("phone") if existing is None else existing.phone,
                    company_name=(
                        data.get("company_name")
                        if existing is None
                        else existing.company_name
                    ),
                    trade_license_number=(
                        data.get("trade_license_number")
                        if existing is None
                        else existing.trade_license_number
                    ),
                )
                new_owners.append(
                    NewOwnerTransfer(owner_data=nod, ownership_percentage=pct)
                )
            else:
                return TransferResult(
                    ok=False,
                    message="Each split item must have owner_id or owner_data",
                    validation=None,
                )

        # ----------------------------------------------
        # 4) Create canonical payload
        # ----------------------------------------------
        ot_payload = OwnershipTransferInitiateRequest(
            unit_id=unit_id,
            transfer_type=transfer_type,
            current_owners=current_owners,
            new_owners=new_owners,
            transfer_date=transfer_date or DateType.today(),
            purchase_price=purchase_price,
            legal_reason=legal_reason,
            documents=documents,
        )

        # ----------------------------------------------
        # 5) Dry-run validation
        # ----------------------------------------------
        v = await validate_transfer(ot_payload, self.db)
        if not v.get("is_valid"):
            return TransferResult(ok=False, message="Validation failed", validation=v)

        # ----------------------------------------------
        # 6) Execute
        # ----------------------------------------------
        result = await initiate_transfer(ot_payload, self.db)
        return TransferResult(
            ok=True, message="Split successful", transfer_id=UUID(result["transfer_id"])
        )

    async def _get_owner(self, owner_id: UUID) -> Optional[Owner]:
        return await self.db.get(Owner, owner_id)

    async def consolidate_ownership(
        self,
        unit_id: UUID,
        owners_to_consolidate: List[UUID],
        new_owner_id: UUID,
        *,
        transfer_date: Optional[DateType] = None,
        transfer_type: str = "purchase",
        purchase_price: Optional[Decimal] = None,
        legal_reason: Optional[str] = "Consolidate ownership",
        documents: Optional[List[UUID]] = None,
    ) -> TransferResult:
        """
        Consolidate multiple ownerships into single ownership
        Example: 30% + 70% owners sell to single new owner
        """
        documents = documents or []

        # ----------------------------------------------
        # 1) Validate target (new) owner exists
        # ----------------------------------------------
        new_owner = await self._get_owner(new_owner_id)
        if not new_owner:
            return TransferResult(
                ok=False, message=f"New owner {new_owner_id} not found", validation=None
            )

        # ----------------------------------------------
        # 2) Build CURRENT owners list with their active % as transfer_percentage
        # ----------------------------------------------
        current_owners: List[CurrentOwnerTransfer] = []
        total_out = Decimal("0")
        for oid in owners_to_consolidate:
            active = await self._get_active_ownership(unit_id, oid)
            if not active:
                return TransferResult(
                    ok=False,
                    message=f"Owner {oid} has no active ownership in this unit",
                    validation=None,
                )

            active_pct = Decimal(str(active.ownership_percentage))
            if active_pct <= 0:
                continue

            # Prevent self-transfer line if the new_owner_id is accidentally included
            if oid == new_owner_id:
                continue

            current_owners.append(
                CurrentOwnerTransfer(
                    owner_id=oid,
                    ownership_percentage=active_pct,
                    transfer_percentage=active_pct,
                )
            )
            total_out += active_pct

        if total_out <= 0:
            return TransferResult(
                ok=False,
                message="Nothing to consolidate (total outgoing is 0%)",
                validation=None,
            )

        # ----------------------------------------------
        # 3) Build NEW owner (single receiver) with combined %
        # ----------------------------------------------
        nod = NewOwnerData(
            full_name=new_owner.full_name,
            owner_type=(
                new_owner.owner_type.value
                if hasattr(new_owner.owner_type, "value")
                else new_owner.owner_type
            ),
            emirates_id=new_owner.emirates_id,
            phone=new_owner.phone,
            company_name=new_owner.company_name,
            trade_license_number=new_owner.trade_license_number,
        )
        new_owners = [NewOwnerTransfer(owner_data=nod, ownership_percentage=total_out)]

        # ----------------------------------------------
        # 4) Canonical initiate payload
        # ----------------------------------------------
        ot_payload = OwnershipTransferInitiateRequest(
            unit_id=unit_id,
            transfer_type=transfer_type,
            current_owners=current_owners,
            new_owners=new_owners,
            transfer_date=transfer_date or DateType.today(),
            purchase_price=purchase_price,
            legal_reason=legal_reason,
            documents=documents,
        )

        # ----------------------------------------------
        # 5) Validate (dry-run)
        # ----------------------------------------------
        v = await validate_transfer(ot_payload, self.db)
        if not v.get("is_valid"):
            return TransferResult(ok=False, message="Validation failed", validation=v)

        # ----------------------------------------------
        # 6) Execute
        # ----------------------------------------------
        result = await initiate_transfer(ot_payload, self.db)
        return TransferResult(
            ok=True,
            message="Consolidation successful",
            transfer_id=UUID(result["transfer_id"]),
        )

    async def redistribute_ownership(
        self,
        unit_id: UUID,
        new_distribution: Dict[UUID, float],
        *,
        transfer_date: Optional[DateType] = None,
        transfer_type: str = "gift",
        purchase_price: Optional[Decimal] = None,
        legal_reason: Optional[str] = "Redistribute ownership",
        documents: Optional[List[UUID]] = None,
    ) -> TransferResult:
        """
        Redistribute percentages among existing owners
        Example: 3 owners (40%, 30%, 30%) -> (50%, 25%, 25%)
        """
        documents = documents or []

        # ----------------------------------------------
        # 1) Validate all owners exist & are active
        # ----------------------------------------------
        current_map: Dict[UUID, Decimal] = {}
        total_new_pct = Decimal("0")

        for oid, pct in new_distribution.items():
            active = await self._get_active_ownership(unit_id, oid)
            if not active:
                return TransferResult(
                    ok=False,
                    message=f"Owner {oid} has no active ownership in this unit",
                    validation=None,
                )

            current_map[oid] = Decimal(str(active.ownership_percentage))
            total_new_pct += Decimal(str(pct))

        # ----------------------------------------------
        # 2) Check total distribution == 100%
        # ----------------------------------------------
        if round(total_new_pct, 2) != Decimal("100.00"):
            return TransferResult(
                ok=False,
                message=f"New distribution must total 100%, got {total_new_pct}%",
                validation=None,
            )

        # ----------------------------------------------
        # 3) Build CURRENT owners (transfer out all their current %)
        # ----------------------------------------------
        current_owners: List[CurrentOwnerTransfer] = []
        for oid, current_pct in current_map.items():
            if current_pct > 0:
                current_owners.append(
                    CurrentOwnerTransfer(
                        owner_id=oid,
                        ownership_percentage=current_pct,
                        transfer_percentage=current_pct,
                    )
                )

        # ----------------------------------------------
        # 4) Build NEW owners list with updated % (reassigning them)
        # ----------------------------------------------
        new_owners: List[NewOwnerTransfer] = []
        for oid, new_pct in new_distribution.items():
            owner_row = await self._get_owner(oid)
            if not owner_row:
                return TransferResult(
                    ok=False, message=f"Owner {oid} not found", validation=None
                )

            nod = NewOwnerData(
                full_name=owner_row.full_name,
                owner_type=(
                    owner_row.owner_type.value
                    if hasattr(owner_row.owner_type, "value")
                    else owner_row.owner_type
                ),
                emirates_id=owner_row.emirates_id,
                phone=owner_row.phone,
                company_name=owner_row.company_name,
                trade_license_number=owner_row.trade_license_number,
            )
            new_owners.append(
                NewOwnerTransfer(
                    owner_data=nod, ownership_percentage=Decimal(str(new_pct))
                )
            )

        # ----------------------------------------------
        # 5) Canonical initiate payload
        # ----------------------------------------------
        ot_payload = OwnershipTransferInitiateRequest(
            unit_id=unit_id,
            transfer_type=transfer_type,
            current_owners=current_owners,
            new_owners=new_owners,
            transfer_date=transfer_date or DateType.today(),
            purchase_price=purchase_price,
            legal_reason=legal_reason,
            documents=documents,
        )

        # ----------------------------------------------
        # 6) Validate (dry-run)
        # ----------------------------------------------
        v = await validate_transfer(ot_payload, self.db)
        if not v.get("is_valid"):
            return TransferResult(ok=False, message="Validation failed", validation=v)

        # ----------------------------------------------
        # 7) Execute transfer
        # ----------------------------------------------
        result = await initiate_transfer(ot_payload, self.db)
        return TransferResult(
            ok=True,
            message="Redistribution successful",
            transfer_id=UUID(result["transfer_id"]),
        )
