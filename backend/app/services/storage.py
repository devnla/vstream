import os
import asyncio
from typing import Optional, BinaryIO, Dict, Any
from datetime import datetime, timedelta
from minio import Minio
from minio.error import S3Error
import aiofiles
import uuid
from urllib.parse import urlparse
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

class MinIOStorage:
    """MinIO storage service for handling video files and thumbnails"""
    
    def __init__(self):
        self.client = Minio(
            endpoint=settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE
        )
        self.video_bucket = settings.MINIO_VIDEO_BUCKET
        self.thumbnail_bucket = settings.MINIO_THUMBNAIL_BUCKET
        self.temp_bucket = settings.MINIO_TEMP_BUCKET
        self.avatar_bucket = settings.MINIO_AVATAR_BUCKET
        
        # Initialize buckets
        self._ensure_buckets_exist()
    
    def _ensure_buckets_exist(self):
        """Ensure all required buckets exist"""
        buckets = [self.video_bucket, self.thumbnail_bucket, self.temp_bucket, self.avatar_bucket]
        
        for bucket_name in buckets:
            try:
                if not self.client.bucket_exists(bucket_name):
                    self.client.make_bucket(bucket_name)
                    logger.info(f"Created bucket: {bucket_name}")
                    
                    # Set public read policy for thumbnail and avatar buckets
                    if bucket_name in [self.thumbnail_bucket, self.avatar_bucket]:
                        policy = {
                            "Version": "2012-10-17",
                            "Statement": [
                                {
                                    "Effect": "Allow",
                                    "Principal": {"AWS": "*"},
                                    "Action": ["s3:GetObject"],
                                    "Resource": [f"arn:aws:s3:::{bucket_name}/*"]
                                }
                            ]
                        }
                        import json
                        self.client.set_bucket_policy(bucket_name, json.dumps(policy))
                        logger.info(f"Set public read policy for bucket: {bucket_name}")
            except Exception as e:
                logger.error(f"Error ensuring bucket {bucket_name} exists: {e}")
                raise
    
    def generate_object_name(self, user_id: int, original_filename: str, prefix: str = "") -> str:
        """Generate unique object name for storage"""
        file_ext = os.path.splitext(original_filename)[1]
        unique_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().strftime("%Y%m%d")
        
        if prefix:
            return f"{prefix}/{user_id}/{timestamp}/{unique_id}{file_ext}"
        return f"{user_id}/{timestamp}/{unique_id}{file_ext}"
    
    async def upload_video(self, file_path: str, user_id: int, original_filename: str) -> Dict[str, str]:
        """Upload video file to MinIO"""
        try:
            object_name = self.generate_object_name(user_id, original_filename, "videos")
            
            # Upload file
            self.client.fput_object(
                bucket_name=settings.MINIO_VIDEO_BUCKET,
                object_name=object_name,
                file_path=file_path,
                content_type="video/mp4"
            )
            
            # Generate URLs
            file_url = f"http://{settings.MINIO_ENDPOINT}/{settings.MINIO_VIDEO_BUCKET}/{object_name}"
            
            return {
                "object_name": object_name,
                "file_url": file_url,
                "bucket": self.video_bucket
            }
            
        except S3Error as e:
            raise Exception(f"Failed to upload video: {e}")
    
    def upload_thumbnail(self, file_data: bytes, user_id: int, video_id: str, 
                         content_type: str = "image/jpeg") -> str:
        """Upload thumbnail to MinIO"""
        try:
            object_name = self.generate_object_name(
                user_id, f"{video_id}_thumbnail.jpg", "thumbnails"
            )
            
            from io import BytesIO
            self.client.put_object(
                bucket_name=settings.MINIO_THUMBNAIL_BUCKET,
                object_name=object_name,
                data=BytesIO(file_data),
                length=len(file_data),
                content_type=content_type
            )
            
            return object_name
            
        except S3Error as e:
            raise Exception(f"Failed to upload thumbnail: {e}")
    
    def upload_avatar(self, file_data: bytes, user_id: int, filename: str,
                     content_type: str = "image/jpeg") -> str:
        """Upload user avatar to MinIO"""
        try:
            object_name = self.generate_object_name(
                user_id, filename, "avatars"
            )
            
            from io import BytesIO
            self.client.put_object(
                bucket_name=settings.MINIO_AVATAR_BUCKET,
                object_name=object_name,
                data=BytesIO(file_data),
                length=len(file_data),
                content_type=content_type
            )
            
            return object_name
            
        except S3Error as e:
            raise Exception(f"Failed to upload avatar: {e}")
    
    def upload_temp_file_bytes(self, file_bytes: bytes, user_id: int, filename: str) -> str:
        """Upload file to temporary storage"""
        try:
            import uuid
            object_name = f"temp/{user_id}/{uuid.uuid4()}_{filename}"
            
            from io import BytesIO
            self.client.put_object(
                bucket_name=settings.MINIO_TEMP_BUCKET,
                object_name=object_name,
                data=BytesIO(file_bytes),
                length=len(file_bytes)
            )
            
            logger.info(f"Temp file uploaded successfully: {object_name}")
            return object_name
            
        except S3Error as e:
            logger.error(f"Failed to upload temp file {filename}: {e}")
            raise
    
    def download_temp_file(self, object_name: str, local_path: str):
        """Download file from temporary storage"""
        try:
            self.client.fget_object(
                bucket_name=settings.MINIO_TEMP_BUCKET,
                object_name=object_name,
                file_path=local_path
            )
            
            logger.info(f"Temp file downloaded successfully: {object_name} -> {local_path}")
            
        except S3Error as e:
            logger.error(f"Failed to download temp file {object_name}: {e}")
            raise
    
    def delete_temp_file(self, object_name: str):
        """Delete file from temporary storage"""
        try:
            self.client.remove_object(
                bucket_name=settings.MINIO_TEMP_BUCKET,
                object_name=object_name
            )
            
            logger.info(f"Temp file deleted successfully: {object_name}")
            
        except S3Error as e:
            logger.error(f"Failed to delete temp file {object_name}: {e}")
            # Don't raise on delete failures, just log
    

    
    async def generate_presigned_upload_url(self, user_id: int, filename: str, expires_in: int = 3600) -> Dict[str, str]:
        """Generate presigned URL for direct upload"""
        try:
            object_name = self.generate_object_name(user_id, filename, "uploads")
            
            # Generate presigned PUT URL
            upload_url = self.client.presigned_put_object(
                bucket_name=settings.MINIO_TEMP_BUCKET,
                object_name=object_name,
                expires=timedelta(seconds=expires_in)
            )
            
            return {
                "upload_url": upload_url,
                "object_name": object_name,
                "expires_in": expires_in
            }
            
        except S3Error as e:
            raise Exception(f"Failed to generate upload URL: {e}")
    
    async def generate_presigned_download_url(self, bucket: str, object_name: str, expires_in: int = 3600) -> str:
        """Generate presigned URL for download"""
        try:
            return self.client.presigned_get_object(
                bucket_name=bucket,
                object_name=object_name,
                expires=timedelta(seconds=expires_in)
            )
        except S3Error as e:
            raise Exception(f"Failed to generate download URL: {e}")
    
    async def delete_object(self, bucket: str, object_name: str) -> bool:
        """Delete object from MinIO"""
        try:
            self.client.remove_object(bucket_name=bucket, object_name=object_name)
            return True
        except S3Error as e:
            print(f"Error deleting object {object_name}: {e}")
            return False
    
    async def copy_object(self, source_bucket: str, source_object: str, dest_bucket: str, dest_object: str) -> bool:
        """Copy object between buckets"""
        try:
            from minio.commonconfig import CopySource
            
            copy_source = CopySource(source_bucket, source_object)
            self.client.copy_object(
                bucket_name=dest_bucket,
                object_name=dest_object,
                source=copy_source
            )
            return True
        except S3Error as e:
            print(f"Error copying object: {e}")
            return False
    
    async def get_object_info(self, bucket: str, object_name: str) -> Optional[Dict[str, Any]]:
        """Get object metadata"""
        try:
            stat = self.client.stat_object(bucket_name=bucket, object_name=object_name)
            return {
                "size": stat.size,
                "etag": stat.etag,
                "content_type": stat.content_type,
                "last_modified": stat.last_modified,
                "metadata": stat.metadata
            }
        except S3Error:
            return None
    
    async def list_objects(self, bucket: str, prefix: str = "", recursive: bool = True) -> list:
        """List objects in bucket"""
        try:
            objects = self.client.list_objects(
                bucket_name=bucket,
                prefix=prefix,
                recursive=recursive
            )
            return [
                {
                    "name": obj.object_name,
                    "size": obj.size,
                    "last_modified": obj.last_modified,
                    "etag": obj.etag
                }
                for obj in objects
            ]
        except S3Error as e:
            print(f"Error listing objects: {e}")
            return []
    
    def get_file(self, bucket: str, object_name: str):
        """Get file from MinIO bucket"""
        try:
            response = self.client.get_object(
                bucket_name=bucket,
                object_name=object_name
            )
            return response
        except S3Error as e:
            raise Exception(f"Failed to get file {object_name} from bucket {bucket}: {e}")
    
    async def cleanup_temp_files(self, older_than_hours: int = 24):
        """Clean up temporary files older than specified hours"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=older_than_hours)
            
            objects = self.client.list_objects(
                bucket_name=settings.MINIO_TEMP_BUCKET,
                recursive=True
            )
            
            deleted_count = 0
            for obj in objects:
                if obj.last_modified < cutoff_time:
                    try:
                        self.client.remove_object(
                            bucket_name=settings.MINIO_TEMP_BUCKET,
                            object_name=obj.object_name
                        )
                        deleted_count += 1
                    except S3Error:
                        continue
            
            return deleted_count
            
        except S3Error as e:
            print(f"Error during cleanup: {e}")
            return 0

# Global storage instance
storage = MinIOStorage()