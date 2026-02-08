"""
Pydantic Schemas for API Request/Response Validation
====================================================

🎯 PURPOSE:
Define data structures for API input/output. Pydantic validates
incoming data and serializes outgoing data.

🔑 KEY CONCEPTS:

1. Schemas vs Models:
   - Models (SQLModel) = Database tables
   - Schemas (Pydantic) = API data structures
   
   Why separate?
   - API doesn't expose everything (e.g., password hash)
   - Different shapes for create vs read vs update

2. Naming Convention:
   - {Name}Create  → POST request body
   - {Name}Update  → PATCH request body  
   - {Name}Read    → GET response
   - {Name}Base    → Shared fields

3. Field Validation:
   - Pydantic validates types automatically
   - Custom validators for complex rules
   - Clear error messages for invalid data

📝 EXAMPLE FLOW:

   POST /todos {"title": "Go to gym"}
        ↓
   TodoCreate(title="Go to gym")  # Validated
        ↓
   Todo(id=uuid, title="Go to gym", ...)  # Created in DB
        ↓
   TodoRead(id=uuid, title="Go to gym", ...)  # Response
"""

from typing import Optional, List
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


# ============================================
# 👤 USER SCHEMAS
# ============================================

class UserBase(BaseModel):
    """Base user fields shared across schemas."""
    email: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None


class UserCreate(UserBase):
    """
    Schema for creating a new user.
    
    Used when syncing from Supabase Auth.
    """
    id: UUID  # Must match Supabase Auth ID


class UserRead(UserBase):
    """
    Schema for reading user data.
    
    Returned by API endpoints.
    """
    id: UUID
    created_at: datetime
    
    class Config:
        from_attributes = True  # Enable ORM mode


class UserUpdate(BaseModel):
    """
    Schema for updating user.
    
    All fields optional (partial update).
    """
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None


# ============================================
# 🏷️ TAG SCHEMAS
# ============================================

class TagBase(BaseModel):
    """Base tag fields."""
    name: str
    color: str = "#3B82F6"


class TagCreate(TagBase):
    """Create a new tag."""
    pass


class TagRead(TagBase):
    """Read tag data."""
    id: UUID
    
    class Config:
        from_attributes = True


# ============================================
# 📋 TODO SCHEMAS
# ============================================

class TodoBase(BaseModel):
    """
    Base todo fields - shared logic.
    
    Note: We don't include embedding here - that's internal.
    """
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    due_date: Optional[datetime] = None
    priority: str = Field(default="medium")
    
    @field_validator('priority')
    @classmethod
    def validate_priority(cls, v: str) -> str:
        """
        Ensure priority is one of: low, medium, high.
        
        This is called automatically when data is parsed.
        """
        allowed = ["low", "medium", "high"]
        if v.lower() not in allowed:
            raise ValueError(f"Priority must be one of: {allowed}")
        return v.lower()


class TodoCreate(TodoBase):
    """
    Schema for creating a new todo.
    
    Used by POST /todos endpoint.
    """
    tags: Optional[List[str]] = Field(
        default=None,
        description="List of tag names to attach"
    )


class TodoSmartCreate(BaseModel):
    """
    Schema for AI-powered todo creation.
    
    User gives natural language, AI extracts structured data.
    Example: "Remind me to call Boss at 5 PM tomorrow"
    """
    text: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Natural language task description"
    )


class TodoUpdate(BaseModel):
    """
    Schema for updating a todo.
    
    All fields optional for partial update.
    """
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    is_completed: Optional[bool] = None
    due_date: Optional[datetime] = None
    priority: Optional[str] = None
    
    @field_validator('priority')
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed = ["low", "medium", "high"]
        if v.lower() not in allowed:
            raise ValueError(f"Priority must be one of: {allowed}")
        return v.lower()


class TodoRead(TodoBase):
    """
    Schema for reading todo data.
    
    Returned by API endpoints.
    """
    id: UUID
    is_completed: bool
    source_type: str
    s3_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    user_id: UUID
    tags: List[TagRead] = []
    
    class Config:
        from_attributes = True


class TodoList(BaseModel):
    """
    Paginated list of todos.
    
    Used for GET /todos with pagination.
    """
    todos: List[TodoRead]
    total: int
    page: int
    per_page: int


# ============================================
# 🔍 SEARCH SCHEMAS
# ============================================

class SearchQuery(BaseModel):
    """
    Schema for semantic search.
    
    Uses vector similarity to find related todos.
    """
    query: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Search query (natural language)"
    )
    limit: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum results to return"
    )


class SearchResult(BaseModel):
    """Search result with similarity score."""
    todo: TodoRead
    similarity: float = Field(
        ...,
        ge=0,
        le=1,
        description="Similarity score (0-1)"
    )
