from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user, get_current_active_user
from app.models import User, Video, Comment, Like, Playlist, PlaylistItem, Notification
from app.schemas import (
    CommentCreate,
    CommentUpdate,
    CommentResponse,
    CommentList,
    CommentThread,
    LikeCreate,
    LikeResponse,
    LikeType,
    PlaylistCreate,
    PlaylistUpdate,
    PlaylistResponse,
    PlaylistItemCreate,
    PlaylistItemResponse,
    PlaylistWithVideos,
    NotificationResponse,
    NotificationUpdate,
    VideoVisibility,
)

router = APIRouter()

# Comment endpoints
@router.post("/videos/{video_id}/comments", response_model=CommentResponse)
async def create_comment(
    video_id: int,
    comment_data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a comment on a video"""
    # Check if video exists and allows comments
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check visibility
    if video.visibility == VideoVisibility.PRIVATE:
        if current_user.id != video.owner_id:
            raise HTTPException(status_code=404, detail="Video not found")
    
    if not video.allow_comments:
        raise HTTPException(status_code=400, detail="Comments are disabled for this video")
    
    # If replying to a comment, check if parent exists
    if comment_data.parent_id:
        parent_comment = await db.execute(
            select(Comment).where(
                and_(
                    Comment.id == comment_data.parent_id,
                    Comment.video_id == video_id
                )
            )
        )
        if not parent_comment.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Parent comment not found")
    
    # Create comment
    comment = Comment(
        content=comment_data.content,
        video_id=video_id,
        user_id=current_user.id,
        parent_id=comment_data.parent_id
    )
    
    db.add(comment)
    
    # Update video comment count
    video.comments_count += 1
    
    # Update parent comment reply count if this is a reply
    if comment_data.parent_id:
        parent_comment = await db.execute(
            select(Comment).where(Comment.id == comment_data.parent_id)
        )
        parent_comment = parent_comment.scalar_one()
        parent_comment.replies_count += 1
    
    await db.commit()
    await db.refresh(comment)
    
    # Get user info for response
    user_info = {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "avatar_url": current_user.avatar_url,
        "is_verified": current_user.is_verified
    }
    
    return CommentResponse(
        id=comment.id,
        content=comment.content,
        video_id=comment.video_id,
        user_id=comment.user_id,
        user=user_info,
        parent_id=comment.parent_id,
        likes_count=comment.likes_count,
        dislikes_count=comment.dislikes_count,
        replies_count=comment.replies_count,
        user_like_status=None,
        created_at=comment.created_at,
        updated_at=comment.updated_at
    )

@router.get("/videos/{video_id}/comments", response_model=List[CommentThread])
async def get_video_comments(
    video_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", regex="^(created_at|likes_count)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get comments for a video"""
    # Check if video exists
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check visibility
    if video.visibility == VideoVisibility.PRIVATE:
        if not current_user or current_user.id != video.owner_id:
            raise HTTPException(status_code=404, detail="Video not found")
    
    # Get top-level comments (no parent)
    query = select(Comment).where(
        and_(
            Comment.video_id == video_id,
            Comment.parent_id.is_(None)
        )
    )
    
    # Apply sorting
    if sort_order == "desc":
        query = query.order_by(desc(getattr(Comment, sort_by)))
    else:
        query = query.order_by(asc(getattr(Comment, sort_by)))
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    result = await db.execute(query)
    comments = result.scalars().all()
    
    # Build comment threads
    comment_threads = []
    for comment in comments:
        # Get user info
        user = await db.execute(select(User).where(User.id == comment.user_id))
        user = user.scalar_one()
        
        user_info = {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "avatar_url": user.avatar_url,
            "is_verified": user.is_verified
        }
        
        # Get user's like status for this comment
        user_like_status = None
        if current_user:
            like = await db.execute(
                select(Like).where(
                    and_(
                        Like.comment_id == comment.id,
                        Like.user_id == current_user.id
                    )
                )
            )
            like = like.scalar_one_or_none()
            if like:
                user_like_status = like.like_type
        
        comment_response = CommentResponse(
            id=comment.id,
            content=comment.content,
            video_id=comment.video_id,
            user_id=comment.user_id,
            user=user_info,
            parent_id=comment.parent_id,
            likes_count=comment.likes_count,
            dislikes_count=comment.dislikes_count,
            replies_count=comment.replies_count,
            user_like_status=user_like_status,
            created_at=comment.created_at,
            updated_at=comment.updated_at
        )
        
        # Get some replies (limit to 3 for initial load)
        replies_query = select(Comment).where(
            Comment.parent_id == comment.id
        ).order_by(Comment.created_at.asc()).limit(3)
        
        replies_result = await db.execute(replies_query)
        replies = replies_result.scalars().all()
        
        reply_responses = []
        for reply in replies:
            reply_user = await db.execute(select(User).where(User.id == reply.user_id))
            reply_user = reply_user.scalar_one()
            
            reply_user_info = {
                "id": reply_user.id,
                "username": reply_user.username,
                "display_name": reply_user.display_name,
                "avatar_url": reply_user.avatar_url,
                "is_verified": reply_user.is_verified
            }
            
            # Get user's like status for this reply
            reply_like_status = None
            if current_user:
                reply_like = await db.execute(
                    select(Like).where(
                        and_(
                            Like.comment_id == reply.id,
                            Like.user_id == current_user.id
                        )
                    )
                )
                reply_like = reply_like.scalar_one_or_none()
                if reply_like:
                    reply_like_status = reply_like.like_type
            
            reply_response = CommentResponse(
                id=reply.id,
                content=reply.content,
                video_id=reply.video_id,
                user_id=reply.user_id,
                user=reply_user_info,
                parent_id=reply.parent_id,
                likes_count=reply.likes_count,
                dislikes_count=reply.dislikes_count,
                replies_count=reply.replies_count,
                user_like_status=reply_like_status,
                created_at=reply.created_at,
                updated_at=reply.updated_at
            )
            reply_responses.append(reply_response)
        
        comment_thread = CommentThread(
            comment=comment_response,
            replies=reply_responses,
            total_replies=comment.replies_count,
            has_more_replies=comment.replies_count > 3
        )
        comment_threads.append(comment_thread)
    
    return comment_threads

@router.put("/comments/{comment_id}", response_model=CommentResponse)
async def update_comment(
    comment_id: int,
    comment_update: CommentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update a comment"""
    comment = await db.execute(
        select(Comment).where(
            and_(
                Comment.id == comment_id,
                Comment.user_id == current_user.id
            )
        )
    )
    comment = comment.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    # Update comment
    comment.content = comment_update.content
    
    await db.commit()
    await db.refresh(comment)
    
    # Get user info for response
    user_info = {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "avatar_url": current_user.avatar_url,
        "is_verified": current_user.is_verified
    }
    
    return CommentResponse(
        id=comment.id,
        content=comment.content,
        video_id=comment.video_id,
        user_id=comment.user_id,
        user=user_info,
        parent_id=comment.parent_id,
        likes_count=comment.likes_count,
        dislikes_count=comment.dislikes_count,
        replies_count=comment.replies_count,
        user_like_status=None,
        created_at=comment.created_at,
        updated_at=comment.updated_at
    )

@router.delete("/comments/{comment_id}")
async def delete_comment(
    comment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a comment"""
    comment = await db.execute(
        select(Comment).where(
            and_(
                Comment.id == comment_id,
                Comment.user_id == current_user.id
            )
        )
    )
    comment = comment.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    # Get video to update comment count
    video = await db.execute(select(Video).where(Video.id == comment.video_id))
    video = video.scalar_one()
    
    # Update parent comment reply count if this is a reply
    if comment.parent_id:
        parent_comment = await db.execute(
            select(Comment).where(Comment.id == comment.parent_id)
        )
        parent_comment = parent_comment.scalar_one_or_none()
        if parent_comment:
            parent_comment.replies_count = max(0, parent_comment.replies_count - 1)
    
    # Delete comment
    await db.delete(comment)
    
    # Update video comment count
    video.comments_count = max(0, video.comments_count - 1)
    
    await db.commit()
    
    return {"message": "Comment deleted successfully"}

# Like endpoints
@router.post("/videos/{video_id}/like", response_model=LikeResponse)
async def like_video(
    video_id: int,
    like_data: LikeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Like or dislike a video"""
    # Check if video exists
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    if not video.allow_likes:
        raise HTTPException(status_code=400, detail="Likes are disabled for this video")
    
    # Check if user already liked/disliked this video
    existing_like = await db.execute(
        select(Like).where(
            and_(
                Like.video_id == video_id,
                Like.user_id == current_user.id
            )
        )
    )
    existing_like = existing_like.scalar_one_or_none()
    
    if existing_like:
        # Update existing like
        old_type = existing_like.like_type
        existing_like.like_type = like_data.like_type
        
        # Update video counts
        if old_type == LikeType.LIKE:
            video.likes_count = max(0, video.likes_count - 1)
        else:
            video.dislikes_count = max(0, video.dislikes_count - 1)
        
        if like_data.like_type == LikeType.LIKE:
            video.likes_count += 1
        else:
            video.dislikes_count += 1
        
        await db.commit()
        await db.refresh(existing_like)
        
        return existing_like
    else:
        # Create new like
        like = Like(
            video_id=video_id,
            user_id=current_user.id,
            like_type=like_data.like_type
        )
        
        db.add(like)
        
        # Update video counts
        if like_data.like_type == LikeType.LIKE:
            video.likes_count += 1
        else:
            video.dislikes_count += 1
        
        await db.commit()
        await db.refresh(like)
        
        return like

@router.delete("/videos/{video_id}/like")
async def unlike_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Remove like/dislike from a video"""
    like = await db.execute(
        select(Like).where(
            and_(
                Like.video_id == video_id,
                Like.user_id == current_user.id
            )
        )
    )
    like = like.scalar_one_or_none()
    
    if not like:
        raise HTTPException(status_code=404, detail="Like not found")
    
    # Get video to update counts
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one()
    
    # Update video counts
    if like.like_type == LikeType.LIKE:
        video.likes_count = max(0, video.likes_count - 1)
    else:
        video.dislikes_count = max(0, video.dislikes_count - 1)
    
    # Delete like
    await db.delete(like)
    
    await db.commit()
    
    return {"message": "Like removed successfully"}

@router.post("/comments/{comment_id}/like", response_model=LikeResponse)
async def like_comment(
    comment_id: int,
    like_data: LikeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Like or dislike a comment"""
    # Check if comment exists
    comment = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = comment.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    # Check if user already liked/disliked this comment
    existing_like = await db.execute(
        select(Like).where(
            and_(
                Like.comment_id == comment_id,
                Like.user_id == current_user.id
            )
        )
    )
    existing_like = existing_like.scalar_one_or_none()
    
    if existing_like:
        # Update existing like
        old_type = existing_like.like_type
        existing_like.like_type = like_data.like_type
        
        # Update comment counts
        if old_type == LikeType.LIKE:
            comment.likes_count = max(0, comment.likes_count - 1)
        else:
            comment.dislikes_count = max(0, comment.dislikes_count - 1)
        
        if like_data.like_type == LikeType.LIKE:
            comment.likes_count += 1
        else:
            comment.dislikes_count += 1
        
        await db.commit()
        await db.refresh(existing_like)
        
        return existing_like
    else:
        # Create new like
        like = Like(
            comment_id=comment_id,
            user_id=current_user.id,
            like_type=like_data.like_type
        )
        
        db.add(like)
        
        # Update comment counts
        if like_data.like_type == LikeType.LIKE:
            comment.likes_count += 1
        else:
            comment.dislikes_count += 1
        
        await db.commit()
        await db.refresh(like)
        
        return like

@router.delete("/comments/{comment_id}/like")
async def unlike_comment(
    comment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Remove like/dislike from a comment"""
    like = await db.execute(
        select(Like).where(
            and_(
                Like.comment_id == comment_id,
                Like.user_id == current_user.id
            )
        )
    )
    like = like.scalar_one_or_none()
    
    if not like:
        raise HTTPException(status_code=404, detail="Like not found")
    
    # Get comment to update counts
    comment = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = comment.scalar_one()
    
    # Update comment counts
    if like.like_type == LikeType.LIKE:
        comment.likes_count = max(0, comment.likes_count - 1)
    else:
        comment.dislikes_count = max(0, comment.dislikes_count - 1)
    
    # Delete like
    await db.delete(like)
    
    await db.commit()
    
    return {"message": "Like removed successfully"}

# Playlist endpoints
@router.post("/playlists", response_model=PlaylistResponse)
async def create_playlist(
    playlist_data: PlaylistCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new playlist"""
    playlist = Playlist(
        name=playlist_data.name,
        description=playlist_data.description,
        user_id=current_user.id,
        is_public=playlist_data.is_public
    )
    
    db.add(playlist)
    await db.commit()
    await db.refresh(playlist)
    
    # Get user info for response
    user_info = {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "avatar_url": current_user.avatar_url,
        "is_verified": current_user.is_verified
    }
    
    return PlaylistResponse(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        user_id=playlist.user_id,
        user=user_info,
        is_public=playlist.is_public,
        videos_count=playlist.videos_count,
        total_duration=playlist.total_duration,
        created_at=playlist.created_at,
        updated_at=playlist.updated_at
    )

@router.get("/playlists/{playlist_id}", response_model=PlaylistWithVideos)
async def get_playlist(
    playlist_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get playlist with videos"""
    playlist = await db.execute(select(Playlist).where(Playlist.id == playlist_id))
    playlist = playlist.scalar_one_or_none()
    
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    # Check visibility
    if not playlist.is_public:
        if not current_user or current_user.id != playlist.user_id:
            raise HTTPException(status_code=404, detail="Playlist not found")
    
    # Get playlist items with video info
    items_query = (
        select(PlaylistItem)
        .where(PlaylistItem.playlist_id == playlist_id)
        .order_by(PlaylistItem.position.asc())
    )
    
    items_result = await db.execute(items_query)
    items = items_result.scalars().all()
    
    # Build video list
    video_items = []
    for item in items:
        video = await db.execute(select(Video).where(Video.id == item.video_id))
        video = video.scalar_one_or_none()
        
        if video and video.status == "ready":
            # Check video visibility
            if video.visibility == VideoVisibility.PRIVATE:
                if not current_user or current_user.id != video.owner_id:
                    continue
            
            video_info = {
                "id": video.id,
                "title": video.title,
                "description": video.description,
                "thumbnail_url": video.thumbnail_url,
                "duration": video.duration,
                "views_count": video.views_count,
                "owner_id": video.owner_id
            }
            
            video_item = PlaylistItemResponse(
                id=item.id,
                playlist_id=item.playlist_id,
                video_id=item.video_id,
                video=video_info,
                position=item.position,
                added_at=item.added_at
            )
            video_items.append(video_item)
    
    # Get user info
    user = await db.execute(select(User).where(User.id == playlist.user_id))
    user = user.scalar_one()
    
    user_info = {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
        "is_verified": user.is_verified
    }
    
    return PlaylistWithVideos(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        user_id=playlist.user_id,
        user=user_info,
        is_public=playlist.is_public,
        videos_count=len(video_items),
        total_duration=playlist.total_duration,
        created_at=playlist.created_at,
        updated_at=playlist.updated_at,
        videos=video_items
    )

@router.post("/playlists/{playlist_id}/videos", response_model=PlaylistItemResponse)
async def add_video_to_playlist(
    playlist_id: int,
    item_data: PlaylistItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Add a video to a playlist"""
    # Check if playlist exists and user owns it
    playlist = await db.execute(
        select(Playlist).where(
            and_(
                Playlist.id == playlist_id,
                Playlist.user_id == current_user.id
            )
        )
    )
    playlist = playlist.scalar_one_or_none()
    
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    # Check if video exists
    video = await db.execute(select(Video).where(Video.id == item_data.video_id))
    video = video.scalar_one_or_none()
    
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Check if video is already in playlist
    existing_item = await db.execute(
        select(PlaylistItem).where(
            and_(
                PlaylistItem.playlist_id == playlist_id,
                PlaylistItem.video_id == item_data.video_id
            )
        )
    )
    
    if existing_item.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Video already in playlist")
    
    # Determine position
    if item_data.position is None:
        # Add to end
        max_position = await db.execute(
            select(func.max(PlaylistItem.position))
            .where(PlaylistItem.playlist_id == playlist_id)
        )
        max_pos = max_position.scalar() or 0
        position = max_pos + 1
    else:
        position = item_data.position
        # Shift other items if necessary
        await db.execute(
            PlaylistItem.__table__.update()
            .where(
                and_(
                    PlaylistItem.playlist_id == playlist_id,
                    PlaylistItem.position >= position
                )
            )
            .values(position=PlaylistItem.position + 1)
        )
    
    # Create playlist item
    item = PlaylistItem(
        playlist_id=playlist_id,
        video_id=item_data.video_id,
        position=position
    )
    
    db.add(item)
    
    # Update playlist counts
    playlist.videos_count += 1
    if video.duration:
        playlist.total_duration += int(video.duration)
    
    await db.commit()
    await db.refresh(item)
    
    # Get video info for response
    video_info = {
        "id": video.id,
        "title": video.title,
        "description": video.description,
        "thumbnail_url": video.thumbnail_url,
        "duration": video.duration,
        "views_count": video.views_count,
        "owner_id": video.owner_id
    }
    
    return PlaylistItemResponse(
        id=item.id,
        playlist_id=item.playlist_id,
        video_id=item.video_id,
        video=video_info,
        position=item.position,
        added_at=item.added_at
    )

@router.delete("/playlists/{playlist_id}/videos/{video_id}")
async def remove_video_from_playlist(
    playlist_id: int,
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Remove a video from a playlist"""
    # Check if playlist exists and user owns it
    playlist = await db.execute(
        select(Playlist).where(
            and_(
                Playlist.id == playlist_id,
                Playlist.user_id == current_user.id
            )
        )
    )
    playlist = playlist.scalar_one_or_none()
    
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    # Find playlist item
    item = await db.execute(
        select(PlaylistItem).where(
            and_(
                PlaylistItem.playlist_id == playlist_id,
                PlaylistItem.video_id == video_id
            )
        )
    )
    item = item.scalar_one_or_none()
    
    if not item:
        raise HTTPException(status_code=404, detail="Video not in playlist")
    
    # Get video for duration update
    video = await db.execute(select(Video).where(Video.id == video_id))
    video = video.scalar_one_or_none()
    
    # Delete item
    await db.delete(item)
    
    # Update playlist counts
    playlist.videos_count = max(0, playlist.videos_count - 1)
    if video and video.duration:
        playlist.total_duration = max(0, playlist.total_duration - int(video.duration))
    
    await db.commit()
    
    return {"message": "Video removed from playlist successfully"}