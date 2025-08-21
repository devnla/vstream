from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user, get_current_active_user
from app.models import User, Follow, Video
from app.schemas import (
    UserProfile,
    UserList,
    UserUpdate,
    FollowCreate,
    FollowResponse,
    FollowUpdate,
)

router = APIRouter()

@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's profile"""
    return current_user

@router.put("/me", response_model=UserProfile)
async def update_current_user_profile(
    user_update: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update current user's profile"""
    # Check if username is already taken (if being updated)
    if user_update.username and user_update.username != current_user.username:
        existing_user = await db.execute(
            select(User).where(User.username == user_update.username)
        )
        if existing_user.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Username already taken")
    
    # Check if email is already taken (if being updated)
    if user_update.email and user_update.email != current_user.email:
        existing_user = await db.execute(
            select(User).where(User.email == user_update.email)
        )
        if existing_user.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already taken")
    
    # Update user fields
    update_data = user_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user, field, value)
    
    await db.commit()
    await db.refresh(current_user)
    
    return current_user

@router.get("/{user_id}", response_model=UserProfile)
async def get_user_profile(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get user profile by ID"""
    user = await db.execute(select(User).where(User.id == user_id))
    user = user.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user

@router.get("/{username}/profile", response_model=UserProfile)
async def get_user_profile_by_username(
    username: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get user profile by username"""
    user = await db.execute(select(User).where(User.username == username))
    user = user.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user

@router.get("/", response_model=List[UserList])
async def search_users(
    q: Optional[str] = Query(None, description="Search query"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", regex="^(created_at|username|followers_count|videos_count)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db)
):
    """Search users"""
    query = select(User).where(User.is_active == True)
    
    # Apply search filter
    if q:
        search_filter = or_(
            User.username.ilike(f"%{q}%"),
            User.display_name.ilike(f"%{q}%")
        )
        query = query.where(search_filter)
    
    # Apply sorting
    if sort_order == "desc":
        query = query.order_by(getattr(User, sort_by).desc())
    else:
        query = query.order_by(getattr(User, sort_by).asc())
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    result = await db.execute(query)
    users = result.scalars().all()
    
    return users

@router.post("/{user_id}/follow", response_model=FollowResponse)
async def follow_user(
    user_id: int,
    follow_data: FollowCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Follow a user"""
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    
    # Check if target user exists
    target_user = await db.execute(select(User).where(User.id == user_id))
    target_user = target_user.scalar_one_or_none()
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if already following
    existing_follow = await db.execute(
        select(Follow).where(
            and_(
                Follow.follower_id == current_user.id,
                Follow.following_id == user_id
            )
        )
    )
    
    if existing_follow.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Already following this user")
    
    # Create follow relationship
    follow = Follow(
        follower_id=current_user.id,
        following_id=user_id,
        notify_uploads=follow_data.notify_uploads,
        notify_live=follow_data.notify_live
    )
    
    db.add(follow)
    
    # Update follower/following counts
    current_user.following_count += 1
    target_user.followers_count += 1
    
    await db.commit()
    await db.refresh(follow)
    
    return follow

@router.delete("/{user_id}/follow")
async def unfollow_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Unfollow a user"""
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot unfollow yourself")
    
    # Find follow relationship
    follow = await db.execute(
        select(Follow).where(
            and_(
                Follow.follower_id == current_user.id,
                Follow.following_id == user_id
            )
        )
    )
    follow = follow.scalar_one_or_none()
    
    if not follow:
        raise HTTPException(status_code=404, detail="Not following this user")
    
    # Get target user for count update
    target_user = await db.execute(select(User).where(User.id == user_id))
    target_user = target_user.scalar_one_or_none()
    
    # Delete follow relationship
    await db.delete(follow)
    
    # Update follower/following counts
    current_user.following_count -= 1
    if target_user:
        target_user.followers_count -= 1
    
    await db.commit()
    
    return {"message": "Successfully unfollowed user"}

@router.put("/{user_id}/follow", response_model=FollowResponse)
async def update_follow_settings(
    user_id: int,
    follow_update: FollowUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update follow notification settings"""
    # Find follow relationship
    follow = await db.execute(
        select(Follow).where(
            and_(
                Follow.follower_id == current_user.id,
                Follow.following_id == user_id
            )
        )
    )
    follow = follow.scalar_one_or_none()
    
    if not follow:
        raise HTTPException(status_code=404, detail="Not following this user")
    
    # Update settings
    update_data = follow_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(follow, field, value)
    
    await db.commit()
    await db.refresh(follow)
    
    return follow

@router.get("/{user_id}/followers", response_model=List[UserList])
async def get_user_followers(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get user's followers"""
    # Check if user exists
    user = await db.execute(select(User).where(User.id == user_id))
    if not user.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get followers
    offset = (page - 1) * page_size
    query = (
        select(User)
        .join(Follow, Follow.follower_id == User.id)
        .where(Follow.following_id == user_id)
        .offset(offset)
        .limit(page_size)
    )
    
    result = await db.execute(query)
    followers = result.scalars().all()
    
    return followers

@router.get("/{user_id}/following", response_model=List[UserList])
async def get_user_following(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get users that this user is following"""
    # Check if user exists
    user = await db.execute(select(User).where(User.id == user_id))
    if not user.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get following
    offset = (page - 1) * page_size
    query = (
        select(User)
        .join(Follow, Follow.following_id == User.id)
        .where(Follow.follower_id == user_id)
        .offset(offset)
        .limit(page_size)
    )
    
    result = await db.execute(query)
    following = result.scalars().all()
    
    return following

@router.get("/{user_id}/videos", response_model=List[dict])
async def get_user_videos(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    visibility: Optional[str] = Query(None, regex="^(public|unlisted|private)$"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get user's videos"""
    # Check if user exists
    user = await db.execute(select(User).where(User.id == user_id))
    user = user.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Build query
    query = select(Video).where(Video.owner_id == user_id)
    
    # Apply visibility filter
    if current_user and current_user.id == user_id:
        # User can see their own videos with any visibility
        if visibility:
            query = query.where(Video.visibility == visibility)
    else:
        # Others can only see public videos
        query = query.where(Video.visibility == "public")
    
    # Only show ready videos
    query = query.where(Video.status == "ready")
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Video.created_at.desc()).offset(offset).limit(page_size)
    
    result = await db.execute(query)
    videos = result.scalars().all()
    
    # Convert to dict format (simplified video info)
    video_list = []
    for video in videos:
        video_dict = {
            "id": video.id,
            "title": video.title,
            "description": video.description,
            "thumbnail_url": video.thumbnail_url,
            "duration": video.duration,
            "views_count": video.views_count,
            "likes_count": video.likes_count,
            "created_at": video.created_at,
            "visibility": video.visibility
        }
        video_list.append(video_dict)
    
    return video_list