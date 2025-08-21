import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { HeartIcon, EyeIcon, CalendarIcon, UserIcon } from '@heroicons/react/24/outline';
import { HeartIcon as HeartSolidIcon } from '@heroicons/react/24/solid';
import { videoService } from '../services/videoService';
import { useAuth } from '../contexts/AuthContext';

const VideoPlayer: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [isLiked, setIsLiked] = useState(false);
  const [hasViewed, setHasViewed] = useState(false);

  const { data: video, isLoading, error } = useQuery({
    queryKey: ['video', id],
    queryFn: () => videoService.getVideo(id!),
    enabled: !!id,
  });

  const likeMutation = useMutation({
    mutationFn: () => isLiked ? videoService.unlikeVideo(id!) : videoService.likeVideo(id!),
    onSuccess: () => {
      setIsLiked(!isLiked);
      queryClient.invalidateQueries({ queryKey: ['video', id] });
    },
  });

  const viewMutation = useMutation({
    mutationFn: () => videoService.incrementViews(id!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['video', id] });
    },
  });

  useEffect(() => {
    if (video && !hasViewed) {
      // Increment view count after 10 seconds of watching
      const timer = setTimeout(() => {
        viewMutation.mutate();
        setHasViewed(true);
      }, 10000);

      return () => clearTimeout(timer);
    }
  }, [video, hasViewed, viewMutation]);

  const handleLike = () => {
    if (!user) {
      // Redirect to login or show login modal
      return;
    }
    likeMutation.mutate();
  };

  const formatViews = (views: number) => {
    if (views >= 1000000) {
      return `${(views / 1000000).toFixed(1)}M`;
    } else if (views >= 1000) {
      return `${(views / 1000).toFixed(1)}K`;
    }
    return views.toString();
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  };

  if (isLoading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="animate-pulse">
          <div className="aspect-video bg-gray-300 dark:bg-gray-600 rounded-lg mb-6"></div>
          <div className="h-8 bg-gray-300 dark:bg-gray-600 rounded mb-4"></div>
          <div className="flex items-center space-x-4 mb-4">
            <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-24"></div>
            <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-32"></div>
          </div>
          <div className="h-20 bg-gray-300 dark:bg-gray-600 rounded"></div>
        </div>
      </div>
    );
  }

  if (error || !video) {
    return (
      <div className="max-w-6xl mx-auto text-center py-12">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-4">
          Video not found
        </h1>
        <p className="text-gray-600 dark:text-gray-400 mb-6">
          The video you're looking for doesn't exist or has been removed.
        </p>
        <Link
          to="/"
          className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-2 rounded-md transition-colors"
        >
          Back to Home
        </Link>
      </div>
    );
  }

  const videoUrl = `${import.meta.env.VITE_API_URL || 'http://localhost:8000'}/videos/${video.id}/stream`;

  return (
    <div className="max-w-6xl mx-auto">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Main video section */}
        <div className="lg:col-span-2">
          {/* Video player */}
          <div className="aspect-video bg-black rounded-lg overflow-hidden mb-6">
            <video
              src={videoUrl}
              controls
              className="w-full h-full object-contain"
              preload="metadata"
              onError={(e) => {
                console.error('Video playback error:', e);
              }}
              onLoadedMetadata={() => {
                console.log('Video metadata loaded');
              }}
            >
              <source src={videoUrl} type="video/mp4" />
              Your browser does not support the video tag.
            </video>
          </div>

          {/* Video info */}
          <div className="space-y-4">
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
              {video.title}
            </h1>

            {/* Stats and actions */}
            <div className="flex items-center justify-between flex-wrap gap-4">
              <div className="flex items-center space-x-6 text-sm text-gray-600 dark:text-gray-400">
                <div className="flex items-center space-x-1">
                  <EyeIcon className="h-4 w-4" />
                  <span>{formatViews(video.views || 0)} views</span>
                </div>
                <div className="flex items-center space-x-1">
                  <CalendarIcon className="h-4 w-4" />
                  <span>{formatDate(video.created_at)}</span>
                </div>
              </div>

              <div className="flex items-center space-x-4">
                <button
                  onClick={handleLike}
                  disabled={!user || likeMutation.isPending}
                  className={`flex items-center space-x-2 px-4 py-2 rounded-md transition-colors ${
                    isLiked
                      ? 'bg-red-100 text-red-600 dark:bg-red-900 dark:text-red-400'
                      : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-700 dark:text-gray-400 dark:hover:bg-gray-600'
                  } ${!user ? 'opacity-50 cursor-not-allowed' : ''}`}
                >
                  {isLiked ? (
                    <HeartSolidIcon className="h-5 w-5" />
                  ) : (
                    <HeartIcon className="h-5 w-5" />
                  )}
                  <span>{video.likes}</span>
                </button>
              </div>
            </div>

            {/* Description */}
            <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4">
              <p className="text-gray-700 dark:text-gray-300 whitespace-pre-wrap">
                {video.description}
              </p>
            </div>
          </div>
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Channel info */}
          <div className="bg-white dark:bg-gray-800 rounded-lg p-6 shadow-sm">
            <div className="flex items-center space-x-4">
              {video.user.avatar_url ? (
                <img
                  src={video.user.avatar_url}
                  alt={video.user.username}
                  className="h-12 w-12 rounded-full"
                />
              ) : (
                <div className="h-12 w-12 rounded-full bg-gray-300 dark:bg-gray-600 flex items-center justify-center">
                  <UserIcon className="h-6 w-6 text-gray-500 dark:text-gray-400" />
                </div>
              )}
              <div>
                <h3 className="font-medium text-gray-900 dark:text-white">
                  {video.user.username}
                </h3>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  Content Creator
                </p>
              </div>
            </div>
          </div>

          {/* Related videos placeholder */}
          <div className="bg-white dark:bg-gray-800 rounded-lg p-6 shadow-sm">
            <h3 className="font-medium text-gray-900 dark:text-white mb-4">
              Related Videos
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              Coming soon...
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default VideoPlayer;