"""
Configuration Management using Pydantic Settings
================================================

🎯 PURPOSE:
This file centralizes ALL configuration for the application.
Instead of hardcoding values, we load them from environment variables.

🔑 KEY CONCEPTS:

1. BaseSettings (from pydantic-settings):
   - Automatically reads from .env file
   - Validates types (str, int, bool)
   - Provides default values

2. @lru_cache:
   - Creates settings object ONCE and reuses it
   - Performance optimization (don't read .env every time)

3. SecretStr:
   - Special type for sensitive data
   - Won't be printed in logs accidentally

📝 USAGE:
    from app.config import get_settings
    settings = get_settings()
    print(settings.SUPABASE_URL)
"""

from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr


class Settings(BaseSettings):
    """
    Application Settings - loaded from .env file
    
    Each field here corresponds to an environment variable.
    Example: SUPABASE_URL in .env -> settings.SUPABASE_URL in code
    """
    
    # ============================================
    # 🏠 Application Settings
    # ============================================
    APP_NAME: str = "AI Todo System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False  # Set True in development
    
    # ============================================
    # 🗄️ Supabase Configuration
    # ============================================
    # Supabase provides: Database + Auth + Realtime
    SUPABASE_URL: str  # Required - no default
    SUPABASE_ANON_KEY: str  # Public key for client
    SUPABASE_SERVICE_KEY: SecretStr  # Private key for backend
    SUPABASE_JWT_SECRET: SecretStr  # For verifying auth tokens
    
    # Direct PostgreSQL connection (for SQLModel)
    DATABASE_URL: str  # postgresql://user:pass@host:port/db
    
    # ============================================
    # 🤖 NVIDIA NIM Configuration
    # ============================================
    # NVIDIA provides free LLM inference via OpenAI-compatible API
    # Single model for text AND vision (multimodal)
    NVIDIA_API_KEY: SecretStr
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "meta/llama-4-maverick-17b-128e-instruct"
    
    # ============================================
    # ☁️ AWS Configuration
    # ============================================
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[SecretStr] = None
    AWS_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str = "hackathon-todo-assets"
    
    # AWS SES (Email)
    SES_FROM_EMAIL: Optional[str] = None
    
    # ============================================
    # 🎙️ Voice Processing (Groq Whisper)
    # ============================================
    # Groq provides FREE Whisper API - super fast!
    GROQ_API_KEY: Optional[SecretStr] = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_WHISPER_MODEL: str = "whisper-large-v3"
    
    # ============================================
    # 🔧 Pydantic Settings Config
    # ============================================
    model_config = SettingsConfigDict(
        # Load from .env file in backend folder
        env_file=".env",
        env_file_encoding="utf-8",
        # Don't throw error for extra env vars
        extra="ignore",
        # Case sensitive env var names
        case_sensitive=True,
    )


@lru_cache()  # Cache the settings object (singleton pattern)
def get_settings() -> Settings:
    """
    Get application settings.
    
    Uses @lru_cache to ensure we only create one Settings instance.
    This is called a 'Singleton' pattern - one instance shared everywhere.
    
    Returns:
        Settings: The application settings object
    """
    return Settings()
