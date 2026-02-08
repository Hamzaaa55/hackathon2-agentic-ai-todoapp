"""
Database Connection Setup
=========================

🎯 PURPOSE:
Create and manage database connections using async SQLAlchemy.

🔑 KEY CONCEPTS:

1. Async Engine:
   - Non-blocking database calls
   - Better performance for web apps
   - Uses asyncpg driver for PostgreSQL

2. Session:
   - Unit of work pattern
   - Groups operations together
   - Auto-rollback on errors

3. Dependency Injection:
   - `get_session` is a FastAPI dependency
   - Provides database session to route handlers
   - Auto-closes session after request

📝 WHY ASYNC?
Traditional: 
   Request → Wait for DB → Response  (thread blocked!)
   
Async:
   Request → DB query starts → Handle other requests → DB done → Response
   (no waiting, no blocking!)
"""

from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel

from app.config import get_settings


# ============================================
# Get settings
# ============================================
settings = get_settings()


# ============================================
# Create Async Engine
# ============================================
# Convert postgresql:// to postgresql+asyncpg://
# asyncpg is the async driver for PostgreSQL
def get_database_url() -> str:
    """
    Convert standard PostgreSQL URL to async format.
    
    Standard:  postgresql://user:pass@host:port/db
    Async:     postgresql+asyncpg://user:pass@host:port/db
    """
    url = settings.DATABASE_URL
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


# Create the async engine
# echo=True will print all SQL queries (useful for debugging)
async_engine = create_async_engine(
    get_database_url(),
    echo=settings.DEBUG,  # Print SQL in debug mode
    future=True,
)


# ============================================
# Session Factory
# ============================================
# Creates new sessions for each request
async_session_maker = sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Keep data accessible after commit
)


# ============================================
# Database Dependency
# ============================================
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI Dependency - provides database session.
    
    Usage in routes:
        @router.get("/todos")
        async def get_todos(session: AsyncSession = Depends(get_session)):
            result = await session.execute(select(Todo))
            return result.scalars().all()
    
    The session is automatically closed after the request.
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ============================================
# Database Initialization
# ============================================
async def init_db() -> None:
    """
    Create all tables defined in models.py
    
    This is called on app startup to ensure tables exist.
    In production, you'd use Alembic migrations instead.
    """
    async with async_engine.begin() as conn:
        # Import models to register them with SQLModel
        from app.db.models import User, Todo, Tag, TodoTag, ChatHistory, MCPConnection
        
        # Create tables (won't recreate existing ones)
        await conn.run_sync(SQLModel.metadata.create_all)


# ============================================
# Supabase Client
# ============================================
from supabase import create_client, Client


def get_supabase_client() -> Client:
    """
    Get Supabase client for auth and realtime features.
    
    We use Supabase for:
    - Authentication (login, signup, OAuth)
    - Realtime subscriptions (optional)
    - Storage (optional alternative to S3)
    
    But for database queries, we use SQLModel directly
    (more control, async support, complex queries).
    """
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY
    )
