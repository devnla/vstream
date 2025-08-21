from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import BaseModel

class Comment(BaseModel):
    __tablename__ = "comments"
    
    content = Column(Text, nullable=False)
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user = relationship("User", back_populates="comments")
    
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    video = relationship("Video", back_populates="comments")
    
    # Reply functionality
    parent_id = Column(Integer, ForeignKey("comments.id"), nullable=True)
    parent = relationship("Comment", remote_side="Comment.id", back_populates="replies")
    replies = relationship("Comment", back_populates="parent", cascade="all, delete-orphan")
    
    # Statistics
    likes_count = Column(Integer, default=0)
    replies_count = Column(Integer, default=0)
    
    # Status
    is_edited = Column(Boolean, default=False)
    is_pinned = Column(Boolean, default=False)
    
    def __repr__(self):
        return f"<Comment(id={self.id}, user_id={self.user_id}, video_id={self.video_id})>"

class Like(BaseModel):
    __tablename__ = "likes"
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user = relationship("User", back_populates="likes")
    
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=True)
    video = relationship("Video", back_populates="likes")
    
    comment_id = Column(Integer, ForeignKey("comments.id"), nullable=True)
    comment = relationship("Comment")
    
    # Like type (like/dislike)
    is_like = Column(Boolean, default=True)  # True for like, False for dislike
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('user_id', 'video_id', name='unique_user_video_like'),
        UniqueConstraint('user_id', 'comment_id', name='unique_user_comment_like'),
    )
    
    def __repr__(self):
        return f"<Like(id={self.id}, user_id={self.user_id}, video_id={self.video_id}, is_like={self.is_like})>"

class Follow(BaseModel):
    __tablename__ = "follows"
    
    # Relationships
    follower_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    follower = relationship("User", foreign_keys=[follower_id], back_populates="following")
    
    following_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    following = relationship("User", foreign_keys=[following_id], back_populates="followers")
    
    # Notification settings
    notify_uploads = Column(Boolean, default=True)
    notify_live = Column(Boolean, default=True)
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('follower_id', 'following_id', name='unique_follow'),
    )
    
    def __repr__(self):
        return f"<Follow(id={self.id}, follower_id={self.follower_id}, following_id={self.following_id})>"

class VideoView(BaseModel):
    __tablename__ = "video_views"
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Nullable for anonymous views
    user = relationship("User")
    
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    video = relationship("Video", back_populates="views")
    
    # View metadata
    ip_address = Column(String(45), nullable=True)  # IPv4 or IPv6
    user_agent = Column(String(500), nullable=True)
    referrer = Column(String(500), nullable=True)
    
    # View duration and progress
    watch_duration = Column(Integer, default=0)  # Seconds watched
    completion_percentage = Column(Integer, default=0)  # 0-100
    
    # Geographic data (optional)
    country = Column(String(2), nullable=True)  # ISO country code
    city = Column(String(100), nullable=True)
    
    def __repr__(self):
        return f"<VideoView(id={self.id}, user_id={self.user_id}, video_id={self.video_id})>"

class Playlist(BaseModel):
    __tablename__ = "playlists"
    
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    
    # Owner
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    owner = relationship("User")
    
    # Settings
    is_public = Column(Boolean, default=True)
    
    # Statistics
    videos_count = Column(Integer, default=0)
    
    # Relationships
    items = relationship("PlaylistItem", back_populates="playlist", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Playlist(id={self.id}, name='{self.name}', owner_id={self.owner_id})>"

class PlaylistItem(BaseModel):
    __tablename__ = "playlist_items"
    
    # Relationships
    playlist_id = Column(Integer, ForeignKey("playlists.id"), nullable=False)
    playlist = relationship("Playlist", back_populates="items")
    
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    video = relationship("Video")
    
    # Order in playlist
    position = Column(Integer, nullable=False)
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('playlist_id', 'video_id', name='unique_playlist_video'),
        UniqueConstraint('playlist_id', 'position', name='unique_playlist_position'),
    )
    
    def __repr__(self):
        return f"<PlaylistItem(id={self.id}, playlist_id={self.playlist_id}, video_id={self.video_id}, position={self.position})>"

class Notification(BaseModel):
    __tablename__ = "notifications"
    
    # Recipient
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user = relationship("User", foreign_keys=[user_id])
    
    # Notification content
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50), nullable=False)  # 'like', 'comment', 'follow', 'upload'
    
    # Related entities
    related_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    related_user = relationship("User", foreign_keys=[related_user_id])
    
    related_video_id = Column(Integer, ForeignKey("videos.id"), nullable=True)
    related_video = relationship("Video")
    
    # Status
    is_read = Column(Boolean, default=False)
    
    def __repr__(self):
        return f"<Notification(id={self.id}, user_id={self.user_id}, type='{self.notification_type}', is_read={self.is_read})>"