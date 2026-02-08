"""
Vision API Routes - Image to Todo Pipeline
===========================================

🎯 PURPOSE:
Handle image uploads and convert them to todos using NVIDIA multimodal:
1. Image → Vision Model → Extract tasks
2. Extracted tasks → LLM → Structured todos

🔑 ENDPOINTS:

1. POST /vision/extract-text
   - Upload image → Get OCR text

2. POST /vision/extract-tasks
   - Upload image → Get tasks array

3. POST /vision/create-todos
   - Upload image → Extract → Create todos (full pipeline)

📝 SUPPORTED FORMATS:
JPEG, PNG, GIF, WebP
"""

from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import User, Todo
from app.api.deps import get_current_user
from app.services.vision_service import get_vision_service
from app.services.llm_service import get_llm_service
from app.schemas.todo import TodoRead


# ============================================
# Create Router
# ============================================
router = APIRouter()


# ============================================
# Response Schemas
# ============================================
class TextExtractionResponse(BaseModel):
    """Response from image text extraction."""
    text: str
    message: str


class TaskExtractionResponse(BaseModel):
    """Response from image task extraction."""
    raw_text: str
    tasks: List[str]
    notes: Optional[str] = None
    message: str


class VisionTodoResponse(BaseModel):
    """Response from vision-to-todos creation."""
    todos: List[TodoRead]
    raw_text: str
    extracted_tasks: List[str]
    message: str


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
        tags=[],
    )


# ============================================
# POST /vision/extract-text - OCR
# ============================================
@router.post("/extract-text", response_model=TextExtractionResponse)
async def extract_text_from_image(
    file: UploadFile = File(..., description="Image file (JPEG, PNG, etc.)"),
    user: User = Depends(get_current_user),
):
    """
    📄 Extract Text from Image (OCR)
    
    Upload an image and get all visible text extracted.
    Uses NVIDIA multimodal model for accurate OCR.
    
    Supported formats: JPEG, PNG, GIF, WebP
    
    Args:
        file: Image file to process
        
    Returns:
        TextExtractionResponse: Extracted text
    """
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/gif", "image/webp"]
    
    if file.content_type and file.content_type not in allowed_types:
        ext = file.filename.split(".")[-1].lower() if file.filename else ""
        if ext not in ["jpg", "jpeg", "png", "gif", "webp"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image format. Use JPEG, PNG, GIF, or WebP.",
            )
    
    # Read file content
    image_data = await file.read()
    
    # Check file size (10MB limit)
    max_size = 10 * 1024 * 1024
    if len(image_data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 10MB.",
        )
    
    try:
        vision_service = get_vision_service()
        text = await vision_service.extract_text(
            image_data=image_data,
            filename=file.filename or "image.jpg",
        )
        
        return TextExtractionResponse(
            text=text,
            message="✅ Text extracted successfully",
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================
# POST /vision/extract-tasks - Task Detection
# ============================================
@router.post("/extract-tasks", response_model=TaskExtractionResponse)
async def extract_tasks_from_image(
    file: UploadFile = File(..., description="Image of todo list, notes, whiteboard"),
    user: User = Depends(get_current_user),
):
    """
    📋 Extract Tasks from Image
    
    Upload an image of a todo list, handwritten notes, or whiteboard
    and get individual tasks extracted.
    
    Works with:
    - Handwritten todo lists
    - Whiteboard photos
    - Printed checklists
    - Screenshots of task apps
    
    Args:
        file: Image file to process
        
    Returns:
        TaskExtractionResponse: List of extracted tasks
    """
    image_data = await file.read()
    
    max_size = 10 * 1024 * 1024
    if len(image_data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 10MB.",
        )
    
    try:
        vision_service = get_vision_service()
        result = await vision_service.extract_tasks(
            image_data=image_data,
            filename=file.filename or "image.jpg",
        )
        
        tasks = result.get("tasks", [])
        
        return TaskExtractionResponse(
            raw_text=result.get("raw_text", ""),
            tasks=tasks,
            notes=result.get("notes"),
            message=f"✅ Found {len(tasks)} task(s) in image",
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================
# POST /vision/create-todos - Full Pipeline
# ============================================
@router.post("/create-todos", response_model=VisionTodoResponse)
async def vision_to_todos(
    file: UploadFile = File(..., description="Image of todo list, notes, etc."),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    📷➡️📋 Vision to Todos - Full Pipeline
    
    Complete image-to-todos workflow:
    1. Upload image of todo list/notes
    2. Vision model extracts tasks
    3. Each task gets parsed by LLM
    4. Structured todos created
    
    Example:
    - Photo of whiteboard with:
      "Buy groceries
       Call mom tomorrow
       Gym 5pm"
    - Creates 3 separate todos with proper dates/priorities!
    
    Args:
        file: Image file with tasks
        
    Returns:
        VisionTodoResponse: Created todos
    """
    image_data = await file.read()
    
    max_size = 10 * 1024 * 1024
    if len(image_data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 10MB.",
        )
    
    try:
        # ===== Step 1: Extract tasks from image =====
        vision_service = get_vision_service()
        result = await vision_service.extract_tasks(
            image_data=image_data,
            filename=file.filename or "image.jpg",
        )
        
        tasks = result.get("tasks", [])
        raw_text = result.get("raw_text", "")
        
        if not tasks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No tasks found in the image. Try a clearer photo of your list.",
            )
        
        # ===== Step 2: Parse each task with LLM =====
        llm_service = get_llm_service()
        created_todos = []
        
        for task_text in tasks:
            if not task_text.strip():
                continue
                
            # Parse with AI
            parsed = await llm_service.parse_todo_from_text(task_text)
            
            # Convert due_date
            due_date = None
            if parsed.due_date:
                try:
                    due_date = datetime.fromisoformat(parsed.due_date.replace("Z", "+00:00"))
                except ValueError:
                    pass
            
            # Create todo
            todo = Todo(
                title=parsed.title,
                description=parsed.description,
                due_date=due_date,
                priority=parsed.priority,
                source_type="image",  # Mark as image input!
                user_id=user.id,
                extra_data={
                    "original_text": task_text,
                    "from_image": True,
                    "ai_parsed": True,
                    "confidence": parsed.confidence,
                    "suggested_tags": parsed.tags,
                },
            )
            
            session.add(todo)
            created_todos.append(todo)
        
        await session.commit()
        
        # Refresh all todos
        for todo in created_todos:
            await session.refresh(todo)
        
        # Convert to response
        todo_responses = [await todo_to_response(t) for t in created_todos]
        
        return VisionTodoResponse(
            todos=todo_responses,
            raw_text=raw_text,
            extracted_tasks=tasks,
            message=f"✅ Created {len(created_todos)} todo(s) from image!",
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
