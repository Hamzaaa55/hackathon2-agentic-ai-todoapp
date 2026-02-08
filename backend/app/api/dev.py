"""
Development/Test Utilities API
==============================

🎯 PURPOSE:
Endpoints for development and testing purposes.
These should be DISABLED in production!

Includes:
- Test login endpoint (get JWT without frontend)
- Health checks
- Debug utilities
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_session, get_supabase_client


# ============================================
# Create Router
# ============================================
router = APIRouter()
settings = get_settings()


# ============================================
# Request/Response Schemas
# ============================================
class LoginRequest(BaseModel):
    """Login request with email and password."""
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Login response with JWT token."""
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    message: str


class SignupRequest(BaseModel):
    """Signup request."""
    email: EmailStr
    password: str
    full_name: str = None


# ============================================
# POST /dev/login - Get JWT Token for Testing
# ============================================
@router.post("/login", response_model=LoginResponse)
async def dev_login(
    credentials: LoginRequest,
):
    """
    🧪 DEVELOPMENT ONLY - Get JWT token for API testing.
    
    This endpoint allows you to login and get a JWT token
    without needing a frontend. Use this token in 
    Authorization header for other endpoints.
    
    Args:
        credentials: Email and password
        
    Returns:
        LoginResponse: JWT token and user info
    """
    try:
        # Use Supabase client to authenticate
        supabase = get_supabase_client()
        
        # Sign in with email/password
        response = supabase.auth.sign_in_with_password({
            "email": credentials.email,
            "password": credentials.password,
        })
        
        # Extract token and user info
        session = response.session
        user = response.user
        
        if not session or not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        
        return LoginResponse(
            access_token=session.access_token,
            user_id=str(user.id),
            email=user.email,
            message="✅ Login successful! Use this token in Authorization header.",
        )
        
    except Exception as e:
        error_msg = str(e)
        if "Invalid login credentials" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {error_msg}",
        )


# ============================================
# POST /dev/signup - Create Test User
# ============================================
@router.post("/signup", response_model=LoginResponse)
async def dev_signup(
    data: SignupRequest,
):
    """
    🧪 DEVELOPMENT ONLY - Create a test user.
    
    Creates a new user in Supabase Auth and returns JWT token.
    
    Args:
        data: Email, password, and optional full_name
        
    Returns:
        LoginResponse: JWT token and user info
    """
    try:
        supabase = get_supabase_client()
        
        # Sign up new user
        response = supabase.auth.sign_up({
            "email": data.email,
            "password": data.password,
            "options": {
                "data": {
                    "full_name": data.full_name,
                }
            }
        })
        
        session = response.session
        user = response.user
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup failed",
            )
        
        # If email confirmation is disabled, we get session immediately
        if session:
            return LoginResponse(
                access_token=session.access_token,
                user_id=str(user.id),
                email=user.email,
                message="✅ Signup successful! Use this token in Authorization header.",
            )
        else:
            # Email confirmation required
            return LoginResponse(
                access_token="",
                user_id=str(user.id),
                email=user.email,
                message="⚠️ Check email for confirmation link, then login.",
            )
        
    except Exception as e:
        error_msg = str(e)
        if "already registered" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered. Try login instead.",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Signup failed: {error_msg}",
        )


# ============================================
# GET /dev/test-db - Test Database Connection
# ============================================
@router.get("/test-db")
async def test_database(
    session: AsyncSession = Depends(get_session),
):
    """Test database connectivity."""
    try:
        from sqlmodel import text
        result = await session.execute(text("SELECT 1"))
        return {"status": "connected", "result": result.scalar()}
    except Exception as e:
        return {"status": "error", "message": str(e)}
