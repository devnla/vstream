from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc
from typing import List, Optional
import os
import uuid
from datetime import datetime
import io

from app.core.database import get_db
from app.core.security import get_current_user, get_current_user_optional, get_current_active_user
from app.core.config import settings
from app.models import User, Video, VideoView, Like, Comment
from app.services.storage import MinIOStorage
from app.services.video_processor import VideoProcessor
from app.schemas import (
    VideoCreate,
    VideoUpdate,
    VideoResponse,
    VideoList,
    VideoUploadResponse,
    VideoSearchQuery,
    VideoSearchResponse,
    VideoStatus,
    VideoVisibility,
    VideoViewCreate,
)

router = APIRouter()

@router.post("/upload", response_model=VideoUploadResponse)
async def create_video_upload(
    video_data: VideoCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new video entry for upload"""
    # Generate unique filename
    video_id = str(uuid.uuid4())
    
    # Create video record
    video = Video(
        title=video_data.title,
        description=video_data.description,
        tags=video_data.tags,
        owner_id=current_user.id,
        filename=f"{video_id}.mp4",  # Will be updated after actual upload
        original_filename="",  # Will be updated after actual upload
        file_size=0,  # Will be updated after actual upload
        mime_type="video/mp4",
        status=VideoStatus.UPLOADING,
        visibility=video_data.visibility,
        allow_comments=video_data.allow_comments,
        allow_likes=video_data.allow_likes
    )
    
    db.add(video)
    await db.commit()
    await db.refresh(video)
    
    # Generate upload URL (in a real implementation, this would be a signed URL for direct upload)
    upload_url = f"{settings.API_V1_STR}/videos/{video.id}/upload-file"
    
    return VideoUploadResponse(
        id=video.id,
        title=video.title,
        status=video.status,
        processing_progress=video.processing_progress,
        upload_url=upload_url
    )

@router.post("/upload-file/{video_id}")
async def upload_video_file(
    video_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Upload video file for a created video entry"""
    # Get video record
    video = await db.execute(
        select(Video).where(
            and_(
                Video.id == video_id,
                Video.owner_id == current_user.id
            )
        )
    )
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    if video.status != VideoStatus.UPLOADING:
        raise HTTPException(status_code=400, detail="Video is not in uploading state")
    
    # Validate file type
    if not file.content_type.startswith('video/'):
        raise HTTPException(status_code=400, detail="File must be a video")
    
    # Check file size
    content = await file.read()
    if len(content) > settings.MAX_VIDEO_SIZE:
        raise HTTPException(status_code=400, detail=f"File too large. Maximum size is {settings.MAX_VIDEO_SIZE} bytes")
    
    try:
        # Initialize services
        storage = MinIOStorage()
        video_processor = VideoProcessor()
        
        # Upload to temporary storage
        temp_object_name = storage.upload_temp_file_bytes(
            content, current_user.id, file.filename
        )
        
        # Update video record with initial info
        video.original_filename = file.filename
        video.file_size = len(content)
        video.mime_type = file.content_type
        video.status = VideoStatus.PROCESSING
        video.processing_progress = 0
        
        await db.commit()
        
        # Start video processing in background
        # This will handle:
        # 1. Video analysis and metadata extraction
        # 2. Thumbnail generation
        # 3. Multi-quality transcoding
        # 4. Moving to permanent storage
        processing_result = await video_processor.process_video(
            temp_object_name, video.id, current_user.id
        )
        
        # Update video with processing results
        video.filename = processing_result.get('filename')
        video.video_url = processing_result.get('video_url')
        video.thumbnail_url = processing_result.get('thumbnail_url')
        video.duration = processing_result.get('duration')
        video.resolution = processing_result.get('resolution')
        video.status = VideoStatus.READY
        video.processing_progress = 100
        
        await db.commit()
        
        return {
            "message": "Video uploaded and processed successfully",
            "video_id": video.id,
            "status": video.status,
            "video_url": video.video_url,
            "thumbnail_url": video.thumbnail_url
        }
        
    except Exception as e:
        # Update video status to failed
        video.status = VideoStatus.FAILED
        video.processing_progress = 0
        await db.commit()
        
        raise HTTPException(
            status_code=500,
            detail=f"Video processing failed: {str(e)}"
        )

@router.get("/", response_model=VideoSearchResponse)
async def search_videos(
    q: Optional[str] = Query(None, description="Search query"),
    tags: Optional[str] = Query(None, description="Comma-separated tags"),
    owner_id: Optional[int] = Query(None, description="Filter by owner ID"),
    duration_min: Optional[int] = Query(None, description="Minimum duration in seconds"),
    duration_max: Optional[int] = Query(None, description="Maximum duration in seconds"),
    sort_by: str = Query("created_at", regex="^(created_at|views_count|likes_count|title|duration)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Search and filter videos"""
    # Base query - only show ready and public videos (unless it's the owner)
    query = select(Video).where(
        and_(
            Video.status == VideoStatus.READY,
            Video.visibility == VideoVisibility.PUBLIC
        )
    )
    
    # Apply search filter
    if q:
        search_filter = or_(
            Video.title.ilike(f"%{q}%"),
            Video.description.ilike(f"%{q}%")
        )
        query = query.where(search_filter)
    
    # Apply tags filter
    if tags:
        tag_list = [tag.strip() for tag in tags.split(",")]
        for tag in tag_list:
            query = query.where(Video.tags.contains([tag]))
    
    # Apply owner filter
    if owner_id:
        query = query.where(Video.owner_id == owner_id)
        # If filtering by owner and user is the owner, show all their videos
        if current_user and current_user.id == owner_id:
            query = select(Video).where(
                and_(
                    Video.owner_id == owner_id,
                    Video.status == VideoStatus.READY
                )
            )
    
    # Apply duration filters
    if duration_min is not None:
        query = query.where(Video.duration >= duration_min)
    if duration_max is not None:
        query = query.where(Video.duration <= duration_max)
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # Apply sorting
    if sort_order == "desc":
        query = query.order_by(desc(getattr(Video, sort_by)))
    else:
        query = query.order_by(asc(getattr(Video, sort_by)))
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    # Execute query
    result = await db.execute(query)
    videos = result.scalars().all()
    
    # Convert to response format
    video_list = []
    for video in videos:
        # Get owner info
        owner = await db.execute(select(User).where(User.id == video.owner_id))
        owner = owner.scalar_one()
        
        video_dict = {
            "id": video.id,
            "title": video.title,
            "description": video.description,
            "owner_id": video.owner_id,
            "owner": {
                "id": owner.id,
                "username": owner.username,
                "display_name": owner.display_name,
                "avatar_url": owner.avatar_url,
                "is_verified": owner.is_verified
            },
            "duration": video.duration,
            "status": video.status,
            "video_url": video.video_url,
            "thumbnail_url": video.thumbnail_url,
            "visibility": video.visibility,
            "views_count": video.views_count,
            "likes_count": video.likes_count,
            "comments_count": video.comments_count,
            "created_at": video.created_at,
            "published_at": video.published_at
        }
        video_list.append(video_dict)
    
    total_pages = (total + page_size - 1) // page_size
    
    return VideoSearchResponse(
        videos=video_list,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )

@router.get("/{video_id}", response_model=VideoResponse)
async def get_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Get video by ID"""
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check visibility permissions
    if video.visibility == VideoVisibility.PRIVATE:
        if not current_user or current_user.id != video.owner_id:
            raise HTTPException(status_code=404, detail="Video not found")
    
    # Get owner info
    owner = await db.execute(select(User).where(User.id == video.owner_id))
    owner = owner.scalar_one()
    
    # Convert to response format
    video_response = VideoResponse(
        id=video.id,
        title=video.title,
        description=video.description,
        tags=video.tags,
        owner_id=video.owner_id,
        owner={
            "id": owner.id,
            "username": owner.username,
            "display_name": owner.display_name,
            "avatar_url": owner.avatar_url,
            "is_verified": owner.is_verified
        },
        filename=video.filename,
        original_filename=video.original_filename,
        file_size=video.file_size,
        mime_type=video.mime_type,
        duration=video.duration,
        width=video.width,
        height=video.height,
        fps=video.fps,
        bitrate=video.bitrate,
        status=video.status,
        processing_progress=video.processing_progress,
        processing_error=video.processing_error,
        video_url=video.video_url,
        thumbnail_url=video.thumbnail_url,
        preview_url=video.preview_url,
        processed_versions=video.processed_versions or {},
        visibility=video.visibility,
        is_live=video.is_live,
        allow_comments=video.allow_comments,
        allow_likes=video.allow_likes,
        views_count=video.views_count,
        likes_count=video.likes_count,
        dislikes_count=video.dislikes_count,
        comments_count=video.comments_count,
        shares_count=video.shares_count,
        created_at=video.created_at,
        updated_at=video.updated_at,
        published_at=video.published_at
    )
    
    return video_response

@router.put("/{video_id}", response_model=VideoResponse)
async def update_video(
    video_id: int,
    video_update: VideoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update video"""
    video = await db.execute(
        select(Video).where(
            and_(
                Video.id == video_id,
                Video.owner_id == current_user.id
            )
        )
    )
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Update video fields
    update_data = video_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(video, field, value)
    
    await db.commit()
    await db.refresh(video)
    
    # Return updated video (reuse get_video logic)
    return await get_video(video_id, db, current_user)

@router.delete("/{video_id}")
async def delete_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete video"""
    video = await db.execute(
        select(Video).where(
            and_(
                Video.id == video_id,
                Video.owner_id == current_user.id
            )
        )
    )
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Mark as deleted instead of actually deleting
    video.status = VideoStatus.DELETED
    
    # Update user's video count
    current_user.videos_count = max(0, current_user.videos_count - 1)
    
    await db.commit()
    
    # TODO: Schedule file cleanup task
    
    return {"message": "Video deleted successfully"}

@router.post("/{video_id}/view")
async def record_video_view(
    video_id: int,
    view_data: VideoViewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Record a video view"""
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check visibility
    if video.visibility == VideoVisibility.PRIVATE:
        if not current_user or current_user.id != video.owner_id:
            raise HTTPException(status_code=404, detail="Video not found")
    
    # Create view record
    view = VideoView(
        video_id=video_id,
        user_id=current_user.id if current_user else None,
        duration_watched=view_data.duration_watched,
        completed=view_data.completed,
        user_agent=view_data.user_agent,
        ip_address=view_data.ip_address,
        country=view_data.country,
        city=view_data.city
    )
    
    db.add(view)
    
    # Update video view count
    video.views_count += 1
    
    # Update owner's total views
    owner = await db.execute(select(User).where(User.id == video.owner_id))
    owner = owner.scalar_one()
    owner.total_views += 1
    
    await db.commit()
    
    return {"message": "View recorded successfully"}

@router.get("/{video_id}/status")
async def get_video_processing_status(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get video processing status"""
    video = await db.execute(
        select(Video).where(
            and_(
                Video.id == video_id,
                Video.owner_id == current_user.id
            )
        )
    )
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    return {
        "id": video.id,
        "status": video.status,
        "processing_progress": video.processing_progress,
        "processing_error": video.processing_error,
        "video_url": video.video_url,
        "thumbnail_url": video.thumbnail_url
    }


@router.get("/{video_id}/stream")
async def stream_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Stream video file from MinIO storage"""
    # Get video from database
    result = await db.execute(
        select(Video).where(
            and_(
                Video.id == video_id,
                Video.status == VideoStatus.READY
            )
        )
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found or not ready")
    
    # Check if video is public or user has access
    if video.visibility == VideoVisibility.PRIVATE:
        if not current_user or video.owner_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
    
    # Initialize MinIO storage
    storage = MinIOStorage()
    
    try:
        # Get video file from MinIO
        video_data = storage.get_file(settings.MINIO_VIDEO_BUCKET, video.file_path)
        
        # Create streaming response
        def iterfile():
            while True:
                chunk = video_data.read(8192)  # Read in 8KB chunks
                if not chunk:
                    break
                yield chunk
        
        # Determine content type based on file extension
        file_extension = os.path.splitext(video.file_path)[1].lower()
        content_type_map = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.avi': 'video/x-msvideo',
            '.mov': 'video/quicktime',
            '.mkv': 'video/x-matroska'
        }
        content_type = content_type_map.get(file_extension, 'video/mp4')
        
        return StreamingResponse(
            iterfile(),
            media_type=content_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Disposition": f"inline; filename=\"{video.title}.{file_extension[1:]}\""
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error streaming video: {str(e)}")
    finally:
        if 'video_data' in locals():
            video_data.close()


@router.get("/{video_id}/thumbnail")
async def get_video_thumbnail(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Serve video thumbnail from MinIO storage"""
    # Get video from database
    result = await db.execute(
        select(Video).where(Video.id == video_id)
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check if video is public or user has access
    if video.visibility == VideoVisibility.PRIVATE:
        if not current_user or video.owner_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
    
    # If no thumbnail URL is set, return 404
    if not video.thumbnail_url:
        raise HTTPException(status_code=404, detail="Thumbnail not available")
    
    # Initialize MinIO storage
    storage = MinIOStorage()
    
    try:
        # Extract object name from thumbnail URL
        # thumbnail_url format: http://minio:9000/vstream-thumbnails/object_name
        thumbnail_object_name = video.thumbnail_url.split('/')[-1]
        
        # Get thumbnail file from MinIO
        thumbnail_data = storage.get_file(settings.MINIO_THUMBNAIL_BUCKET, thumbnail_object_name)
        
        # Create streaming response
        def iterfile():
            while True:
                chunk = thumbnail_data.read(8192)  # Read in 8KB chunks
                if not chunk:
                    break
                yield chunk
        
        return StreamingResponse(
            iterfile(),
            media_type="image/jpeg",
            headers={
                "Cache-Control": "public, max-age=3600",  # Cache for 1 hour
                "Content-Disposition": f"inline; filename=\"video_{video_id}_thumbnail.jpg\""
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error serving thumbnail: {str(e)}")
    finally:
        if 'thumbnail_data' in locals():
            thumbnail_data.close()