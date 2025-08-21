import asyncio
from app.core.database import get_db
from app.models.user import User
from sqlalchemy import select

async def check_user():
    async for db in get_db():
        result = await db.execute(select(User).where(User.email == 'admin@vstream.com'))
        user = result.scalar_one_or_none()
        if user:
            print(f'User found: {user.email}, Active: {user.is_active}, Superuser: {user.is_superuser}')
        else:
            print('Admin user not found')
        
        # Also check total user count
        count_result = await db.execute(select(User))
        users = count_result.scalars().all()
        print(f'Total users in database: {len(users)}')
        for u in users:
            print(f'  - {u.email} (active: {u.is_active})')
        break

if __name__ == '__main__':
    asyncio.run(check_user())