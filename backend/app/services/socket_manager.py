import socketio
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from app.core.config import settings
from app.core.redis_client import redis_client

logger = logging.getLogger(__name__)

# Create Socket.IO server
sio = socketio.AsyncServer(
    cors_allowed_origins=settings.BACKEND_CORS_ORIGINS,
    logger=True,
    engineio_logger=True
)

class SocketManager:
    def __init__(self):
        self.active_connections: Dict[str, List[str]] = {}  # user_id -> [session_ids]
        self.live_streams: Dict[str, Dict[str, Any]] = {}  # stream_id -> stream_info
        self.room_viewers: Dict[str, int] = {}  # room_id -> viewer_count
    
    async def connect_user(self, user_id: str, session_id: str):
        """Register a user connection"""
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        
        if session_id not in self.active_connections[user_id]:
            self.active_connections[user_id].append(session_id)
        
        # Store in Redis for persistence across instances
        await redis_client.sadd(f"user_sessions:{user_id}", session_id)
        
        logger.info(f"User {user_id} connected with session {session_id}")
    
    async def disconnect_user(self, user_id: str, session_id: str):
        """Unregister a user connection"""
        if user_id in self.active_connections:
            if session_id in self.active_connections[user_id]:
                self.active_connections[user_id].remove(session_id)
            
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        
        # Remove from Redis
        await redis_client.srem(f"user_sessions:{user_id}", session_id)
        
        logger.info(f"User {user_id} disconnected session {session_id}")
    
    async def send_to_user(self, user_id: str, event: str, data: Any):
        """Send message to all sessions of a specific user"""
        if user_id in self.active_connections:
            for session_id in self.active_connections[user_id]:
                await sio.emit(event, data, room=session_id)
    
    async def send_notification(self, user_id: str, notification: Dict[str, Any]):
        """Send notification to user"""
        await self.send_to_user(user_id, "notification", notification)
    
    async def join_live_stream(self, session_id: str, stream_id: str, user_id: Optional[str] = None):
        """Join a live stream room"""
        room_name = f"stream:{stream_id}"
        await sio.enter_room(session_id, room_name)
        
        # Update viewer count
        if room_name not in self.room_viewers:
            self.room_viewers[room_name] = 0
        self.room_viewers[room_name] += 1
        
        # Broadcast updated viewer count
        await sio.emit(
            "viewer_count_update",
            {"stream_id": stream_id, "count": self.room_viewers[room_name]},
            room=room_name
        )
        
        logger.info(f"Session {session_id} joined stream {stream_id}")
    
    async def leave_live_stream(self, session_id: str, stream_id: str):
        """Leave a live stream room"""
        room_name = f"stream:{stream_id}"
        await sio.leave_room(session_id, room_name)
        
        # Update viewer count
        if room_name in self.room_viewers:
            self.room_viewers[room_name] = max(0, self.room_viewers[room_name] - 1)
            
            # Broadcast updated viewer count
            await sio.emit(
                "viewer_count_update",
                {"stream_id": stream_id, "count": self.room_viewers[room_name]},
                room=room_name
            )
        
        logger.info(f"Session {session_id} left stream {stream_id}")
    
    async def broadcast_to_stream(self, stream_id: str, event: str, data: Any):
        """Broadcast message to all viewers of a stream"""
        room_name = f"stream:{stream_id}"
        await sio.emit(event, data, room=room_name)
    
    async def start_live_stream(self, stream_id: str, stream_info: Dict[str, Any]):
        """Register a new live stream"""
        self.live_streams[stream_id] = {
            **stream_info,
            "started_at": datetime.utcnow().isoformat(),
            "viewer_count": 0
        }
        
        # Store in Redis for persistence
        await redis_client.hset(
            f"live_stream:{stream_id}",
            self.live_streams[stream_id]
        )
        
        logger.info(f"Live stream {stream_id} started")
    
    async def end_live_stream(self, stream_id: str):
        """End a live stream"""
        if stream_id in self.live_streams:
            # Notify all viewers
            await self.broadcast_to_stream(
                stream_id,
                "stream_ended",
                {"stream_id": stream_id, "ended_at": datetime.utcnow().isoformat()}
            )
            
            del self.live_streams[stream_id]
        
        # Remove from Redis
        await redis_client.delete(f"live_stream:{stream_id}")
        
        # Clear room viewer count
        room_name = f"stream:{stream_id}"
        if room_name in self.room_viewers:
            del self.room_viewers[room_name]
        
        logger.info(f"Live stream {stream_id} ended")

# Global socket manager instance
socket_manager = SocketManager()

# Socket.IO event handlers
@sio.event
async def connect(sid, environ, auth):
    """Handle client connection"""
    logger.info(f"Client {sid} connected")
    
    # Extract user info from auth if available
    user_id = auth.get("user_id") if auth else None
    if user_id:
        await socket_manager.connect_user(str(user_id), sid)

@sio.event
async def disconnect(sid):
    """Handle client disconnection"""
    logger.info(f"Client {sid} disconnected")
    
    # Find and remove user connection
    for user_id, sessions in socket_manager.active_connections.items():
        if sid in sessions:
            await socket_manager.disconnect_user(user_id, sid)
            break

@sio.event
async def join_stream(sid, data):
    """Handle joining a live stream"""
    stream_id = data.get("stream_id")
    user_id = data.get("user_id")
    
    if stream_id:
        await socket_manager.join_live_stream(sid, stream_id, user_id)
        await sio.emit("joined_stream", {"stream_id": stream_id}, room=sid)

@sio.event
async def leave_stream(sid, data):
    """Handle leaving a live stream"""
    stream_id = data.get("stream_id")
    
    if stream_id:
        await socket_manager.leave_live_stream(sid, stream_id)
        await sio.emit("left_stream", {"stream_id": stream_id}, room=sid)

@sio.event
async def stream_message(sid, data):
    """Handle chat messages in live streams"""
    stream_id = data.get("stream_id")
    message = data.get("message")
    user_info = data.get("user")
    
    if stream_id and message:
        # Broadcast message to all stream viewers
        await socket_manager.broadcast_to_stream(
            stream_id,
            "stream_message",
            {
                "stream_id": stream_id,
                "message": message,
                "user": user_info,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

@sio.event
async def ping(sid, data):
    """Handle ping for connection health check"""
    await sio.emit("pong", {"timestamp": datetime.utcnow().isoformat()}, room=sid)