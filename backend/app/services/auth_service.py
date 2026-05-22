from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException, status

from app.core.auth import get_password_hash, verify_password
from app.models.users import User
from app.schemas.users import UserCreate

class AuthService:
    @staticmethod
    async def authenticate_user(session: AsyncSession, email: str, password: str) -> User | bool:
        """Verifies email and password against the tenant-specific database."""
        stmt = select(User).where(User.email == email)
        result = await session.execute(stmt)
        user = result.scalars().first()
        
        if not user or not verify_password(password, user.hashed_password):
            return False
        return user

    @staticmethod
    async def create_user(session: AsyncSession, user_in: UserCreate) -> User:
        """Hashes password and saves a new user to the current tenant schema."""
        # Check if user already exists in THIS tenant
        stmt = select(User).where(User.email == user_in.email)
        existing_user = await session.execute(stmt)
        if existing_user.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email already exists in this organization."
            )

        obj_in_data = user_in.model_dump()
        password = obj_in_data.pop("password")
        hashed_password = get_password_hash(password)
        
        db_user = User(
            **obj_in_data,
            hashed_password=hashed_password
        )
        
        session.add(db_user)
        await session.commit()
        await session.refresh(db_user)
        return db_user