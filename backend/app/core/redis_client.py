import redis.asyncio as redis
from typing import Optional, Any
import json
import pickle
from datetime import timedelta

from app.core.config import settings

class RedisClient:
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
    
    async def connect(self):
        """Initialize Redis connection"""
        self.redis = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=False,  # We'll handle encoding manually
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30
        )
        return self.redis
    
    async def close(self):
        """Close Redis connection"""
        if self.redis:
            await self.redis.close()
    
    async def ping(self) -> bool:
        """Test Redis connection"""
        if not self.redis:
            await self.connect()
        return await self.redis.ping()
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[int] = None,
        serialize: bool = True
    ) -> bool:
        """Set a key-value pair in Redis"""
        if not self.redis:
            await self.connect()
        
        if serialize:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            elif not isinstance(value, (str, bytes, int, float)):
                value = pickle.dumps(value)
        
        return await self.redis.set(key, value, ex=expire)
    
    async def get(
        self, 
        key: str, 
        deserialize: bool = True,
        default: Any = None
    ) -> Any:
        """Get a value from Redis"""
        if not self.redis:
            await self.connect()
        
        value = await self.redis.get(key)
        if value is None:
            return default
        
        if deserialize and isinstance(value, bytes):
            try:
                # Try JSON first
                return json.loads(value.decode('utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError):
                try:
                    # Try pickle
                    return pickle.loads(value)
                except:
                    # Return as string
                    return value.decode('utf-8')
        
        return value
    
    async def delete(self, *keys: str) -> int:
        """Delete keys from Redis"""
        if not self.redis:
            await self.connect()
        return await self.redis.delete(*keys)
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in Redis"""
        if not self.redis:
            await self.connect()
        return bool(await self.redis.exists(key))
    
    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration for a key"""
        if not self.redis:
            await self.connect()
        return await self.redis.expire(key, seconds)
    
    async def incr(self, key: str, amount: int = 1) -> int:
        """Increment a key's value"""
        if not self.redis:
            await self.connect()
        return await self.redis.incr(key, amount)
    
    async def decr(self, key: str, amount: int = 1) -> int:
        """Decrement a key's value"""
        if not self.redis:
            await self.connect()
        return await self.redis.decr(key, amount)
    
    async def hset(self, name: str, mapping: dict) -> int:
        """Set hash fields"""
        if not self.redis:
            await self.connect()
        return await self.redis.hset(name, mapping=mapping)
    
    async def hget(self, name: str, key: str) -> Any:
        """Get hash field value"""
        if not self.redis:
            await self.connect()
        return await self.redis.hget(name, key)
    
    async def hgetall(self, name: str) -> dict:
        """Get all hash fields"""
        if not self.redis:
            await self.connect()
        return await self.redis.hgetall(name)
    
    async def hdel(self, name: str, *keys: str) -> int:
        """Delete hash fields"""
        if not self.redis:
            await self.connect()
        return await self.redis.hdel(name, *keys)
    
    async def sadd(self, name: str, *values: Any) -> int:
        """Add members to a set"""
        if not self.redis:
            await self.connect()
        return await self.redis.sadd(name, *values)
    
    async def srem(self, name: str, *values: Any) -> int:
        """Remove members from a set"""
        if not self.redis:
            await self.connect()
        return await self.redis.srem(name, *values)
    
    async def smembers(self, name: str) -> set:
        """Get all members of a set"""
        if not self.redis:
            await self.connect()
        return await self.redis.smembers(name)
    
    async def sismember(self, name: str, value: Any) -> bool:
        """Check if value is member of set"""
        if not self.redis:
            await self.connect()
        return await self.redis.sismember(name, value)

# Global Redis client instance
redis_client = RedisClient()

# Cache decorators and utilities
class CacheManager:
    def __init__(self, redis_client: RedisClient):
        self.redis = redis_client
    
    def cache_key(self, prefix: str, *args, **kwargs) -> str:
        """Generate cache key"""
        key_parts = [prefix]
        key_parts.extend(str(arg) for arg in args)
        key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))
        return ":".join(key_parts)
    
    async def get_or_set(
        self, 
        key: str, 
        func, 
        expire: int = 3600,
        *args, 
        **kwargs
    ):
        """Get from cache or execute function and cache result"""
        cached = await self.redis.get(key)
        if cached is not None:
            return cached
        
        result = await func(*args, **kwargs) if callable(func) else func
        await self.redis.set(key, result, expire=expire)
        return result

cache_manager = CacheManager(redis_client)