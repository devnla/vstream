from pydantic import BaseModel, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class VideoStatus(str, Enum):
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    DELETED = "deleted"

class VideoVisibility(str, Enum):
    PUBLIC = "public"
    UNLISTED = "unlisted"
    PRIVATE = "private"

class VideoCreate(BaseModel):
    title: str
    description: Optional[str] = None
    tags: Optional[List[str]] = []
    visibility: VideoVisibility = VideoVisibility.PUBLIC
    allow_comments: bool = True
    allow_likes: bool = True
    
    @validator('title')
    def validate_title(cls, v):
        if len(v.strip()) < 1:
            raise ValueError('Title cannot be empty')
        if len(v) > 255:
            raise ValueError('Title must be less than 255 characters')
        return v.strip()
    
    @validator('description')
    def validate_description(cls, v):
        if v is not None and len(v) > 5000:
            raise ValueError('Description must be less than 5000 characters')
        return v
    
    @validator('tags')
    def validate_tags(cls, v):
        if v is not None:
            if len(v) > 20:
                raise ValueError('Maximum 20 tags allowed')
            for tag in v:
                if len(tag) > 50:
                    raise ValueError('Each tag must be less than 50 characters')
        return v or []

class VideoUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    visibility: Optional[VideoVisibility] = None
    allow_comments: Optional[bool] = None
    allow_likes: Optional[bool] = None
    
    @validator('title')
    def validate_title(cls, v):
        if v is not None:
            if len(v.strip()) < 1:
                raise ValueError('Title cannot be empty')
            if len(v) > 255:
                raise ValueError('Title must be less than 255 characters')
            return v.strip()
        return v
    
    @validator('description')
    def validate_description(cls, v):
        if v is not None and len(v) > 5000:
            raise ValueError('Description must be less than 5000 characters')
        return v
    
    @validator('tags')
    def validate_tags(cls, v):
        if v is not None:
            if len(v) > 20:
                raise ValueError('Maximum 20 tags allowed')
            for tag in v:
                if len(tag) > 50:
                    raise ValueError('Each tag must be less than 50 characters')
        return v

class VideoResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    tags: List[str] = []
    owner_id: int
    owner: Dict[str, Any]  # User info
    
    # File information
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    
    # Video metadata
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    bitrate: Optional[int] = None
    
    # Processing status
    status: VideoStatus
    processing_progress: int = 0
    processing_error: Optional[str] = None
    
    # URLs
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    preview_url: Optional[str] = None
    processed_versions: Dict[str, str] = {}
    
    # Settings
    visibility: VideoVisibility
    is_live: bool = False
    allow_comments: bool = True
    allow_likes: bool = True
    
    # Statistics
    views_count: int = 0
    likes_count: int = 0
    dislikes_count: int = 0
    comments_count: int = 0
    shares_count: int = 0
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class VideoList(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    owner_id: int
    owner: Dict[str, Any]  # Basic user info
    
    duration: Optional[float] = None
    status: VideoStatus
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    
    visibility: VideoVisibility
    views_count: int = 0
    likes_count: int = 0
    comments_count: int = 0
    
    created_at: datetime
    published_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class VideoUploadResponse(BaseModel):
    id: int
    title: str
    status: VideoStatus
    processing_progress: int = 0
    upload_url: Optional[str] = None
    
    class Config:
        from_attributes = True

class VideoSearchQuery(BaseModel):
    q: Optional[str] = None  # Search query
    tags: Optional[List[str]] = None
    owner_id: Optional[int] = None
    status: Optional[VideoStatus] = None
    visibility: Optional[VideoVisibility] = None
    duration_min: Optional[int] = None  # Minimum duration in seconds
    duration_max: Optional[int] = None  # Maximum duration in seconds
    sort_by: Optional[str] = "created_at"  # created_at, views_count, likes_count, title
    sort_order: Optional[str] = "desc"  # asc, desc
    page: int = 1
    page_size: int = 20
    
    @validator('page')
    def validate_page(cls, v):
        if v < 1:
            raise ValueError('Page must be greater than 0')
        return v
    
    @validator('page_size')
    def validate_page_size(cls, v):
        if v < 1 or v > 100:
            raise ValueError('Page size must be between 1 and 100')
        return v
    
    @validator('sort_by')
    def validate_sort_by(cls, v):
        allowed_fields = ['created_at', 'views_count', 'likes_count', 'title', 'duration']
        if v not in allowed_fields:
            raise ValueError(f'Sort by must be one of: {", ".join(allowed_fields)}')
        return v
    
    @validator('sort_order')
    def validate_sort_order(cls, v):
        if v not in ['asc', 'desc']:
            raise ValueError('Sort order must be "asc" or "desc"')
        return v

class VideoSearchResponse(BaseModel):
    videos: List[VideoList]
    total: int
    page: int
    page_size: int
    total_pages: int