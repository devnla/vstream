from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from typing import List, Optional, Dict, Any
import json
import uuid
from datetime import datetime, timedelta

from app.core.database import get_db
from app.core.security import get_current_user, get_current_active_user
from app.models import User, Video, VideoStatus, VideoVisibility
from app.schemas import VideoCreate, VideoResponse

router = APIRouter()

# In-memory storage for active streams and connections
# In production, use Redis or similar distributed storage
active_streams: Dict[str, Dict[str, Any]] = {}
stream_connections: Dict[str, List[WebSocket]] = {}
chat_connections: Dict[str, List[Dict[str, Any]]] = {}

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.stream_viewers: Dict[str, List[WebSocket]] = {}
        self.chat_participants: Dict[str, List[Dict[str, Any]]] = {}
    
    async def connect(self, websocket: WebSocket, stream_id: str, user: Optional[User] = None):
        await websocket.accept()
        self.active_connections.append(websocket)
        
        if stream_id not in self.stream_viewers:
            self.stream_viewers[stream_id] = []
        self.stream_viewers[stream_id].append(websocket)
        
        if stream_id not in self.chat_participants:
            self.chat_participants[stream_id] = []
        
        if user:
            self.chat_participants[stream_id].append({
                "websocket": websocket,
                "user": user,
                "joined_at": datetime.utcnow()
            })
    
    def disconnect(self, websocket: WebSocket, stream_id: str):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        
        if stream_id in self.stream_viewers and websocket in self.stream_viewers[stream_id]:
            self.stream_viewers[stream_id].remove(websocket)
        
        if stream_id in self.chat_participants:
            self.chat_participants[stream_id] = [
                participant for participant in self.chat_participants[stream_id]
                if participant["websocket"] != websocket
            ]
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)
    
    async def broadcast_to_stream(self, message: str, stream_id: str):
        if stream_id in self.stream_viewers:
            for connection in self.stream_viewers[stream_id]:
                try:
                    await connection.send_text(message)
                except:
                    # Remove dead connections
                    self.stream_viewers[stream_id].remove(connection)
    
    async def broadcast_chat_message(self, message: Dict[str, Any], stream_id: str):
        if stream_id in self.chat_participants:
            message_json = json.dumps(message)
            for participant in self.chat_participants[stream_id]:
                try:
                    await participant["websocket"].send_text(message_json)
                except:
                    # Remove dead connections
                    self.chat_participants[stream_id] = [
                        p for p in self.chat_participants[stream_id]
                        if p["websocket"] != participant["websocket"]
                    ]
    
    def get_viewer_count(self, stream_id: str) -> int:
        return len(self.stream_viewers.get(stream_id, []))
    
    def get_chat_participants(self, stream_id: str) -> List[Dict[str, Any]]:
        participants = self.chat_participants.get(stream_id, [])
        return [
            {
                "user_id": p["user"].id,
                "username": p["user"].username,
                "display_name": p["user"].display_name,
                "avatar_url": p["user"].avatar_url,
                "is_verified": p["user"].is_verified,
                "joined_at": p["joined_at"].isoformat()
            }
            for p in participants if "user" in p
        ]

manager = ConnectionManager()

@router.post("/streams/start")
async def start_live_stream(
    stream_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Start a live stream"""
    # Generate unique stream ID
    stream_id = str(uuid.uuid4())
    
    # Create video record for the live stream
    video = Video(
        title=stream_data.get("title", "Live Stream"),
        description=stream_data.get("description", ""),
        tags=stream_data.get("tags", []),
        owner_id=current_user.id,
        status=VideoStatus.READY,  # Live streams are immediately ready
        visibility=stream_data.get("visibility", VideoVisibility.PUBLIC),
        allow_comments=stream_data.get("allow_comments", True),
        allow_likes=stream_data.get("allow_likes", True),
        is_live=True
    )
    
    db.add(video)
    await db.commit()
    await db.refresh(video)
    
    # Store stream info
    active_streams[stream_id] = {
        "id": stream_id,
        "video_id": video.id,
        "streamer_id": current_user.id,
        "title": video.title,
        "description": video.description,
        "started_at": datetime.utcnow(),
        "viewer_count": 0,
        "status": "live",
        "rtmp_url": f"rtmp://localhost:1935/live/{stream_id}",
        "stream_key": str(uuid.uuid4())
    }
    
    return {
        "stream_id": stream_id,
        "video_id": video.id,
        "rtmp_url": active_streams[stream_id]["rtmp_url"],
        "stream_key": active_streams[stream_id]["stream_key"],
        "status": "live",
        "message": "Live stream started successfully"
    }

@router.post("/streams/{stream_id}/stop")
async def stop_live_stream(
    stream_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Stop a live stream"""
    if stream_id not in active_streams:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    stream = active_streams[stream_id]
    
    # Check if user owns the stream
    if stream["streamer_id"] != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to stop this stream")
    
    # Update stream status
    stream["status"] = "ended"
    stream["ended_at"] = datetime.utcnow()
    
    # Update video record
    video = await db.execute(select(Video).where(Video.id == stream["video_id"]))
    video = video.scalar_one_or_none()
    
    if video:
        video.is_live = False
        video.duration = int((stream["ended_at"] - stream["started_at"]).total_seconds())
        await db.commit()
    
    # Notify all viewers that stream has ended
    await manager.broadcast_to_stream(
        json.dumps({
            "type": "stream_ended",
            "message": "Stream has ended",
            "timestamp": datetime.utcnow().isoformat()
        }),
        stream_id
    )
    
    # Clean up
    del active_streams[stream_id]
    
    return {"message": "Stream stopped successfully"}

@router.get("/streams")
async def get_live_streams(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db)
):
    """Get list of active live streams"""
    # Get live streams from active_streams
    live_streams = []
    
    for stream_id, stream_data in active_streams.items():
        if stream_data["status"] == "live":
            # Get streamer info
            streamer = await db.execute(
                select(User).where(User.id == stream_data["streamer_id"])
            )
            streamer = streamer.scalar_one_or_none()
            
            if streamer:
                stream_info = {
                    "stream_id": stream_id,
                    "video_id": stream_data["video_id"],
                    "title": stream_data["title"],
                    "description": stream_data["description"],
                    "streamer": {
                        "id": streamer.id,
                        "username": streamer.username,
                        "display_name": streamer.display_name,
                        "avatar_url": streamer.avatar_url,
                        "is_verified": streamer.is_verified
                    },
                    "viewer_count": manager.get_viewer_count(stream_id),
                    "started_at": stream_data["started_at"].isoformat(),
                    "status": stream_data["status"]
                }
                live_streams.append(stream_info)
    
    # Apply pagination
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_streams = live_streams[start_idx:end_idx]
    
    return {
        "streams": paginated_streams,
        "total": len(live_streams),
        "page": page,
        "page_size": page_size,
        "total_pages": (len(live_streams) + page_size - 1) // page_size
    }

@router.get("/streams/{stream_id}")
async def get_stream_info(
    stream_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get information about a specific stream"""
    if stream_id not in active_streams:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    stream_data = active_streams[stream_id]
    
    # Get streamer info
    streamer = await db.execute(
        select(User).where(User.id == stream_data["streamer_id"])
    )
    streamer = streamer.scalar_one_or_none()
    
    if not streamer:
        raise HTTPException(status_code=404, detail="Streamer not found")
    
    return {
        "stream_id": stream_id,
        "video_id": stream_data["video_id"],
        "title": stream_data["title"],
        "description": stream_data["description"],
        "streamer": {
            "id": streamer.id,
            "username": streamer.username,
            "display_name": streamer.display_name,
            "avatar_url": streamer.avatar_url,
            "is_verified": streamer.is_verified
        },
        "viewer_count": manager.get_viewer_count(stream_id),
        "chat_participants": manager.get_chat_participants(stream_id),
        "started_at": stream_data["started_at"].isoformat(),
        "status": stream_data["status"]
    }

@router.websocket("/streams/{stream_id}/ws")
async def websocket_stream_endpoint(
    websocket: WebSocket,
    stream_id: str,
    db: AsyncSession = Depends(get_db)
):
    """WebSocket endpoint for live stream viewing"""
    if stream_id not in active_streams:
        await websocket.close(code=4004, reason="Stream not found")
        return
    
    await manager.connect(websocket, stream_id)
    
    try:
        # Send initial stream info
        stream_info = {
            "type": "stream_info",
            "stream_id": stream_id,
            "viewer_count": manager.get_viewer_count(stream_id),
            "status": active_streams[stream_id]["status"]
        }
        await manager.send_personal_message(json.dumps(stream_info), websocket)
        
        # Broadcast viewer count update
        viewer_update = {
            "type": "viewer_count_update",
            "viewer_count": manager.get_viewer_count(stream_id)
        }
        await manager.broadcast_to_stream(json.dumps(viewer_update), stream_id)
        
        while True:
            # Keep connection alive and handle any incoming messages
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # Handle different message types
            if message.get("type") == "ping":
                await manager.send_personal_message(
                    json.dumps({"type": "pong"}), websocket
                )
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, stream_id)
        
        # Broadcast updated viewer count
        viewer_update = {
            "type": "viewer_count_update",
            "viewer_count": manager.get_viewer_count(stream_id)
        }
        await manager.broadcast_to_stream(json.dumps(viewer_update), stream_id)

@router.websocket("/streams/{stream_id}/chat")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    stream_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    """WebSocket endpoint for live stream chat"""
    if stream_id not in active_streams:
        await websocket.close(code=4004, reason="Stream not found")
        return
    
    # Authenticate user
    try:
        from app.core.security import verify_token
        payload = verify_token(token)
        user_id = payload.get("sub")
        
        user = await db.execute(select(User).where(User.id == int(user_id)))
        user = user.scalar_one_or_none()
        
        if not user or not user.is_active:
            await websocket.close(code=4001, reason="Authentication failed")
            return
    
    except Exception:
        await websocket.close(code=4001, reason="Authentication failed")
        return
    
    await manager.connect(websocket, stream_id, user)
    
    try:
        # Send welcome message
        welcome_message = {
            "type": "system",
            "message": f"{user.display_name or user.username} joined the chat",
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_chat_message(welcome_message, stream_id)
        
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            if message_data.get("type") == "chat_message":
                # Broadcast chat message
                chat_message = {
                    "type": "chat_message",
                    "user": {
                        "id": user.id,
                        "username": user.username,
                        "display_name": user.display_name,
                        "avatar_url": user.avatar_url,
                        "is_verified": user.is_verified
                    },
                    "message": message_data.get("message", "")[:500],  # Limit message length
                    "timestamp": datetime.utcnow().isoformat()
                }
                await manager.broadcast_chat_message(chat_message, stream_id)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, stream_id)
        
        # Send leave message
        leave_message = {
            "type": "system",
            "message": f"{user.display_name or user.username} left the chat",
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_chat_message(leave_message, stream_id)

@router.get("/streams/{stream_id}/chat/history")
async def get_chat_history(
    stream_id: str,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    """Get recent chat messages for a stream"""
    if stream_id not in active_streams:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # In production, you would store chat messages in database
    # For now, return empty history as messages are only broadcast in real-time
    return {
        "messages": [],
        "stream_id": stream_id,
        "limit": limit
    }

@router.get("/user/streams")
async def get_user_streams(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get user's live streams (current and past)"""
    # Get user's live stream videos
    query = select(Video).where(
        and_(
            Video.owner_id == current_user.id,
            Video.is_live == True
        )
    ).order_by(desc(Video.created_at))
    
    result = await db.execute(query)
    videos = result.scalars().all()
    
    streams = []
    for video in videos:
        # Check if stream is currently active
        active_stream = None
        for stream_id, stream_data in active_streams.items():
            if stream_data["video_id"] == video.id:
                active_stream = stream_data
                break
        
        stream_info = {
            "video_id": video.id,
            "title": video.title,
            "description": video.description,
            "created_at": video.created_at.isoformat(),
            "views_count": video.views_count,
            "likes_count": video.likes_count,
            "is_currently_live": active_stream is not None,
            "status": "live" if active_stream else "ended"
        }
        
        if active_stream:
            stream_info.update({
                "stream_id": active_stream["id"],
                "viewer_count": manager.get_viewer_count(active_stream["id"]),
                "started_at": active_stream["started_at"].isoformat()
            })
        
        streams.append(stream_info)
    
    return {
        "streams": streams,
        "total": len(streams)
    }