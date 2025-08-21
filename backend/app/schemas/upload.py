from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from .video import VideoStatus

class UploadResponse(BaseModel):
    """Response schema for upload operations"""
    video_id: int
    upload_id: Optional[str] = None
    status: VideoStatus
    message: str
    progress: Optional[float] = None
    file_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class ChunkUploadResponse(BaseModel):
    """Response schema for chunk upload operations"""
    chunk_index: int
    total_chunks: int
    upload_id: str
    status: str
    message: str
    
    class Config:
        from_attributes = True

class UploadStatusResponse(BaseModel):
    """Response schema for upload status check"""
    video_id: int
    status: VideoStatus
    progress: Optional[float] = None
    message: str
    error: Optional[str] = None
    
    class Config:
        from_attributes = True