export interface User {
  id: string;
  username: string;
  email: string;
  is_active: boolean;
  bio?: string;
  created_at: string;
  updated_at: string;
  avatar_url?: string;
}

export interface Video {
  id: string;
  title: string;
  description?: string;
  filename: string;
  file_url: string;
  thumbnail_url?: string;
  duration?: number;
  views?: number;
  likes?: number;
  user_id: string;
  username?: string;
  created_at: string;
  updated_at: string;
  user: User;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
}

export interface VideoUploadRequest {
  title: string;
  description?: string;
  file: File;
  thumbnail?: File;
}

export interface UpdateProfileRequest {
  username?: string;
  email?: string;
  bio?: string;
}