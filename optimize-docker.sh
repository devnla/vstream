#!/bin/bash

# Docker Build Optimization Script for VStream
# This script enables BuildKit and provides performance optimizations

echo "🚀 Docker Build Optimization for VStream"
echo "=========================================="

# Enable Docker BuildKit for better performance
echo "📦 Enabling Docker BuildKit..."
export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1

# Add to shell profile for persistence
if [[ "$SHELL" == *"zsh"* ]]; then
    PROFILE="$HOME/.zshrc"
elif [[ "$SHELL" == *"bash"* ]]; then
    PROFILE="$HOME/.bashrc"
else
    PROFILE="$HOME/.profile"
fi

if ! grep -q "DOCKER_BUILDKIT=1" "$PROFILE" 2>/dev/null; then
    echo "\n# Docker BuildKit optimization" >> "$PROFILE"
    echo "export DOCKER_BUILDKIT=1" >> "$PROFILE"
    echo "export COMPOSE_DOCKER_CLI_BUILD=1" >> "$PROFILE"
    echo "✅ Added BuildKit environment variables to $PROFILE"
else
    echo "✅ BuildKit already configured in $PROFILE"
fi

# Clean up Docker system to free space
echo "\n🧹 Cleaning up Docker system..."
docker system prune -f
docker builder prune -f

# Show current Docker system usage
echo "\n📊 Current Docker system usage:"
docker system df

# Performance recommendations
echo "\n💡 Performance Optimization Tips:"
echo "1. ✅ BuildKit enabled for faster, cached builds"
echo "2. ✅ Multi-stage builds implemented for smaller images"
echo "3. ✅ Cache mounts added for npm and pip dependencies"
echo "4. ✅ .dockerignore files optimized to exclude unnecessary files"
echo "5. 🔧 Consider using 'docker-compose build --parallel' for parallel builds"
echo "6. 🔧 Use 'docker-compose up --build -d' only when needed"
echo "7. 🔧 For development, use 'docker-compose up -d' without --build"

echo "\n🎯 Quick Build Commands:"
echo "• Fast build (with cache): docker-compose build"
echo "• Parallel build: docker-compose build --parallel"
echo "• Clean build: docker-compose build --no-cache"
echo "• Build specific service: docker-compose build <service_name>"

echo "\n✨ Optimization complete! Your Docker builds should now be faster."
echo "💡 Restart your terminal or run 'source $PROFILE' to apply changes."