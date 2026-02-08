"""
FastAPI Application Entry Point
===============================

🎯 PURPOSE:
This is where our FastAPI app starts! It's the "main.py" that:
- Creates the FastAPI app
- Sets up routes (API endpoints)
- Handles startup/shutdown events
- Configures middleware (CORS, etc.)

🔑 KEY CONCEPTS:

1. FastAPI Instance:
   - The `app` object is our web application
   - It receives HTTP requests and returns responses

2. Lifespan (Startup/Shutdown):
   - @asynccontextmanager decorator
   - Code before `yield` runs on startup
   - Code after `yield` runs on shutdown

3. CORS (Cross-Origin Resource Sharing):
   - Allows frontend (different domain) to call our API
   - Without this, browser blocks requests!

4. Routers:
   - Organize endpoints into logical groups
   - Each file in api/ has its own router
   - Included with app.include_router()

📝 HOW FASTAPI WORKS:

Request Flow:
   Browser → CORS Check → Auth Middleware → Route Handler → Response
   
Example:
   GET /api/v1/todos
   → FastAPI receives request
   → Checks CORS (allowed origins)
   → Validates JWT token
   → Calls get_todos() function
   → Returns JSON response
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.database import init_db


# ============================================
# Get settings
# ============================================
settings = get_settings()


# ============================================
# Lifespan (Startup/Shutdown Events)
# ============================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    
    Startup (before yield):
    - Initialize database (create tables)
    - Connect to external services
    - Load ML models (if any)
    
    Shutdown (after yield):
    - Close database connections
    - Cleanup resources
    """
    # ===== STARTUP =====
    print("🚀 Starting AI Todo System...")
    
    # Initialize database tables
    await init_db()
    print("✅ Database initialized")
    
    yield  # App is running here
    
    # ===== SHUTDOWN =====
    print("👋 Shutting down AI Todo System...")


# ============================================
# Create FastAPI Application
# ============================================
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
    🚀 AI-Native Agentic Todo System
    
    A next-level todo app powered by:
    - NVIDIA LLMs for intelligent task creation
    - Voice input with Whisper
    - Image-to-task with Vision AI
    - MCP Protocol for tool extensibility
    """,
    docs_url="/docs",  # Swagger UI
    redoc_url="/redoc",  # ReDoc UI
    lifespan=lifespan,
)


# ============================================
# CORS Middleware
# ============================================
# Allow frontend (running on different port) to call our API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Next.js development
        "http://localhost:5173",  # Vite development
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,  # Allow cookies
    allow_methods=["*"],     # Allow all HTTP methods
    allow_headers=["*"],     # Allow all headers
)


# ============================================
# Health Check Endpoint
# ============================================
@app.get("/", tags=["Health"])
async def root():
    """
    Root endpoint - check if API is running.
    
    Returns:
        dict: Welcome message and version
    """
    return {
        "message": f"Welcome to {settings.APP_NAME}!",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for monitoring.
    
    Used by:
    - Load balancers
    - Kubernetes probes
    - Monitoring systems
    
    Returns:
        dict: Status and timestamp
    """
    from datetime import datetime
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }


# ============================================
# Rate Limiting Setup
# ============================================
from slowapi.errors import RateLimitExceeded
from app.middleware.rate_limit import limiter, rate_limit_exceeded_handler

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)


# ============================================
# Include API Routers
# ============================================
from app.api.auth import router as auth_router
from app.api.todos import router as todos_router
from app.api.dev import router as dev_router  # Development utilities
from app.api.agent import router as agent_router  # AI-powered endpoints
from app.api.voice import router as voice_router  # Voice-to-todo pipeline
from app.api.vision import router as vision_router  # Vision-to-todo pipeline
from app.websocket.routes import router as ws_router  # WebSocket real-time

app.include_router(auth_router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(todos_router, prefix="/api/v1/todos", tags=["Todos"])
app.include_router(dev_router, prefix="/api/v1/dev", tags=["🧪 Development"])
app.include_router(agent_router, prefix="/api/v1/agent", tags=["🤖 AI Agent"])
app.include_router(voice_router, prefix="/api/v1/voice", tags=["🎤 Voice"])
app.include_router(vision_router, prefix="/api/v1/vision", tags=["📷 Vision"])
app.include_router(ws_router, tags=["🔌 WebSocket"])


# ============================================
# For running with `python main.py`
# ============================================
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,  # Auto-reload in dev mode
    )
