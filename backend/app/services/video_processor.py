import asyncio
import os
import subprocess
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime

from app.core.config import settings
from app.core.redis_client import redis_client
from app.services.storage import MinIOStorage

logger = logging.getLogger(__name__)

class VideoProcessor:
    """Video processing service using FFmpeg"""
    
    def __init__(self):
        self.processing_queue = asyncio.Queue()
        self.active_jobs: Dict[str, Dict[str, Any]] = {}
        self.storage = MinIOStorage()
        
        # Video quality presets
        self.quality_presets = {
            "240p": {"width": 426, "height": 240, "bitrate": "400k", "audio_bitrate": "64k"},
            "360p": {"width": 640, "height": 360, "bitrate": "800k", "audio_bitrate": "96k"},
            "480p": {"width": 854, "height": 480, "bitrate": "1200k", "audio_bitrate": "128k"},
            "720p": {"width": 1280, "height": 720, "bitrate": "2500k", "audio_bitrate": "192k"},
            "1080p": {"width": 1920, "height": 1080, "bitrate": "5000k", "audio_bitrate": "256k"},
        }
    
    async def get_video_info(self, file_path: str) -> Dict[str, Any]:
        """Extract video metadata using FFprobe"""
        try:
            cmd = [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                file_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise Exception(f"FFprobe failed: {stderr.decode()}")
            
            info = json.loads(stdout.decode())
            
            # Extract video stream info
            video_stream = None
            audio_stream = None
            
            for stream in info.get("streams", []):
                if stream.get("codec_type") == "video" and not video_stream:
                    video_stream = stream
                elif stream.get("codec_type") == "audio" and not audio_stream:
                    audio_stream = stream
            
            if not video_stream:
                raise Exception("No video stream found")
            
            # Parse duration
            duration = float(info.get("format", {}).get("duration", 0))
            
            return {
                "duration": duration,
                "width": int(video_stream.get("width", 0)),
                "height": int(video_stream.get("height", 0)),
                "fps": eval(video_stream.get("r_frame_rate", "0/1")),
                "bitrate": int(info.get("format", {}).get("bit_rate", 0)),
                "codec": video_stream.get("codec_name"),
                "has_audio": audio_stream is not None,
                "file_size": int(info.get("format", {}).get("size", 0))
            }
            
        except Exception as e:
            logger.error(f"Failed to get video info for {file_path}: {e}")
            raise
    
    async def generate_thumbnail(self, input_path: str, output_path: str, timestamp: float = 10.0) -> bool:
        """Generate video thumbnail"""
        try:
            # Ensure output directory exists
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            cmd = [
                "ffmpeg",
                "-i", input_path,
                "-ss", str(timestamp),
                "-vframes", "1",
                "-vf", "scale=320:240:force_original_aspect_ratio=increase,crop=320:240",
                "-y",  # Overwrite output file
                output_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                logger.error(f"Thumbnail generation failed: {stderr.decode()}")
                return False
            
            return os.path.exists(output_path)
            
        except Exception as e:
            logger.error(f"Failed to generate thumbnail: {e}")
            return False
    
    async def transcode_video(
        self, 
        input_path: str, 
        output_path: str, 
        quality: str,
        progress_callback: Optional[callable] = None
    ) -> bool:
        """Transcode video to specified quality"""
        try:
            if quality not in self.quality_presets:
                raise ValueError(f"Unsupported quality: {quality}")
            
            preset = self.quality_presets[quality]
            
            # Ensure output directory exists
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            cmd = [
                "ffmpeg",
                "-i", input_path,
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", "23",
                "-vf", f"scale={preset['width']}:{preset['height']}:force_original_aspect_ratio=decrease,pad={preset['width']}:{preset['height']}:(ow-iw)/2:(oh-ih)/2",
                "-b:v", preset["bitrate"],
                "-maxrate", preset["bitrate"],
                "-bufsize", str(int(preset["bitrate"].rstrip('k')) * 2) + "k",
                "-c:a", "aac",
                "-b:a", preset["audio_bitrate"],
                "-movflags", "+faststart",
                "-y",  # Overwrite output file
                output_path
            ]
            
            # Get video duration for progress calculation
            video_info = await self.get_video_info(input_path)
            total_duration = video_info.get("duration", 0)
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Monitor progress if callback provided
            if progress_callback and total_duration > 0:
                stderr_data = b""
                while True:
                    chunk = await process.stderr.read(1024)
                    if not chunk:
                        break
                    
                    stderr_data += chunk
                    
                    # Parse FFmpeg progress
                    lines = stderr_data.decode('utf-8', errors='ignore').split('\n')
                    for line in lines:
                        if "time=" in line:
                            try:
                                time_str = line.split("time=")[1].split()[0]
                                current_time = self._parse_time(time_str)
                                progress = min(100, (current_time / total_duration) * 100)
                                await progress_callback(progress)
                            except:
                                pass
            
            await process.wait()
            
            if process.returncode != 0:
                stderr_output = await process.stderr.read()
                logger.error(f"Transcoding failed: {stderr_output.decode()}")
                return False
            
            return os.path.exists(output_path)
            
        except Exception as e:
            logger.error(f"Failed to transcode video: {e}")
            return False
    
    def _parse_time(self, time_str: str) -> float:
        """Parse FFmpeg time format (HH:MM:SS.mmm) to seconds"""
        try:
            parts = time_str.split(":")
            hours = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2])
            return hours * 3600 + minutes * 60 + seconds
        except:
            return 0.0
    
    async def process_video(
        self, 
        temp_object_name: str,
        video_id: int, 
        user_id: int,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """Process video from MinIO temp storage"""
        import tempfile
        
        try:
            job_id = f"video_{video_id}_{datetime.utcnow().timestamp()}"
            
            # Store job info
            self.active_jobs[job_id] = {
                "video_id": video_id,
                "status": "processing",
                "progress": 0,
                "started_at": datetime.utcnow().isoformat()
            }
            
            # Update progress
            async def update_progress(progress: float, stage: str = "processing"):
                self.active_jobs[job_id]["progress"] = progress
                self.active_jobs[job_id]["stage"] = stage
                if progress_callback:
                    await progress_callback(progress, stage)
            
            await update_progress(5, "downloading")
            
            # Download temp file for processing
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_file:
                input_path = temp_file.name
            
            self.storage.download_temp_file(temp_object_name, input_path)
            
            try:
                await update_progress(10, "analyzing")
                
                # Get video information
                video_info = await self.get_video_info(input_path)
                
                await update_progress(20, "generating_thumbnail")
                
                # Generate thumbnail
                with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as thumb_file:
                    thumbnail_path = thumb_file.name
                
                thumbnail_success = await self.generate_thumbnail(
                    input_path, 
                    thumbnail_path,
                    min(10.0, video_info.get("duration", 10.0) / 2)
                )
                
                # Upload thumbnail to MinIO
                thumbnail_url = None
                if thumbnail_success and os.path.exists(thumbnail_path):
                    with open(thumbnail_path, 'rb') as thumb_file:
                        thumbnail_bytes = thumb_file.read()
                    thumbnail_object_name = self.storage.upload_thumbnail(
                        thumbnail_bytes, f"video_{video_id}_thumb.jpg"
                    )
                    thumbnail_url = f"{settings.MINIO_ENDPOINT}/{settings.MINIO_THUMBNAIL_BUCKET}/{thumbnail_object_name}"
                    os.unlink(thumbnail_path)
                
                await update_progress(40, "transcoding")
                
                # For now, upload original video to permanent storage
                # Future enhancement: transcode to multiple qualities
                with open(input_path, 'rb') as video_file:
                    video_bytes = video_file.read()
                
                final_filename = f"video_{video_id}_{video_info.get('height', 720)}p.mp4"
                video_object_name = self.storage.upload_video(
                    video_bytes, final_filename
                )
                
                video_url = f"{settings.MINIO_ENDPOINT}/{settings.MINIO_VIDEO_BUCKET}/{video_object_name}"
                
                await update_progress(90, "finalizing")
                
                # Clean up temp storage
                self.storage.delete_temp_file(temp_object_name)
                
                # Prepare result
                result = {
                    "filename": final_filename,
                    "video_url": video_url,
                    "thumbnail_url": thumbnail_url,
                    "duration": video_info.get("duration"),
                    "resolution": f"{video_info.get('height', 720)}p",
                    "width": video_info.get("width"),
                    "height": video_info.get("height"),
                    "bitrate": video_info.get("bit_rate"),
                    "fps": video_info.get("fps"),
                    "processing_completed_at": datetime.utcnow().isoformat()
                }
                
                await update_progress(100, "completed")
                
                # Mark job as completed
                self.active_jobs[job_id]["status"] = "completed"
                self.active_jobs[job_id]["result"] = result
                
                return result
                
            finally:
                # Clean up temp file
                if os.path.exists(input_path):
                    os.unlink(input_path)
            
        except Exception as e:
            logger.error(f"Video processing failed for video {video_id}: {e}")
            
            # Mark job as failed
            if job_id in self.active_jobs:
                self.active_jobs[job_id]["status"] = "failed"
                self.active_jobs[job_id]["error"] = str(e)
            
            raise
    
    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get processing job status"""
        return self.active_jobs.get(job_id)
    
    async def cleanup_job(self, job_id: str):
        """Clean up completed job"""
        if job_id in self.active_jobs:
            del self.active_jobs[job_id]

# Global video processor instance
video_processor = VideoProcessor()