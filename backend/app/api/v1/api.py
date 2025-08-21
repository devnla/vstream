from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, videos, social, upload, live

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(videos.router, prefix="/videos", tags=["videos"])
api_router.include_router(social.router, prefix="/social", tags=["social"])
api_router.include_router(upload.router, prefix="/upload", tags=["upload"])
api_router.include_router(live.router, prefix="/live", tags=["live-streaming"])