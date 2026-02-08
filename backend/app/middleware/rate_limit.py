"""
Rate Limiting Middleware
========================

🎯 PURPOSE:
Protect API from abuse by limiting requests per user/IP.

🔑 LIMITS:
- General API: 60 requests/minute
- AI Endpoints: 20 requests/minute (expensive operations)
- Auth: 10 requests/minute (prevent brute force)

📝 USAGE:
    from app.middleware.rate_limit import limiter, rate_limit_exceeded_handler
    
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
"""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse


def get_user_identifier(request: Request) -> str:
    """
    Get unique identifier for rate limiting.
    Uses user ID if authenticated, otherwise IP address.
    """
    # Check for authenticated user
    if hasattr(request.state, "user") and request.state.user:
        return f"user:{request.state.user.id}"
    
    # Fall back to IP address
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    
    return get_remote_address(request) or "unknown"


# Create limiter instance
limiter = Limiter(key_func=get_user_identifier)


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Custom handler for rate limit exceeded."""
    return JSONResponse(
        status_code=429,
        content={
            "error": "Rate limit exceeded",
            "message": "Too many requests. Please slow down.",
            "retry_after": exc.detail,
        },
    )


# ============================================
# Rate Limit Decorators
# ============================================
# Usage in routes:
#   @router.get("/")
#   @limiter.limit("60/minute")
#   async def my_endpoint(request: Request):
#       ...

# Predefined limits
LIMIT_STANDARD = "60/minute"      # Normal endpoints
LIMIT_AI = "20/minute"            # AI-powered endpoints (expensive)
LIMIT_UPLOAD = "10/minute"        # File uploads
LIMIT_AUTH = "10/minute"          # Auth endpoints
