"""
Database Models using SQLModel
==============================

🎯 PURPOSE:
Define our database tables using SQLModel - a library that combines:
- SQLAlchemy (database ORM)
- Pydantic (data validation)

🔑 KEY CONCEPTS:

1. SQLModel:
   - `table=True` -> This is a database table
   - `table=False` (default) -> This is just a Pydantic model

2. Field():
   - `primary_key=True` -> This is the unique ID
   - `foreign_key="table.column"` -> Links to another table
   - `index=True` -> Create database index (faster searches)
   - `default_factory` -> Function to generate default value

3. Relationship():
   - Links between tables (User has many Todos)
   - `back_populates` -> Two-way relationship

4. UUID vs Integer IDs:
   - We use UUID because Supabase Auth uses UUIDs
   - More secure (can't guess user IDs)

📝 DESIGN DECISIONS:

1. Todo.embedding (Vector):
   - 1536 dimensions (OpenAI/NVIDIA embedding size)
   - Enables semantic search: "health stuff" finds "gym", "doctor"

2. Todo.source_type:
   - Track where todo came from: text, voice, image
   - Useful for analytics and debugging

3. Todo.metadata (JSONB):
   - Flexible storage for AI-extracted data
   - Example: {"confidence": 0.95, "entities": ["Boss", "2 PM"]}

4. ChatHistory.tool_calls:
   - Store MCP tool invocations
   - Enables conversation replay and debugging
"""

from typing import Optional, List
from datetime import datetime
from uuid import UUID, uuid4
from sqlmodel import Field, SQLModel, Relationship, Column
from sqlalchemy import Text, JSON
from pgvector.sqlalchemy import Vector


# ============================================
# 👤 USER MODEL
# ============================================
class User(SQLModel, table=True):
    """
    User table - synced from Supabase Auth
    
    When someone signs up via Supabase, we create a matching
    record here to store app-specific data.
    
    Why separate from Supabase Auth?
    - Auth handles: email, password, OAuth
    - This handles: app data, relationships
    """
    __tablename__ = "users"
    
    # Primary key - matches Supabase Auth user ID
    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
        description="Matches Supabase Auth user ID"
    )
    
    # User info
    email: str = Field(
        index=True,
        unique=True,
        description="User's email address"
    )
    full_name: Optional[str] = Field(
        default=None,
        description="User's display name"
    )
    avatar_url: Optional[str] = Field(
        default=None,
        description="Profile picture URL"
    )
    
    # Timestamps
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When user was created"
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Last update time"
    )
    
    # ============================================
    # Relationships (one user -> many todos/chats)
    # ============================================
    todos: List["Todo"] = Relationship(back_populates="user")
    chat_history: List["ChatHistory"] = Relationship(back_populates="user")
    mcp_connections: List["MCPConnection"] = Relationship(back_populates="user")


# ============================================
# 🏷️ TAG MODEL
# ============================================
class Tag(SQLModel, table=True):
    """
    Tags for categorizing todos (e.g., Work, Health, Personal)
    
    Why separate table?
    - Reusable across todos
    - Consistent colors and names
    - Easy to query "all Work tasks"
    """
    __tablename__ = "tags"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(unique=True, index=True, description="Tag name")
    color: str = Field(default="#3B82F6", description="Hex color code")
    
    # Relationship to TodoTag junction table
    todo_tags: List["TodoTag"] = Relationship(back_populates="tag")


# ============================================
# 📋 TODO MODEL (The Main Star!)
# ============================================
class Todo(SQLModel, table=True):
    """
    Todo items - the core of our app!
    
    This isn't just a simple todo - it has AI superpowers:
    - Vector embeddings for semantic search
    - Source tracking (text/voice/image)
    - Flexible metadata for AI-extracted info
    """
    __tablename__ = "todos"
    
    # Primary Key
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    
    # ============================================
    # Core Todo Fields
    # ============================================
    title: str = Field(
        index=True,
        description="Todo title (required)"
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),  # Use TEXT for longer content
        description="Detailed description"
    )
    is_completed: bool = Field(
        default=False,
        index=True,  # Index for filtering done/pending
        description="Is this task complete?"
    )
    due_date: Optional[datetime] = Field(
        default=None,
        index=True,  # Index for date-based queries
        description="When is this due?"
    )
    priority: str = Field(
        default="medium",
        description="low, medium, high"
    )
    
    # ============================================
    # 🤖 AI-Specific Fields
    # ============================================
    
    # Vector embedding for semantic search
    # 1536 dimensions = standard for OpenAI/NVIDIA embeddings
    # TODO: Enable pgvector extension in Supabase first:
    #       Run in Supabase SQL Editor: CREATE EXTENSION IF NOT EXISTS vector;
    # embedding: Optional[List[float]] = Field(
    #     default=None,
    #     sa_column=Column(Vector(1536)),
    #     description="Vector embedding for semantic search"
    # )
    
    # Where did this todo come from?
    source_type: str = Field(
        default="text",
        description="Origin: text, voice, image"
    )
    
    # If created from voice/image, store the file URL
    s3_url: Optional[str] = Field(
        default=None,
        description="S3 URL of source file (voice/image)"
    )
    
    # Flexible storage for AI-extracted data
    # Example: {"raw_input": "kal gym", "entities": ["gym"], "intent": "create_task"}
    extra_data: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON),
        description="JSONB - AI extracted metadata"
    )
    
    # ============================================
    # Timestamps
    # ============================================
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    # ============================================
    # Foreign Key - belongs to a user
    # ============================================
    user_id: UUID = Field(
        foreign_key="users.id",
        index=True,
        description="Owner of this todo"
    )
    
    # Relationships
    user: Optional[User] = Relationship(back_populates="todos")
    todo_tags: List["TodoTag"] = Relationship(back_populates="todo")


# ============================================
# 🔗 TODO-TAG JUNCTION TABLE
# ============================================
class TodoTag(SQLModel, table=True):
    """
    Many-to-many relationship between Todos and Tags
    
    Why junction table?
    - One todo can have multiple tags
    - One tag can be on multiple todos
    
    Example:
    - Todo: "Gym tomorrow" -> Tags: [Health, Personal]
    - Tag: Health -> Todos: [Gym, Doctor visit, Meditation]
    """
    __tablename__ = "todo_tags"
    
    # Composite primary key (both columns together)
    todo_id: UUID = Field(
        foreign_key="todos.id",
        primary_key=True
    )
    tag_id: UUID = Field(
        foreign_key="tags.id",
        primary_key=True
    )
    
    # Relationships
    todo: Optional[Todo] = Relationship(back_populates="todo_tags")
    tag: Optional[Tag] = Relationship(back_populates="todo_tags")


# ============================================
# 💬 CHAT HISTORY MODEL
# ============================================
class ChatHistory(SQLModel, table=True):
    """
    Store conversation history with the AI agent
    
    This enables:
    - Context awareness (agent remembers past messages)
    - Conversation replay
    - Analytics on user queries
    """
    __tablename__ = "chat_history"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    
    # Who said this?
    role: str = Field(
        description="user, assistant, or system"
    )
    
    # What was said?
    content: str = Field(
        sa_column=Column(Text),
        description="Message content"
    )
    
    # If agent used tools, store the calls
    # Example: [{"tool": "create_todo", "args": {"title": "Gym"}}]
    tool_calls: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON),
        description="JSONB - MCP tool invocations"
    )
    
    # Timestamp
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Foreign Key
    user_id: UUID = Field(foreign_key="users.id", index=True)
    
    # Relationship
    user: Optional[User] = Relationship(back_populates="chat_history")


# ============================================
# 🔌 MCP CONNECTION MODEL
# ============================================
class MCPConnection(SQLModel, table=True):
    """
    Store user's connected MCP servers
    
    This allows users to connect their own tools:
    - GitHub MCP server
    - Calendar MCP server
    - Custom company tools
    
    Our app acts as an MCP CLIENT that connects to these SERVERS.
    """
    __tablename__ = "mcp_connections"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    
    # Server identification
    server_name: str = Field(
        description="Display name (e.g., 'My GitHub')"
    )
    server_url: str = Field(
        description="MCP server URL"
    )
    
    # Configuration (auth tokens, settings)
    config: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON),
        description="JSONB - server-specific config"
    )
    
    # Is this connection active?
    is_active: bool = Field(
        default=True,
        description="Enable/disable connection"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Foreign Key
    user_id: UUID = Field(foreign_key="users.id", index=True)
    
    # Relationship
    user: Optional[User] = Relationship(back_populates="mcp_connections")
