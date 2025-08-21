import os
import uuid
import aiofiles
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import mimetypes
from pathlib import Path

from app.core.database import get_db
from app.core.security import get_current_active_user
from app.core.config import settings
from app.models import User, Video, VideoStatus
from app.schemas import VideoCreate, VideoResponse, UploadResponse

router = APIRouter()

# Allowed video file types
ALLOWED_VIDEO_TYPES = {
    "video/mp4",
    "video/avi",
    "video/mov",
    "video/wmv",
    "video/flv",
    "video/webm",
    "video/mkv",
    "video/m4v",
    "video/3gp",
    "video/quicktime"
}

# Maximum file size (2GB)
MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024

async def validate_video_file(file: UploadFile) -> None:
    """Validate uploaded video file"""
    # Check file type
    if file.content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed types: {', '.join(ALLOWED_VIDEO_TYPES)}"
        )
    
    # Check file size
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)} MB"
        )

async def save_uploaded_file(file: UploadFile, filename: str) -> str:
    """Save uploaded file to storage"""
    # Create upload directory if it doesn't exist
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = upload_dir / filename
    
    # Save file
    async with aiofiles.open(file_path, 'wb') as f:
        content = await file.read()
        await f.write(content)
    
    return str(file_path)

async def process_video_background(video_id: int, file_path: str, db: AsyncSession):
    """Background task to process uploaded video"""
    try:
        # Update video status to processing
        video = await db.execute(select(Video).where(Video.id == video_id))
        video = video.scalar_one()
        video.status = VideoStatus.PROCESSING
        video.processing_progress = 0
        await db.commit()
        
        # Here you would integrate with FFmpeg for video processing
        # For now, we'll simulate processing
        import asyncio
        
        # Simulate processing steps
        processing_steps = [
            ("Analyzing video", 20),
            ("Extracting metadata", 40),
            ("Generating thumbnail", 60),
            ("Transcoding video", 80),
            ("Finalizing", 100)
        ]
        
        for step_name, progress in processing_steps:
            await asyncio.sleep(2)  # Simulate processing time
            
            # Update progress
            video = await db.execute(select(Video).where(Video.id == video_id))
            video = video.scalar_one()
            video.processing_progress = progress
            await db.commit()
        
        # Mark as ready
        video = await db.execute(select(Video).where(Video.id == video_id))
        video = video.scalar_one()
        video.status = VideoStatus.READY
        video.processing_progress = 100
        
        # Set video URLs (in production, these would be actual processed file URLs)
        video.video_url = f"/api/v1/videos/{video_id}/stream"
        video.thumbnail_url = f"/api/v1/videos/{video_id}/thumbnail"
        video.preview_url = f"/api/v1/videos/{video_id}/preview"
        
        # Extract basic metadata (in production, use FFmpeg)
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        video.file_size = file_size
        video.duration = 120  # Placeholder duration in seconds
        video.resolution = "1920x1080"  # Placeholder resolution
        video.bitrate = 2500  # Placeholder bitrate in kbps
        
        await db.commit()
        
    except Exception as e:
        # Mark video as failed
        video = await db.execute(select(Video).where(Video.id == video_id))
        video = video.scalar_one_or_none()
        if video:
            video.status = VideoStatus.FAILED
            video.processing_progress = 0
            await db.commit()
        
        print(f"Video processing failed for video {video_id}: {str(e)}")

@router.post("/upload", response_model=UploadResponse)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    visibility: str = Form("public"),
    allow_comments: bool = Form(True),
    allow_likes: bool = Form(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Upload a video file"""
    # Validate file
    await validate_video_file(file)
    
    # Generate unique filename
    file_extension = Path(file.filename).suffix if file.filename else ".mp4"
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    
    # Parse tags
    tag_list = []
    if tags:
        tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]
        tag_list = tag_list[:10]  # Limit to 10 tags
    
    # Create video record
    video = Video(
        title=title,
        description=description,
        tags=tag_list,
        owner_id=current_user.id,
        filename=unique_filename,
        original_filename=file.filename or "unknown",
        mime_type=file.content_type,
        file_size=file.size or 0,
        status=VideoStatus.UPLOADING,
        visibility=visibility,
        allow_comments=allow_comments,
        allow_likes=allow_likes
    )
    
    db.add(video)
    await db.commit()
    await db.refresh(video)
    
    try:
        # Save file
        file_path = await save_uploaded_file(file, unique_filename)
        
        # Start background processing
        background_tasks.add_task(process_video_background, video.id, file_path, db)
        
        return UploadResponse(
            video_id=video.id,
            status=video.status,
            message="Video uploaded successfully. Processing started.",
            progress=0,
            created_at=video.created_at
        )
        
    except Exception as e:
        # Mark video as failed if upload fails
        video.status = VideoStatus.FAILED
        await db.commit()
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload video: {str(e)}"
        )

@router.get("/upload/{video_id}/status", response_model=UploadResponse)
async def get_upload_status(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get upload/processing status of a video"""
    video = await db.execute(
        select(Video).where(
            Video.id == video_id,
            Video.owner_id == current_user.id
        )
    )
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Determine status message
    status_messages = {
        VideoStatus.UPLOADING: "Video is being uploaded",
        VideoStatus.PROCESSING: "Video is being processed",
        VideoStatus.READY: "Video is ready for viewing",
        VideoStatus.FAILED: "Video processing failed",
        VideoStatus.DELETED: "Video has been deleted"
    }
    
    return UploadResponse(
        video_id=video.id,
        status=video.status,
        message=status_messages.get(video.status, "Unknown status"),
        progress=video.processing_progress or 0,
        created_at=video.created_at
    )

@router.post("/upload/chunk")
async def upload_chunk(
    chunk_index: int = Form(...),
    total_chunks: int = Form(...),
    upload_id: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user)
):
    """Upload video in chunks for large files"""
    # Create chunks directory
    chunks_dir = Path(settings.UPLOAD_DIR) / "chunks" / upload_id
    chunks_dir.mkdir(parents=True, exist_ok=True)
    
    # Save chunk
    chunk_path = chunks_dir / f"chunk_{chunk_index}"
    
    async with aiofiles.open(chunk_path, 'wb') as f:
        content = await file.read()
        await f.write(content)
    
    return {
        "message": f"Chunk {chunk_index + 1}/{total_chunks} uploaded successfully",
        "chunk_index": chunk_index,
        "upload_id": upload_id
    }

@router.post("/upload/chunk/complete")
async def complete_chunked_upload(
    background_tasks: BackgroundTasks,
    upload_id: str = Form(...),
    filename: str = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    visibility: str = Form("public"),
    allow_comments: bool = Form(True),
    allow_likes: bool = Form(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Complete chunked upload by combining chunks"""
    chunks_dir = Path(settings.UPLOAD_DIR) / "chunks" / upload_id
    
    if not chunks_dir.exists():
        raise HTTPException(status_code=404, detail="Upload session not found")
    
    # Get all chunk files
    chunk_files = sorted(chunks_dir.glob("chunk_*"), key=lambda x: int(x.name.split("_")[1]))
    
    if not chunk_files:
        raise HTTPException(status_code=400, detail="No chunks found")
    
    # Generate unique filename
    file_extension = Path(filename).suffix
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    
    # Combine chunks
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    final_path = upload_dir / unique_filename
    
    try:
        async with aiofiles.open(final_path, 'wb') as final_file:
            for chunk_file in chunk_files:
                async with aiofiles.open(chunk_file, 'rb') as chunk:
                    content = await chunk.read()
                    await final_file.write(content)
        
        # Get file info
        file_size = os.path.getsize(final_path)
        mime_type = mimetypes.guess_type(filename)[0] or "video/mp4"
        
        # Validate file type
        if mime_type not in ALLOWED_VIDEO_TYPES:
            os.remove(final_path)
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Allowed types: {', '.join(ALLOWED_VIDEO_TYPES)}"
            )
        
        # Parse tags
        tag_list = []
        if tags:
            tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]
            tag_list = tag_list[:10]  # Limit to 10 tags
        
        # Create video record
        video = Video(
            title=title,
            description=description,
            tags=tag_list,
            owner_id=current_user.id,
            filename=unique_filename,
            mime_type=mime_type,
            file_size=file_size,
            status=VideoStatus.UPLOADING,
            visibility=visibility,
            allow_comments=allow_comments,
            allow_likes=allow_likes
        )
        
        db.add(video)
        await db.commit()
        await db.refresh(video)
        
        # Clean up chunks
        import shutil
        shutil.rmtree(chunks_dir)
        
        # Start background processing
        background_tasks.add_task(process_video_background, video.id, str(final_path), db)
        
        return UploadResponse(
            video_id=video.id,
            status=video.status,
            message="Video uploaded successfully. Processing started.",
            progress=0,
            created_at=video.created_at
        )
        
    except Exception as e:
        # Clean up on error
        if final_path.exists():
            os.remove(final_path)
        if chunks_dir.exists():
            import shutil
            shutil.rmtree(chunks_dir)
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to complete upload: {str(e)}"
        )

@router.delete("/upload/{upload_id}/cancel")
async def cancel_upload(
    upload_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Cancel an ongoing chunked upload"""
    chunks_dir = Path(settings.UPLOAD_DIR) / "chunks" / upload_id
    
    if chunks_dir.exists():
        import shutil
        shutil.rmtree(chunks_dir)
        return {"message": "Upload cancelled successfully"}
    else:
        raise HTTPException(status_code=404, detail="Upload session not found")

@router.get("/formats")
async def get_supported_formats():
    """Get list of supported video formats"""
    return {
        "supported_formats": list(ALLOWED_VIDEO_TYPES),
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
        "max_file_size_bytes": MAX_FILE_SIZE
    }