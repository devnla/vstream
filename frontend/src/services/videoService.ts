import axios from 'axios';
import type { Video, VideoUploadRequest } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

// Create axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
});

// Add auth token to requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Handle token refresh
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

interface VideoListParams {
  sort?: 'recent' | 'popular' | 'trending';
  search?: string;
  page?: number;
  limit?: number;
}

export const videoService = {
  async getVideos(params: VideoListParams = {}): Promise<Video[]> {
    const searchParams = new URLSearchParams();
    
    if (params.sort) searchParams.append('sort', params.sort);
    if (params.search) searchParams.append('search', params.search);
    if (params.page) searchParams.append('page', params.page.toString());
    if (params.limit) searchParams.append('limit', params.limit.toString());

    const response = await api.get(`/videos?${searchParams.toString()}`);
    return response.data;
  },

  async getVideo(id: string): Promise<Video> {
    const response = await api.get(`/videos/${id}`);
    return response.data;
  },

  async uploadVideo(data: VideoUploadRequest): Promise<Video> {
    const formData = new FormData();
    formData.append('title', data.title);
    if (data.description) {
      formData.append('description', data.description);
    }
    formData.append('file', data.file);
    
    if (data.thumbnail) {
      formData.append('thumbnail', data.thumbnail);
    }

    const response = await api.post('/upload/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  async deleteVideo(videoId: string): Promise<void> {
    await api.delete(`/videos/${videoId}`);
  },

  async updateVideo(id: string, data: Partial<Pick<Video, 'title' | 'description'>>): Promise<Video> {
    const response = await api.put(`/videos/${id}`, data);
    return response.data;
  },

  async likeVideo(id: string): Promise<void> {
    await api.post(`/videos/${id}/like`);
  },

  async unlikeVideo(id: string): Promise<void> {
    await api.delete(`/videos/${id}/like`);
  },

  async incrementViews(id: string): Promise<void> {
    await api.post(`/videos/${id}/view`);
  },

  async getUserVideos(userId: string): Promise<Video[]> {
    const response = await api.get(`/users/${userId}/videos`);
    return response.data;
  },

  async getMyVideos(): Promise<Video[]> {
    const response = await api.get('/videos/my');
    return response.data;
  },
};