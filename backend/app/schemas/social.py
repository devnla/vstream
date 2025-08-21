from pydantic import BaseModel, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class LikeType(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"

class NotificationType(str, Enum):
    VIDEO_UPLOAD = "video_upload"
    LIVE_STREAM = "live_stream"
    COMMENT = "comment"
    LIKE = "like"
    FOLLOW = "follow"
    MENTION = "mention"

# Comment Schemas
class CommentCreate(BaseModel):
    content: str
    parent_id: Optional[int] = None  # For replies
    
    @validator('content')
    def validate_content(cls, v):
        if len(v.strip()) < 1:
            raise ValueError('Comment cannot be empty')
        if len(v) > 2000:
            raise ValueError('Comment must be less than 2000 characters')
        return v.strip()

class CommentUpdate(BaseModel):
    content: str
    
    @validator('content')
    def validate_content(cls, v):
        if len(v.strip()) < 1:
            raise ValueError('Comment cannot be empty')
        if len(v) > 2000:
            raise ValueError('Comment must be less than 2000 characters')
        return v.strip()

class CommentResponse(BaseModel):
    id: int
    content: str
    video_id: int
    user_id: int
    user: Dict[str, Any]  # User info
    parent_id: Optional[int] = None
    
    # Statistics
    likes_count: int = 0
    dislikes_count: int = 0
    replies_count: int = 0
    
    # User interaction status
    user_like_status: Optional[LikeType] = None
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class CommentList(BaseModel):
    id: int
    content: str
    user_id: int
    user: Dict[str, Any]  # Basic user info
    parent_id: Optional[int] = None
    
    likes_count: int = 0
    replies_count: int = 0
    user_like_status: Optional[LikeType] = None
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class CommentThread(BaseModel):
    comment: CommentResponse
    replies: List[CommentResponse] = []
    total_replies: int = 0
    has_more_replies: bool = False

# Like Schemas
class LikeCreate(BaseModel):
    like_type: LikeType = LikeType.LIKE

class LikeResponse(BaseModel):
    id: int
    user_id: int
    video_id: Optional[int] = None
    comment_id: Optional[int] = None
    like_type: LikeType
    created_at: datetime
    
    class Config:
        from_attributes = True

# Follow Schemas
class FollowCreate(BaseModel):
    notify_uploads: bool = True
    notify_live: bool = True

class FollowResponse(BaseModel):
    id: int
    follower_id: int
    following_id: int
    notify_uploads: bool
    notify_live: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class FollowUpdate(BaseModel):
    notify_uploads: Optional[bool] = None
    notify_live: Optional[bool] = None

# Playlist Schemas
class PlaylistCreate(BaseModel):
    name: str
    description: Optional[str] = None
    is_public: bool = True
    
    @validator('name')
    def validate_name(cls, v):
        if len(v.strip()) < 1:
            raise ValueError('Playlist name cannot be empty')
        if len(v) > 255:
            raise ValueError('Playlist name must be less than 255 characters')
        return v.strip()
    
    @validator('description')
    def validate_description(cls, v):
        if v is not None and len(v) > 1000:
            raise ValueError('Description must be less than 1000 characters')
        return v

class PlaylistUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_public: Optional[bool] = None
    
    @validator('name')
    def validate_name(cls, v):
        if v is not None:
            if len(v.strip()) < 1:
                raise ValueError('Playlist name cannot be empty')
            if len(v) > 255:
                raise ValueError('Playlist name must be less than 255 characters')
            return v.strip()
        return v
    
    @validator('description')
    def validate_description(cls, v):
        if v is not None and len(v) > 1000:
            raise ValueError('Description must be less than 1000 characters')
        return v

class PlaylistResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    user_id: int
    user: Dict[str, Any]  # User info
    is_public: bool
    videos_count: int = 0
    total_duration: int = 0  # Total duration in seconds
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class PlaylistItemCreate(BaseModel):
    video_id: int
    position: Optional[int] = None  # If not provided, add to end

class PlaylistItemResponse(BaseModel):
    id: int
    playlist_id: int
    video_id: int
    video: Dict[str, Any]  # Video info
    position: int
    added_at: datetime
    
    class Config:
        from_attributes = True

class PlaylistWithVideos(PlaylistResponse):
    videos: List[PlaylistItemResponse] = []

# Notification Schemas
class NotificationResponse(BaseModel):
    id: int
    user_id: int
    type: NotificationType
    title: str
    message: str
    data: Dict[str, Any] = {}  # Additional data (video_id, user_id, etc.)
    is_read: bool = False
    created_at: datetime
    
    class Config:
        from_attributes = True

class NotificationUpdate(BaseModel):
    is_read: bool

# Analytics Schemas
class VideoViewCreate(BaseModel):
    duration_watched: Optional[int] = None  # Seconds watched
    completed: bool = False
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None

class VideoAnalytics(BaseModel):
    video_id: int
    total_views: int
    unique_views: int
    total_watch_time: int  # Total seconds watched
    average_view_duration: float
    completion_rate: float  # Percentage of viewers who completed the video
    
    # Demographics
    top_countries: List[Dict[str, Any]] = []
    top_cities: List[Dict[str, Any]] = []
    
    # Time-based analytics
    views_by_day: List[Dict[str, Any]] = []
    views_by_hour: List[Dict[str, Any]] = []
    
    class Config:
        from_attributes = True

# Search and Filter Schemas
class SocialSearchQuery(BaseModel):
    q: Optional[str] = None
    user_id: Optional[int] = None
    video_id: Optional[int] = None
    sort_by: Optional[str] = "created_at"
    sort_order: Optional[str] = "desc"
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
    
    @validator('sort_order')
    def validate_sort_order(cls, v):
        if v not in ['asc', 'desc']:
            raise ValueError('Sort order must be "asc" or "desc"')
        return v