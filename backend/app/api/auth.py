"""
Authentication API Routes
=========================

🎯 PURPOSE:
Handle user authentication sync with Supabase.

🔑 KEY CONCEPT:

Supabase Auth handles:
- Login/Signup (frontend calls Supabase directly)
- Password reset
- OAuth (Google, GitHub)
- JWT tokens

Our Backend handles:
- Syncing user to our database
- App-specific user data (preferences, settings)
- Validating JWT tokens

📝 FLOW:

1. User signs up via Supabase (frontend)
2. Supabase creates auth user
3. Frontend calls POST /api/v1/auth/sync
4. We create matching record in our DB
5. Now user can access todos, etc.

This separation means:
- Supabase = Identity (who are you?)
- Our DB = App data (what do you have?)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.db.models import User
from app.api.deps import get_current_user
from app.schemas.todo import UserRead, UserUpdate


# ============================================
# Create Router
# ============================================
router = APIRouter()


# ============================================
# POST /sync - Sync User from Supabase
# ============================================
@router.post("/sync", response_model=UserRead)
async def sync_user(
    user: User = Depends(get_current_user),
):
    """
    Sync current user from Supabase to our database.
    
    This endpoint is called after Supabase login/signup.
    The get_current_user dependency automatically creates
    the user if they don't exist.
    
    Returns:
        UserRead: The synced user data
    """
    return user


# ============================================
# GET /me - Get Current User Profile
# ============================================
@router.get("/me", response_model=UserRead)
async def get_me(
    user: User = Depends(get_current_user),
):
    """
    Get current authenticated user's profile.
    
    This is useful for:
    - Displaying user name in UI
    - Checking user settings
    - Verifying authentication
    
    Returns:
        UserRead: Current user data
    """
    return user


# ============================================
# PATCH /me - Update Current User
# ============================================
@router.patch("/me", response_model=UserRead)
async def update_me(
    update_data: UserUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Update current user's profile.
    
    Updatable fields:
    - full_name
    - avatar_url
    
    Args:
        update_data: Fields to update
        
    Returns:
        UserRead: Updated user data
    """
    # Update only provided fields
    update_dict = update_data.model_dump(exclude_unset=True)
    
    for field, value in update_dict.items():
        setattr(user, field, value)
    
    session.add(user)
    await session.commit()
    await session.refresh(user)
    
    return user
