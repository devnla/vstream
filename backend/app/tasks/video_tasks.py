from celery import current_task
from app.core.celery import celery_app
from app.services.video_processor import VideoProcessor
from app.services.storage_service import StorageService
from app.core.config import settings
import structlog
import asyncio
import os
import time
from typing import Dict, Any

logger = structlog.get_logger()

@celery_app.task(bind=True)
def process_video_task(self, video_id: str, file_path: str, user_id: str) -> Dict[str, Any]:
    """
    Process uploaded video: generate thumbnails and multiple quality versions
    """
    try:
        # Update task status
        self.update_state(
            state='PROGRESS',
            meta={'current': 0, 'total': 100, 'status': 'Starting video processing...'}
        )
        
        # Initialize services
        storage_service = StorageService()
        video_processor = VideoProcessor(storage_service)
        
        # Process video
        result = asyncio.run(
            video_processor.process_video(
                video_id=video_id,
                file_path=file_path,
                user_id=user_id,
                progress_callback=lambda current, total, status: self.update_state(
                    state='PROGRESS',
                    meta={'current': current, 'total': total, 'status': status}
                )
            )
        )
        
        # Clean up temporary file
        if os.path.exists(file_path):
            os.remove(file_path)
            
        logger.info("Video processing completed", video_id=video_id, result=result)
        return result
        
    except Exception as exc:
        logger.error("Video processing failed", video_id=video_id, error=str(exc))
        # Clean up temporary file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        
        self.update_state(
            state='FAILURE',
            meta={'error': str(exc), 'video_id': video_id}
        )
        raise exc

@celery_app.task(bind=True)
def generate_thumbnail_task(self, video_id: str, video_path: str) -> Dict[str, Any]:
    """
    Generate thumbnail for a video
    """
    try:
        self.update_state(
            state='PROGRESS',
            meta={'current': 0, 'total': 100, 'status': 'Generating thumbnail...'}
        )
        
        storage_service = StorageService()
        video_processor = VideoProcessor(storage_service)
        
        result = asyncio.run(
            video_processor.generate_thumbnail(
                video_id=video_id,
                video_path=video_path
            )
        )
        
        logger.info("Thumbnail generation completed", video_id=video_id, result=result)
        return result
        
    except Exception as exc:
        logger.error("Thumbnail generation failed", video_id=video_id, error=str(exc))
        self.update_state(
            state='FAILURE',
            meta={'error': str(exc), 'video_id': video_id}
        )
        raise exc

@celery_app.task
def cleanup_temp_files() -> Dict[str, Any]:
    """
    Periodic task to clean up temporary files
    """
    try:
        temp_dir = settings.TEMP_DIR
        if not os.path.exists(temp_dir):
            return {'status': 'success', 'message': 'Temp directory does not exist'}
        
        cleaned_files = 0
        for filename in os.listdir(temp_dir):
            file_path = os.path.join(temp_dir, filename)
            if os.path.isfile(file_path):
                # Remove files older than 1 hour
                if os.path.getmtime(file_path) < (time.time() - 3600):
                    os.remove(file_path)
                    cleaned_files += 1
        
        logger.info("Temp files cleanup completed", cleaned_files=cleaned_files)
        return {'status': 'success', 'cleaned_files': cleaned_files}
        
    except Exception as exc:
        logger.error("Temp files cleanup failed", error=str(exc))
        return {'status': 'error', 'error': str(exc)}