from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.core.config import settings
from app.models.user import User

logger = logging.getLogger(__name__)

async def create_superuser() -> None:
    """Create the first superuser if it doesn't exist"""
    async with AsyncSessionLocal() as db:
        try:
            # Check if superuser already exists
            result = await db.execute(
                select(User).where(
                    (User.email == settings.FIRST_SUPERUSER) | 
                    (User.is_superuser == True)
                )
            )
            existing_superuser = result.scalar_one_or_none()
            
            if existing_superuser:
                logger.info(f"Superuser already exists: {existing_superuser.email}")
                return
            
            # Create superuser
            hashed_password = get_password_hash(settings.FIRST_SUPERUSER_PASSWORD)
            
            # Extract username from email
            username = settings.FIRST_SUPERUSER.split('@')[0]
            
            superuser = User(
                username=username,
                email=settings.FIRST_SUPERUSER,
                hashed_password=hashed_password,
                display_name="Administrator",
                is_active=True,
                is_verified=True,
                is_superuser=True
            )
            
            db.add(superuser)
            await db.commit()
            await db.refresh(superuser)
            
            logger.info(f"Superuser created successfully: {superuser.email}")
            
        except Exception as e:
            logger.error(f"Failed to create superuser: {e}")
            await db.rollback()
            raise