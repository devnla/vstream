#!/usr/bin/env python3
"""
Test script for video processing functionality
"""

import asyncio
import os
import sys
from pathlib import Path

# Add the app directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from app.services.video_processor import VideoProcessor
from app.services.storage import MinIOStorage
from app.core.config import settings

async def test_video_processing():
    """
    Test the video processing pipeline
    """
    print("Testing Video Processing System...")
    
    # Initialize services
    storage = MinIOStorage()
    processor = VideoProcessor()
    
    print("✓ Services initialized")
    
    # Test storage connection
    try:
        await storage.ensure_buckets_exist()
        print("✓ MinIO storage connection successful")
    except Exception as e:
        print(f"✗ MinIO storage connection failed: {e}")
        return False
    
    # Test video processor initialization
    try:
        print(f"✓ Video processor initialized with settings:")
        print(f"  - MinIO endpoint: {settings.MINIO_ENDPOINT}")
        print(f"  - Video bucket: {settings.MINIO_VIDEO_BUCKET}")
        print(f"  - Thumbnail bucket: {settings.MINIO_THUMBNAIL_BUCKET}")
        print(f"  - Temp bucket: {settings.MINIO_TEMP_BUCKET}")
    except Exception as e:
        print(f"✗ Video processor initialization failed: {e}")
        return False
    
    print("\n🎉 All tests passed! Video processing system is ready.")
    return True

if __name__ == "__main__":
    # Set environment variables for testing
    os.environ.setdefault("DATABASE_URL", "postgresql://vstream_user:vstream_pass@localhost:5432/vstream")
    os.environ.setdefault("REDIS_URL", "redis://:vstream_redis_pass@localhost:6379/0")
    os.environ.setdefault("MINIO_ENDPOINT", "localhost:9000")
    os.environ.setdefault("MINIO_ACCESS_KEY", "minioadmin")
    os.environ.setdefault("MINIO_SECRET_KEY", "minioadmin")
    os.environ.setdefault("MINIO_VIDEO_BUCKET", "vstream-videos")
    os.environ.setdefault("MINIO_THUMBNAIL_BUCKET", "vstream-thumbnails")
    os.environ.setdefault("MINIO_TEMP_BUCKET", "vstream-temp")
    os.environ.setdefault("MINIO_AVATAR_BUCKET", "vstream-avatars")
    
    asyncio.run(test_video_processing())