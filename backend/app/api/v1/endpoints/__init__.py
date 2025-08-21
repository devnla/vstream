from .auth import router as auth_router
from .users import router as users_router
from .videos import router as videos_router
from .social import router as social_router
from .upload import router as upload_router
from .live import router as live_router

__all__ = [
    "auth_router",
    "users_router", 
    "videos_router",
    "social_router",
    "upload_router",
    "live_router"
]