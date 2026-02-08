"""
Agent API Routes - AI-Powered Endpoints
=========================================

🎯 PURPOSE:
AI-powered endpoints that use NVIDIA NIM for intelligent features:
- Smart task creation from natural language
- AI chatbot for task management
- Semantic search (coming soon)

🔑 KEY FEATURES:

1. Smart Create:
   - User says: "Kal gym jana hai"
   - AI extracts: title, date, priority, tags
   - Auto-creates structured todo

2. Chat:
   - Conversational interface
   - Context-aware responses
   - Can execute tool calls (create/query todos)

3. Semantic Search (Phase 3 continued):
   - Find todos by meaning, not just keywords
   - "health stuff" finds "gym", "doctor visit"
"""

from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import User, Todo, ChatHistory
from app.api.deps import get_current_user
from app.services.llm_service import get_llm_service, ParsedTodo
from app.schemas.todo import TodoRead, TagRead


# ============================================
# Create Router
# ============================================
router = APIRouter()


# ============================================
# Request/Response Schemas
# ============================================
class SmartCreateRequest(BaseModel):
    """Request for AI-powered todo creation."""
    text: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Natural language task description",
        examples=["Kal gym jana hai 5 bajey", "Remind me to call Boss tomorrow at 2 PM"]
    )


class SmartCreateResponse(BaseModel):
    """Response from smart todo creation."""
    todo: TodoRead
    parsed: ParsedTodo
    message: str


class ChatRequest(BaseModel):
    """Chat request to AI agent."""
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Message to the AI agent"
    )
    include_history: bool = Field(
        default=True,
        description="Include conversation history for context"
    )


class ChatResponse(BaseModel):
    """Chat response from AI agent."""
    response: str
    timestamp: str


# ============================================
# Helper: Convert Todo to Response
# ============================================
async def todo_to_response(todo: Todo) -> TodoRead:
    """Convert Todo model to TodoRead response."""
    return TodoRead(
        id=todo.id,
        title=todo.title,
        description=todo.description,
        is_completed=todo.is_completed,
        due_date=todo.due_date,
        priority=todo.priority,
        source_type=todo.source_type,
        s3_url=todo.s3_url,
        created_at=todo.created_at,
        updated_at=todo.updated_at,
        user_id=todo.user_id,
        tags=[],  # Simplified, no tags lookup for now
    )


# ============================================
# POST /agent/smart-create - AI Todo Creation
# ============================================
@router.post("/smart-create", response_model=SmartCreateResponse)
async def smart_create_todo(
    request: SmartCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    🤖 AI-Powered Todo Creation
    
    Takes natural language input and creates a structured todo.
    
    Examples:
    - "Kal gym jana hai 5 bajey" → Todo with title "Gym", due tomorrow 5 PM
    - "Urgent: Call boss about deadline" → Todo with high priority
    - "Someday learn guitar" → Todo with low priority
    
    The AI extracts:
    - Title (concise action item)
    - Due date (from relative/absolute time references)
    - Priority (from urgency words)
    - Tags (from context)
    
    Args:
        request: Natural language task description
        
    Returns:
        SmartCreateResponse: Created todo with AI parsing details
    """
    # Get LLM service
    llm = get_llm_service()
    
    # Parse natural language with AI
    parsed = await llm.parse_todo_from_text(request.text)
    
    # Convert due_date string to datetime if present
    due_date = None
    if parsed.due_date:
        try:
            due_date = datetime.fromisoformat(parsed.due_date.replace("Z", "+00:00"))
        except ValueError:
            pass  # Ignore invalid dates
    
    # Create Todo in database
    todo = Todo(
        title=parsed.title,
        description=parsed.description,
        due_date=due_date,
        priority=parsed.priority,
        source_type="text",  # Created via text input
        user_id=user.id,
        extra_data={
            "raw_input": request.text,
            "ai_parsed": True,
            "confidence": parsed.confidence,
            "suggested_tags": parsed.tags,
        },
    )
    
    session.add(todo)
    await session.commit()
    await session.refresh(todo)
    
    # Build response message
    if parsed.confidence >= 0.8:
        message = f"✅ Task created successfully! AI parsed with {parsed.confidence:.0%} confidence."
    elif parsed.confidence >= 0.5:
        message = f"⚠️ Task created with {parsed.confidence:.0%} confidence. Please verify details."
    else:
        message = f"⚡ Basic task created. Consider editing for better accuracy."
    
    return SmartCreateResponse(
        todo=await todo_to_response(todo),
        parsed=parsed,
        message=message,
    )


# ============================================
# POST /agent/chat - AI Chatbot
# ============================================
@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    💬 Chat with AI Task Assistant
    
    Have a conversation with the AI agent about your tasks.
    The agent can:
    - Answer questions about productivity
    - Help plan your day
    - Provide task suggestions
    
    The conversation history is saved for context awareness.
    
    Args:
        request: Chat message
        
    Returns:
        ChatResponse: AI response
    """
    llm = get_llm_service()
    
    # Fetch conversation history if requested
    history = []
    if request.include_history:
        from sqlmodel import select
        
        result = await session.execute(
            select(ChatHistory)
            .where(ChatHistory.user_id == user.id)
            .order_by(ChatHistory.created_at.desc())
            .limit(10)  # Last 10 messages
        )
        chat_records = result.scalars().all()
        
        # Convert to message format (reverse to get chronological order)
        for record in reversed(list(chat_records)):
            history.append({
                "role": record.role,
                "content": record.content,
            })
    
    # Get AI response
    ai_response = await llm.chat(
        message=request.message,
        history=history,
    )
    
    # Save user message to history
    user_message = ChatHistory(
        user_id=user.id,
        role="user",
        content=request.message,
    )
    session.add(user_message)
    
    # Save assistant response to history
    assistant_message = ChatHistory(
        user_id=user.id,
        role="assistant",
        content=ai_response,
    )
    session.add(assistant_message)
    
    await session.commit()
    
    return ChatResponse(
        response=ai_response,
        timestamp=datetime.utcnow().isoformat(),
    )


# ============================================
# GET /agent/suggestions - Get Task Suggestions
# ============================================
@router.get("/suggestions")
async def get_task_suggestions(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    🎯 Get AI-Powered Task Suggestions
    
    Analyzes your pending tasks and suggests:
    - Which task to focus on next
    - Tasks that might be overdue
    - Productivity tips
    
    Returns:
        dict: AI suggestions
    """
    from sqlmodel import select
    
    # Get user's pending todos
    result = await session.execute(
        select(Todo)
        .where(Todo.user_id == user.id)
        .where(Todo.is_completed == False)
        .order_by(Todo.due_date.asc().nullslast())
        .limit(5)
    )
    todos = result.scalars().all()
    
    if not todos:
        return {
            "suggestions": ["You have no pending tasks! Great job keeping up with everything."],
            "focus_task": None,
        }
    
    # Build context for AI
    tasks_text = "\n".join([
        f"- {t.title} (priority: {t.priority}, due: {t.due_date or 'no date'})"
        for t in todos
    ])
    
    llm = get_llm_service()
    
    prompt = f"""Based on these pending tasks, give 2-3 short productivity suggestions:

Tasks:
{tasks_text}

Reply in a friendly, concise way. If any task seems urgent, mention it."""

    suggestions = await llm.chat(prompt)
    
    return {
        "suggestions": suggestions,
        "focus_task": todos[0].title if todos else None,
        "pending_count": len(todos),
    }
