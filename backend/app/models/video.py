from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum

from app.core.database import BaseModel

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

class Video(BaseModel):
    __tablename__ = "videos"
    
    # Basic information
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(JSON, default=list)  # List of tags
    
    # Owner
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    owner = relationship("User", back_populates="videos")
    
    # File information
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_size = Column(Integer, nullable=False)  # Size in bytes
    mime_type = Column(String(100), nullable=False)
    
    # Video metadata
    duration = Column(Float, nullable=True)  # Duration in seconds
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    fps = Column(Float, nullable=True)
    bitrate = Column(Integer, nullable=True)
    
    # Processing status
    status = Column(String(20), default=VideoStatus.UPLOADING)
    processing_progress = Column(Integer, default=0)  # 0-100
    processing_error = Column(Text, nullable=True)
    
    # URLs and paths
    video_url = Column(String(500), nullable=True)
    thumbnail_url = Column(String(500), nullable=True)
    preview_url = Column(String(500), nullable=True)  # Short preview/GIF
    
    # Processed versions (different qualities)
    processed_versions = Column(JSON, default=dict)  # {"720p": "url", "1080p": "url"}
    
    # Visibility and settings
    visibility = Column(String(20), default=VideoVisibility.PUBLIC)
    is_live = Column(Boolean, default=False)
    allow_comments = Column(Boolean, default=True)
    allow_likes = Column(Boolean, default=True)
    
    # Statistics
    views_count = Column(Integer, default=0)
    likes_count = Column(Integer, default=0)
    dislikes_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    shares_count = Column(Integer, default=0)
    
    # Timestamps
    published_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    comments = relationship("Comment", back_populates="video", cascade="all, delete-orphan")
    likes = relationship("Like", back_populates="video", cascade="all, delete-orphan")
    views = relationship("VideoView", back_populates="video", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Video(id={self.id}, title='{self.title}', owner_id={self.owner_id}, status='{self.status}')>"
    
    @property
    def is_published(self) -> bool:
        return self.published_at is not None and self.status == VideoStatus.READY
    
    @property
    def is_processing(self) -> bool:
        return self.status in [VideoStatus.UPLOADING, VideoStatus.PROCESSING]