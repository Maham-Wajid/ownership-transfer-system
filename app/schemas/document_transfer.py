from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

class DocumentUploadRequest(BaseModel):
    document_url: str  

class DocumentUploadResponse(BaseModel):
    document_id: UUID
    document_url: str
    uploaded_at: datetime

    class Config:
        from_attributes = True

class DocumentTransferLink(BaseModel):
    transfer_id: UUID
    document_id: UUID

class DocumentTransferBase(BaseModel):
    transfer_id: UUID
    document_url: str

class DocumentTransferCreate(DocumentTransferBase):
    pass

class DocumentTransferResponse(DocumentTransferBase):
    document_id: UUID
    uploaded_at: datetime

    class Config:
        from_attributes = True
