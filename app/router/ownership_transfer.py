# routers/ownership_transfer.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.transfer_initiate import OwnershipTransferInitiateRequest
from app.db.session import get_async_session
from app.services.ownership_transfer import initiate_transfer
from app.services.validate_transfer import validate_transfer

router = APIRouter(prefix="/api/v1/ownership", tags=["Ownership Transfers"])

@router.post("/transfers/initiate")
async def initiate_ownership_transfer(
    payload: OwnershipTransferInitiateRequest,
    db: AsyncSession = Depends(get_async_session),
):
    try:
        result = await initiate_transfer(payload, db)
        return {"message": "Transfer initiated successfully", "data": result}
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.post("/validate-transfer")
async def validate_ownership_transfer(
    payload: OwnershipTransferInitiateRequest,
    db: AsyncSession = Depends(get_async_session),
):
    try:
        result = await validate_transfer(payload, db)
        return {"message": "Validation completed", "data": result}
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
