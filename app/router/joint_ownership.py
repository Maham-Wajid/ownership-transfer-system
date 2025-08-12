# app/routers/joint_ownership.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_async_session
from app.schemas.joint import SplitOwnershipRequest, ConsolidateOwnershipRequest, RedistributeOwnershipRequest
from app.services.joint_ownership_manager import JointOwnershipManager

router = APIRouter(prefix="/api/v1/ownership/joint", tags=["Joint Ownership"])

@router.post("/split")
async def split_ownership_endpoint(
    payload: SplitOwnershipRequest,
    db: AsyncSession = Depends(get_async_session),
):
    try:
        mgr = JointOwnershipManager(db)
        result = await mgr.split_ownership(
            unit_id=payload.unit_id,
            current_owner_id=payload.current_owner_id,
            split_percentages=payload.split_percentages,
            transfer_date=payload.transfer_date,
            transfer_type=payload.transfer_type,
            purchase_price=payload.purchase_price,
            legal_reason=payload.legal_reason,
            documents=payload.documents,
        )
        if not result.ok:
            if result.validation:
                raise HTTPException(status_code=400, detail=result.validation)
            raise HTTPException(status_code=400, detail=result.message)
        return {"message": result.message, "transfer_id": str(result.transfer_id)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.post("/consolidate")
async def consolidate_ownership_endpoint(
    payload: ConsolidateOwnershipRequest,
    db: AsyncSession = Depends(get_async_session),
):
    try:
        mgr = JointOwnershipManager(db)
        result = await mgr.consolidate_ownership(
            unit_id=payload.unit_id,
            owners_to_consolidate=payload.owners_to_consolidate,
            new_owner_id=payload.new_owner_id,
            transfer_date=payload.transfer_date,
            transfer_type=payload.transfer_type,
            purchase_price=payload.purchase_price,
            legal_reason=payload.legal_reason,
            documents=payload.documents,
        )
        if not result.ok:
            if result.validation:
                raise HTTPException(status_code=400, detail=result.validation)
            raise HTTPException(status_code=400, detail=result.message)
        return {"message": result.message, "transfer_id": str(result.transfer_id)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/redistribute")
async def redistribute_ownership_endpoint(
    payload: RedistributeOwnershipRequest,
    db: AsyncSession = Depends(get_async_session),
):
    try:
        mgr = JointOwnershipManager(db)
        result = await mgr.redistribute_ownership(
            unit_id=payload.unit_id,
            new_distribution=payload.new_distribution,
            transfer_date=payload.transfer_date,
            transfer_type=payload.transfer_type,
            purchase_price=payload.purchase_price,
            legal_reason=payload.legal_reason,
            documents=payload.documents,
        )
        if not result.ok:
            if result.validation:
                raise HTTPException(status_code=400, detail=result.validation)
            raise HTTPException(status_code=400, detail=result.message)
        return {"message": result.message, "transfer_id": str(result.transfer_id)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
