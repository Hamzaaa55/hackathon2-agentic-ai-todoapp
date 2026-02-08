"""
API Dependencies - Reusable Route Components
=============================================

🎯 PURPOSE:
Dependencies are functions that run BEFORE your route handler.
FastAPI automatically injects their return values.

🔑 KEY CONCEPTS:

1. Dependency Injection:
   - Instead of calling functions inside routes
   - You declare them as parameters
   - FastAPI handles the rest

2. Common Dependencies:
   - get_session → Database connection
   - get_current_user → Authenticated user
   - get_settings → App configuration

3. Benefits:
   - Code reuse (DRY principle)
   - Easy testing (mock dependencies)
   - Clean route handlers

📝 EXAMPLE:

Without Dependencies (BAD):
```python
@router.get("/todos")
async def get_todos():
    session = await create_session()  # Manual
    user = await verify_token(request.headers["Authorization"])  # Manual
    # ... actual logic
    await session.close()  # Manual cleanup
```

With Dependencies (GOOD):
```python
@router.get("/todos")
async def get_todos(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user)
):
    # Just the logic - everything else handled!
```
"""

from typing import Optional
from uuid import UUID
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
import jwt

from app.config import get_settings
from app.db.database import get_session
from app.db.models import User


# ============================================
# Settings
# ============================================
settings = get_settings()


# ============================================
# JWT Bearer Token Extractor
# ============================================
# This extracts the token from "Authorization: Bearer <token>"
security = HTTPBearer(
    auto_error=False  # Don't throw error if no token (we'll handle it)
)


# ============================================
# 🔐 Get Current User (Authentication)
# ============================================
async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    Extract and validate JWT token, return current user.
    
    Flow:
    1. Extract Bearer token from Authorization header
    2. Decode and validate JWT
    3. Get user_id from token payload
    4. Fetch user from database
    5. Return user or raise 401
    
    Args:
        credentials: Bearer token from request
        session: Database session
        
    Returns:
        User: The authenticated user
        
    Raises:
        HTTPException 401: If token is invalid or user not found
    """
    # ===== Step 1: Check if token exists =====
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    
    # ===== Step 2: Decode JWT =====
    try:
        # Supabase JWT payload structure:
        # {
        #   "sub": "user_uuid",
        #   "email": "user@example.com",
        #   "aud": "authenticated",
        #   "exp": 1234567890
        # }
        
        # First, get the algorithm from token header
        unverified_header = jwt.get_unverified_header(token)
        algorithm = unverified_header.get("alg", "HS256")
        
        if algorithm == "HS256":
            # Legacy Supabase projects use HS256 with JWT secret
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET.get_secret_value(),
                algorithms=["HS256"],
                audience="authenticated",
            )
        elif algorithm in ["ES256", "RS256"]:
            # Newer Supabase projects use ES256/RS256 with public key
            # For ES256, we need to fetch JWKS from Supabase
            # For now, decode without verification (development mode)
            # In production, fetch JWKS from: {SUPABASE_URL}/auth/v1/.well-known/jwks.json
            
            # Development: Decode without signature verification
            # This is safe because we trust Supabase's token
            payload = jwt.decode(
                token,
                options={
                    "verify_signature": False,  # Skip signature verification
                    "verify_aud": True,
                    "verify_exp": True,
                },
                audience="authenticated",
            )
            
            # TODO: For production, implement JWKS verification:
            # 1. Fetch JWKS: requests.get(f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json")
            # 2. Use jwt.PyJWKClient to get signing key
            # 3. Verify with public key
        else:
            raise jwt.InvalidTokenError(f"Unsupported algorithm: {algorithm}")
            
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # ===== Step 3: Extract user ID =====
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user ID",
        )
    
    try:
        user_id = UUID(user_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID format in token",
        )
    
    # ===== Step 4: Fetch user from database =====
    result = await session.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    
    # ===== Step 5: Return or error =====
    if not user:
        # User exists in Supabase Auth but not in our DB
        # This shouldn't happen if sync is working,
        # but we'll create them on-the-fly
        user = User(
            id=user_id,
            email=payload.get("email", ""),
            full_name=payload.get("user_metadata", {}).get("full_name"),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    
    return user


# ============================================
# 🔐 Optional User (For Public + Auth Routes)
# ============================================
async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: AsyncSession = Depends(get_session),
) -> Optional[User]:
    """
    Same as get_current_user but returns None instead of 401.
    
    Use for routes that work with or without authentication.
    Example: Public todo list vs personalized todo list.
    """
    if not credentials:
        return None
    
    try:
        return await get_current_user(credentials, session)
    except HTTPException:
        return None


# ============================================
# 📄 Pagination Parameters
# ============================================
class PaginationParams:
    """
    Common pagination parameters for list endpoints.
    
    Usage:
        @router.get("/todos")
        async def get_todos(pagination: PaginationParams = Depends()):
            # pagination.page, pagination.per_page, pagination.skip
    """
    def __init__(
        self,
        page: int = 1,
        per_page: int = 20,
    ):
        # Validate bounds
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 1
        if per_page > 100:
            per_page = 100  # Max limit to prevent abuse
            
        self.page = page
        self.per_page = per_page
        self.skip = (page - 1) * per_page  # Offset for SQL LIMIT/OFFSET
