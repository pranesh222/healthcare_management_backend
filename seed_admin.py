#!/usr/bin/env python3
"""
Seed script to create an initial admin user for the application.
Run this after setting up the database: python seed_admin.py
"""

import asyncio
import sys
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Add app to path
sys.path.insert(0, ".")

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User, UserRole


async def seed_admin():
    """Create initial admin user"""
    
    # Create async engine
    engine = create_async_engine(
        settings.async_database_url,
        echo=False,
        future=True,
    )
    
    # Create async session factory
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        # Check if admin already exists
        stmt = select(User).where(User.email == "admin@gmail.com")
        result = await session.execute(stmt)
        existing_admin = result.scalars().first()
        
        if existing_admin:
            print("✓ Admin user already exists with email: admin@gmail.com")
            await engine.dispose()
            return
        
        # Create admin user
        admin = User(
            id=uuid.uuid4(),
            email="admin@gmail.com",
            hashed_password=get_password_hash("password123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        
        session.add(admin)
        await session.commit()
        
        print("✓ Admin user created successfully!")
        print(f"  Email: admin@gmail.com")
        print(f"  Password: password123")
        print(f"  Role: ADMIN")
    
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_admin())
