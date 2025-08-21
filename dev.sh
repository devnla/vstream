#!/bin/bash

# VStream Development Helper Script
# This script provides common development tasks for the VStream platform

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if Docker is running
check_docker() {
    if ! docker info > /dev/null 2>&1; then
        print_error "Docker is not running. Please start Docker and try again."
        exit 1
    fi
}

# Function to check if docker-compose is available
check_docker_compose() {
    if ! command -v docker-compose &> /dev/null; then
        print_error "docker-compose is not installed. Please install it and try again."
        exit 1
    fi
}

# Function to setup environment
setup_env() {
    print_status "Setting up development environment..."
    
    # Copy environment file if it doesn't exist
    if [ ! -f "backend/.env" ]; then
        print_status "Creating .env file from template..."
        cp backend/.env.example backend/.env
        print_warning "Please review and update backend/.env with your configuration"
    fi
    
    # Create necessary directories
    mkdir -p backend/uploads backend/logs
    
    print_success "Environment setup complete!"
}

# Function to start all services
start_services() {
    print_status "Starting all services..."
    check_docker
    check_docker_compose
    
    docker-compose up -d postgres redis minio
    
    print_status "Waiting for services to be ready..."
    sleep 10
    
    # Check if services are healthy
    if docker-compose ps | grep -q "unhealthy"; then
        print_warning "Some services may not be fully ready. Check with 'docker-compose ps'"
    fi
    
    print_success "Core services started successfully!"
    print_status "PostgreSQL: localhost:5432"
    print_status "Redis: localhost:6379"
    print_status "MinIO: localhost:9000 (Console: localhost:9001)"
}

# Function to start backend
start_backend() {
    print_status "Starting backend service..."
    check_docker
    check_docker_compose
    
    docker-compose up -d backend
    
    print_success "Backend started successfully!"
    print_status "Backend API: http://localhost:8000"
    print_status "API Documentation: http://localhost:8000/docs"
}

# Function to start all services including workers
start_all() {
    print_status "Starting all services including workers..."
    check_docker
    check_docker_compose
    
    docker-compose up -d
    
    print_success "All services started successfully!"
    show_status
}

# Function to stop all services
stop_services() {
    print_status "Stopping all services..."
    check_docker_compose
    
    docker-compose down
    
    print_success "All services stopped!"
}

# Function to show service status
show_status() {
    print_status "Service Status:"
    docker-compose ps
}

# Function to show logs
show_logs() {
    local service=${1:-}
    
    if [ -z "$service" ]; then
        print_status "Showing logs for all services..."
        docker-compose logs -f
    else
        print_status "Showing logs for $service..."
        docker-compose logs -f "$service"
    fi
}

# Function to run database migrations
run_migrations() {
    print_status "Running database migrations..."
    
    docker-compose exec backend alembic upgrade head
    
    print_success "Database migrations completed!"
}

# Function to create new migration
create_migration() {
    local message=${1:-"Auto migration"}
    
    print_status "Creating new migration: $message"
    
    docker-compose exec backend alembic revision --autogenerate -m "$message"
    
    print_success "Migration created successfully!"
}

# Function to reset database
reset_database() {
    print_warning "This will destroy all data in the database. Are you sure? (y/N)"
    read -r response
    
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        print_status "Resetting database..."
        
        docker-compose down
        docker volume rm vstream_postgres_data 2>/dev/null || true
        docker-compose up -d postgres
        
        sleep 10
        
        run_migrations
        
        print_success "Database reset completed!"
    else
        print_status "Database reset cancelled."
    fi
}

# Function to run tests
run_tests() {
    print_status "Running tests..."
    
    docker-compose exec backend pytest -v
    
    print_success "Tests completed!"
}

# Function to format code
format_code() {
    print_status "Formatting code..."
    
    docker-compose exec backend black app/
    docker-compose exec backend flake8 app/
    
    print_success "Code formatting completed!"
}

# Function to show help
show_help() {
    echo "VStream Development Helper"
    echo ""
    echo "Usage: $0 [command]"
    echo ""
    echo "Commands:"
    echo "  setup           Setup development environment"
    echo "  start           Start core services (postgres, redis, minio)"
    echo "  start-backend   Start backend service"
    echo "  start-all       Start all services including workers"
    echo "  stop            Stop all services"
    echo "  status          Show service status"
    echo "  logs [service]  Show logs (optionally for specific service)"
    echo "  migrate         Run database migrations"
    echo "  new-migration   Create new database migration"
    echo "  reset-db        Reset database (WARNING: destroys all data)"
    echo "  test            Run tests"
    echo "  format          Format code with black and check with flake8"
    echo "  help            Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 setup"
    echo "  $0 start"
    echo "  $0 logs backend"
    echo "  $0 new-migration 'Add user profile fields'"
}

# Main script logic
case "${1:-}" in
    setup)
        setup_env
        ;;
    start)
        start_services
        ;;
    start-backend)
        start_backend
        ;;
    start-all)
        start_all
        ;;
    stop)
        stop_services
        ;;
    status)
        show_status
        ;;
    logs)
        show_logs "$2"
        ;;
    migrate)
        run_migrations
        ;;
    new-migration)
        create_migration "$2"
        ;;
    reset-db)
        reset_database
        ;;
    test)
        run_tests
        ;;
    format)
        format_code
        ;;
    help|--help|-h)
        show_help
        ;;
    "")
        show_help
        ;;
    *)
        print_error "Unknown command: $1"
        show_help
        exit 1
        ;;
esac