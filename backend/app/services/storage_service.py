from minio import Minio
from minio.error import S3Error
from typing import Optional, BinaryIO
import structlog
from io import BytesIO

from app.core.config import settings

logger = structlog.get_logger(__name__)

class StorageService:
    """Service for handling file storage operations with MinIO"""
    
    def __init__(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE
        )
        self._ensure_buckets_exist()
    
    def _ensure_buckets_exist(self):
        """Ensure all required buckets exist"""
        buckets = [
            settings.MINIO_VIDEO_BUCKET,
            settings.MINIO_THUMBNAIL_BUCKET,
            settings.MINIO_TEMP_BUCKET,
            settings.MINIO_AVATAR_BUCKET
        ]
        
        for bucket in buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"Created bucket: {bucket}")
            except S3Error as e:
                logger.error(f"Error creating bucket {bucket}: {e}")
    
    def upload_file(self, bucket: str, object_name: str, file_data: BinaryIO, 
                   content_type: str = "application/octet-stream") -> bool:
        """Upload a file to MinIO"""
        try:
            # Get file size
            file_data.seek(0, 2)  # Seek to end
            file_size = file_data.tell()
            file_data.seek(0)  # Reset to beginning
            
            self.client.put_object(
                bucket,
                object_name,
                file_data,
                length=file_size,
                content_type=content_type
            )
            logger.info(f"Uploaded {object_name} to {bucket}")
            return True
        except S3Error as e:
            logger.error(f"Error uploading {object_name} to {bucket}: {e}")
            return False
    
    def upload_bytes(self, bucket: str, object_name: str, data: bytes,
                    content_type: str = "application/octet-stream") -> bool:
        """Upload bytes data to MinIO"""
        return self.upload_file(bucket, object_name, BytesIO(data), content_type)
    
    def download_file(self, bucket: str, object_name: str) -> Optional[bytes]:
        """Download a file from MinIO"""
        try:
            response = self.client.get_object(bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Error downloading {object_name} from {bucket}: {e}")
            return None
    
    def delete_file(self, bucket: str, object_name: str) -> bool:
        """Delete a file from MinIO"""
        try:
            self.client.remove_object(bucket, object_name)
            logger.info(f"Deleted {object_name} from {bucket}")
            return True
        except S3Error as e:
            logger.error(f"Error deleting {object_name} from {bucket}: {e}")
            return False
    
    def file_exists(self, bucket: str, object_name: str) -> bool:
        """Check if a file exists in MinIO"""
        try:
            self.client.stat_object(bucket, object_name)
            return True
        except S3Error:
            return False
    
    def get_file_url(self, bucket: str, object_name: str, expires: int = 3600) -> Optional[str]:
        """Get a presigned URL for a file"""
        try:
            url = self.client.presigned_get_object(bucket, object_name, expires=expires)
            return url
        except S3Error as e:
            logger.error(f"Error generating URL for {object_name} in {bucket}: {e}")
            return None
    
    def list_files(self, bucket: str, prefix: str = "") -> list:
        """List files in a bucket with optional prefix"""
        try:
            objects = self.client.list_objects(bucket, prefix=prefix)
            return [obj.object_name for obj in objects]
        except S3Error as e:
            logger.error(f"Error listing files in {bucket}: {e}")
            return []

# Global instance
storage_service = StorageService()