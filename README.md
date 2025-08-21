# VStream - Self-Hosted Video Streaming Platform

A comprehensive, production-ready video streaming platform built with modern technologies for complete control over your content and data.

## 🚀 Features

### Core Features
- **Video Upload & Processing**: Multi-format support with automatic transcoding using FFmpeg
- **Live Streaming**: Real-time streaming with WebRTC, RTMP, and Socket.IO
- **Social Features**: Likes, comments, follows, playlists, and user interactions
- **User Management**: Authentication, profiles, and role-based access control
- **Analytics**: Comprehensive view tracking, engagement metrics, and analytics dashboard
- **Search & Discovery**: Full-text search, recommendations, and content categorization

### Technical Features
- **Self-Hosted**: Complete control over your data and infrastructure
- **Scalable**: Built for performance with horizontal scaling capabilities
- **API-First**: RESTful API with comprehensive OpenAPI documentation
- **Real-time**: WebSocket support for live features and notifications
- **Background Processing**: Async video processing with Celery
- **Object Storage**: S3-compatible storage with MinIO
- **Caching**: Redis-based caching for optimal performance

## 🛠 Technology Stack

### Backend
- **FastAPI** (Python 3.12) - High-performance async API framework
- **PostgreSQL 16** - Primary database with full-text search
- **Redis 7** - Caching, sessions, and message broker
- **FFmpeg** - Video processing and transcoding
- **MinIO** - S3-compatible object storage
- **Socket.IO** - Real-time communication
- **Celery** - Background task processing
- **SQLAlchemy** - Database ORM with async support
- **Alembic** - Database migrations
- **Pydantic** - Data validation and serialization

### Frontend (Coming Soon)
- **React 18** - Modern UI framework with hooks
- **TypeScript** - Type-safe development
- **Tailwind CSS** - Utility-first styling
- **Socket.IO Client** - Real-time features
- **React Query** - Server state management
- **React Router** - Client-side routing

### Infrastructure
- **Docker** - Containerization
- **Docker Compose** - Multi-service orchestration
- **Nginx** - Reverse proxy and load balancing (production)

## 📁 Project Structure

```
vstream/
├── backend/                 # FastAPI backend application
│   ├── app/
│   │   ├── api/            # API routes and endpoints
│   │   │   └── v1/         # API version 1
│   │   │       ├── endpoints/  # Individual endpoint modules
│   │   │       └── api.py      # Main API router
│   │   ├── core/           # Core configuration and utilities
│   │   ├── models/         # SQLAlchemy database models
│   │   ├── schemas/        # Pydantic schemas for validation
│   │   ├── services/       # Business logic services
│   │   ├── utils/          # Utility functions
│   │   └── main.py         # FastAPI application entry point
│   ├── requirements.txt    # Python dependencies
│   ├── Dockerfile         # Backend container configuration
│   ├── .env.example       # Environment variables template
│   └── init.sql           # Database initialization script
├── frontend/               # React frontend (to be implemented)
├── docker-compose.yml      # Multi-service orchestration
├── dev.sh                 # Development helper script
└── README.md              # Project documentation
```

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Git
- 4GB+ RAM recommended
- 10GB+ free disk space

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/vstream.git
   cd vstream
   ```

2. **Set up the development environment**
   ```bash
   ./dev.sh setup
   ```

3. **Start the services**
   ```bash
   ./dev.sh start-all
   ```

4. **Run database migrations**
   ```bash
   ./dev.sh migrate
   ```

5. **Access the application**
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs
   - MinIO Console: http://localhost:9001 (admin/minioadmin123)

### Development Helper Script

The `dev.sh` script provides convenient commands for development:

```bash
./dev.sh setup           # Setup development environment
./dev.sh start            # Start core services
./dev.sh start-all        # Start all services including workers
./dev.sh stop             # Stop all services
./dev.sh status           # Show service status
./dev.sh logs [service]   # Show logs
./dev.sh migrate          # Run database migrations
./dev.sh test             # Run tests
./dev.sh format           # Format code
```

## 📖 API Documentation

The API is fully documented with OpenAPI/Swagger. Once the backend is running, visit:
- **Interactive Documentation**: http://localhost:8000/docs
- **ReDoc Documentation**: http://localhost:8000/redoc

### Key API Endpoints

#### Authentication
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/refresh` - Refresh access token

#### Videos
- `GET /api/v1/videos/` - List videos with pagination
- `POST /api/v1/videos/` - Create video metadata
- `GET /api/v1/videos/{id}` - Get video details
- `PUT /api/v1/videos/{id}` - Update video
- `DELETE /api/v1/videos/{id}` - Delete video

#### Upload
- `POST /api/v1/upload/single` - Single file upload
- `POST /api/v1/upload/chunked/init` - Initialize chunked upload
- `POST /api/v1/upload/chunked/upload` - Upload chunk
- `GET /api/v1/upload/status/{upload_id}` - Check upload status

#### Social Features
- `POST /api/v1/social/comments/` - Create comment
- `POST /api/v1/social/likes/` - Like/unlike content
- `GET /api/v1/social/playlists/` - List user playlists
- `POST /api/v1/social/playlists/` - Create playlist

#### Live Streaming
- `POST /api/v1/live/streams/` - Start live stream
- `GET /api/v1/live/streams/` - List active streams
- `WebSocket /api/v1/live/ws/{stream_id}` - Live stream WebSocket

## 🔧 Development

### Local Development Setup

1. **Backend Development**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Environment Configuration**
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env with your configuration
   ```

3. **Run development server**
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

### Database Management

```bash
# Create a new migration
./dev.sh new-migration "Add user profile fields"

# Apply migrations
./dev.sh migrate

# Reset database (WARNING: destroys all data)
./dev.sh reset-db
```

### Testing

```bash
# Run all tests
./dev.sh test

# Run specific test file
docker-compose exec backend pytest tests/test_auth.py -v

# Run with coverage
docker-compose exec backend pytest --cov=app tests/
```

### Code Quality

```bash
# Format code and check style
./dev.sh format

# Manual formatting
docker-compose exec backend black app/
docker-compose exec backend flake8 app/
```

## 🐳 Docker Development

### Service Architecture

- **postgres**: PostgreSQL 16 database
- **redis**: Redis 7 for caching and message broker
- **minio**: S3-compatible object storage
- **backend**: FastAPI application server
- **celery_worker**: Background task processor
- **celery_beat**: Scheduled task scheduler

### Docker Commands

```bash
# View service status
docker-compose ps

# View logs for specific service
docker-compose logs -f backend

# Execute commands in containers
docker-compose exec backend bash
docker-compose exec postgres psql -U vstream_user -d vstream

# Rebuild specific service
docker-compose build backend

# Scale services
docker-compose up -d --scale celery_worker=3
```

## 🔒 Security Features

- **Authentication**: JWT-based with refresh tokens
- **Password Security**: bcrypt hashing with salt
- **CORS Protection**: Configurable origins
- **Rate Limiting**: Per-endpoint rate limiting
- **Input Validation**: Pydantic schema validation
- **SQL Injection Protection**: SQLAlchemy ORM
- **File Upload Security**: Type and size validation
- **Environment Variables**: Sensitive data protection

## 📊 Monitoring & Logging

- **Health Checks**: `/health` endpoint with service status
- **Structured Logging**: JSON-formatted logs
- **Request Tracking**: Request ID and timing
- **Error Handling**: Comprehensive exception handling
- **Performance Metrics**: Built-in timing middleware

## 🚀 Production Deployment

### Environment Setup

1. **Production Environment File**
   ```bash
   cp backend/.env.example backend/.env.production
   # Configure production values:
   # - Strong SECRET_KEY
   # - Production database URL
   # - Redis connection
   # - MinIO/S3 credentials
   # - CORS origins
   ```

2. **Database Setup**
   - Use managed PostgreSQL (AWS RDS, Google Cloud SQL)
   - Configure connection pooling
   - Set up automated backups
   - Enable SSL connections

3. **Object Storage**
   - Use AWS S3, Google Cloud Storage, or DigitalOcean Spaces
   - Configure CDN (CloudFront, CloudFlare)
   - Set up proper bucket policies

4. **Reverse Proxy (Nginx)**
   ```nginx
   server {
       listen 80;
       server_name yourdomain.com;
       return 301 https://$server_name$request_uri;
   }
   
   server {
       listen 443 ssl http2;
       server_name yourdomain.com;
       
       ssl_certificate /path/to/cert.pem;
       ssl_certificate_key /path/to/key.pem;
       
       location / {
           proxy_pass http://backend:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }
   }
   ```

### Scaling Considerations

- **Horizontal Scaling**: Multiple backend instances behind load balancer
- **Database**: Read replicas for read-heavy workloads
- **Caching**: Redis cluster for high availability
- **File Storage**: CDN for global content delivery
- **Background Tasks**: Multiple Celery workers

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes following the coding standards
4. Add tests for new functionality
5. Run the test suite (`./dev.sh test`)
6. Format your code (`./dev.sh format`)
7. Commit your changes (`git commit -m 'feat: add amazing feature'`)
8. Push to the branch (`git push origin feature/amazing-feature`)
9. Open a Pull Request

### Development Guidelines

- **Python**: Follow PEP 8, use type hints
- **API Design**: RESTful principles, consistent naming
- **Testing**: Write unit and integration tests
- **Documentation**: Update API docs and README
- **Commits**: Use conventional commit format
- **Security**: Never commit secrets or credentials

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [FFmpeg](https://ffmpeg.org/) - Video processing powerhouse
- [PostgreSQL](https://www.postgresql.org/) - Advanced open source database
- [Redis](https://redis.io/) - In-memory data structure store
- [MinIO](https://min.io/) - High performance object storage

## 📞 Support

- 🐛 **Bug Reports**: [Create an issue](https://github.com/yourusername/vstream/issues)
- 💡 **Feature Requests**: [Create an issue](https://github.com/yourusername/vstream/issues)
- 📖 **Documentation**: Check the `/docs` endpoint when running
- 💬 **Discussions**: [GitHub Discussions](https://github.com/yourusername/vstream/discussions)

---

**VStream** - Your complete self-hosted video streaming solution 🎬✨