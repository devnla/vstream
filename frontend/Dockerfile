# Use the latest stable Node.js image
FROM node:20-alpine AS builder

# Set working directory
WORKDIR /app

# Copy package files first for better caching
COPY package*.json ./

# Install all dependencies (including devDependencies) with cache mount for faster builds
RUN --mount=type=cache,target=/root/.npm \
    npm ci --silent

# Copy source code (excluding node_modules due to .dockerignore)
COPY . .

# Set build-time environment variables
ARG VITE_API_URL=http://localhost:3000/api/v1
ENV VITE_API_URL=$VITE_API_URL

# Set NODE_ENV to production and build the application
ENV NODE_ENV=production
RUN --mount=type=cache,target=/app/.vite \
    npm run build

# Production stage
FROM nginx:1.25-alpine

# Copy built assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port 80
EXPOSE 80

# Start nginx
CMD ["nginx", "-g", "daemon off;"]