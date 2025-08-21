-- VStream Database Initialization Script
-- This script sets up the initial database structure and extensions

-- Enable required PostgreSQL extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Create custom types
CREATE TYPE video_status AS ENUM ('uploading', 'processing', 'ready', 'failed');
CREATE TYPE video_visibility AS ENUM ('public', 'unlisted', 'private');
CREATE TYPE like_type AS ENUM ('video', 'comment');
CREATE TYPE notification_type AS ENUM ('like', 'comment', 'follow', 'upload', 'live_stream');
CREATE TYPE stream_status AS ENUM ('live', 'ended', 'scheduled');

-- Create indexes for better performance (will be created by Alembic migrations)
-- These are just placeholders for reference

-- Full-text search indexes
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_videos_search ON videos USING GIN(to_tsvector('english', title || ' ' || description));
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_search ON users USING GIN(to_tsvector('english', username || ' ' || COALESCE(full_name, '')));

-- Performance indexes
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_videos_created_at ON videos(created_at DESC);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_videos_user_id ON videos(user_id);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_videos_status ON videos(status);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_videos_visibility ON videos(visibility);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_likes_user_content ON likes(user_id, content_type, content_id);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_comments_video_id ON comments(video_id);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_comments_parent_id ON comments(parent_id) WHERE parent_id IS NOT NULL;
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_follows_follower_following ON follows(follower_id, following_id);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_notifications_user_id ON notifications(user_id, created_at DESC);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_view_history_user_id ON view_history(user_id, viewed_at DESC);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_playlists_user_id ON playlists(user_id);
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_playlist_videos_playlist_id ON playlist_videos(playlist_id, position);

-- Create a function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create a function to generate video thumbnails path
CREATE OR REPLACE FUNCTION generate_thumbnail_path(video_id UUID)
RETURNS TEXT AS $$
BEGIN
    RETURN 'thumbnails/' || video_id::TEXT || '.jpg';
END;
$$ language 'plpgsql';

-- Create a function to calculate video duration in seconds
CREATE OR REPLACE FUNCTION parse_duration_to_seconds(duration_str TEXT)
RETURNS INTEGER AS $$
DECLARE
    parts TEXT[];
    hours INTEGER := 0;
    minutes INTEGER := 0;
    seconds INTEGER := 0;
BEGIN
    -- Handle format HH:MM:SS or MM:SS
    parts := string_to_array(duration_str, ':');
    
    IF array_length(parts, 1) = 3 THEN
        hours := parts[1]::INTEGER;
        minutes := parts[2]::INTEGER;
        seconds := parts[3]::INTEGER;
    ELSIF array_length(parts, 1) = 2 THEN
        minutes := parts[1]::INTEGER;
        seconds := parts[2]::INTEGER;
    ELSE
        seconds := parts[1]::INTEGER;
    END IF;
    
    RETURN hours * 3600 + minutes * 60 + seconds;
EXCEPTION
    WHEN OTHERS THEN
        RETURN 0;
END;
$$ language 'plpgsql';

-- Grant permissions to the application user
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO vstream_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO vstream_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO vstream_user;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO vstream_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO vstream_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO vstream_user;

-- Insert some initial data (optional)
-- This will be handled by the application's seeding mechanism

COMMIT;