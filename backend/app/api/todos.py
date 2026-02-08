"""
Todo API Routes - CRUD Operations
==================================

🎯 PURPOSE:
Handle all todo-related operations:
- Create, Read, Update, Delete todos
- List with pagination
- Smart create (AI-powered, coming in Phase 3)

🔑 CRUD PATTERN:

C - Create → POST   /todos
R - Read   → GET    /todos/{id}
U - Update → PATCH  /todos/{id}  (partial update)
D - Delete → DELETE /todos/{id}

Also:
- GET /todos → List all (with pagination)

📝 ROUTE DESIGN:

1. Always return consistent response structure
2. Use proper HTTP status codes
3. Validate input with Pydantic schemas
4. Use dependencies for auth and DB

Status Codes:
- 200 OK → Successful GET/PATCH
- 201 Created → Successful POST
- 204 No Content → Successful DELETE
- 400 Bad Request → Invalid input
- 401 Unauthorized → Not logged in
- 403 Forbidden → Not your resource
- 404 Not Found → Resource doesn't exist
"""

from typing import List
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.db.database import get_session
from app.db.models import User, Todo, Tag, TodoTag
from app.api.deps import get_current_user, PaginationParams
from app.schemas.todo import (
    TodoCreate,
    TodoUpdate,
    TodoRead,
    TodoList,
    TagRead,
)


# ============================================
# Create Router
# ============================================
router = APIRouter()


# ============================================
# Helper: Convert Todo Model to Response
# ============================================
async def todo_to_response(todo: Todo, session: AsyncSession) -> TodoRead:
    """
    Convert Todo model to TodoRead response with tags.
    
    Why this helper?
    - Todo model has todo_tags relationship
    - We need to fetch actual Tag objects
    - Then convert to TagRead schema
    """
    # Fetch tags for this todo
    result = await session.execute(
        select(Tag)
        .join(TodoTag)
        .where(TodoTag.todo_id == todo.id)
    )
    tags = result.scalars().all()
    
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
        tags=[TagRead.model_validate(t) for t in tags],
    )


# ============================================
# POST /todos - Create New Todo
# ============================================
@router.post("", response_model=TodoRead, status_code=status.HTTP_201_CREATED)
async def create_todo(
    todo_data: TodoCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Create a new todo item.
    
    Args:
        todo_data: Todo fields (title, description, due_date, priority, tags)
        
    Returns:
        TodoRead: The created todo
    """
    # ===== Create Todo =====
    todo = Todo(
        title=todo_data.title,
        description=todo_data.description,
        due_date=todo_data.due_date,
        priority=todo_data.priority,
        source_type="text",  # Manual creation
        user_id=user.id,
    )
    
    session.add(todo)
    await session.commit()
    await session.refresh(todo)
    
    # ===== Handle Tags =====
    if todo_data.tags:
        for tag_name in todo_data.tags:
            # Find or create tag
            result = await session.execute(
                select(Tag).where(Tag.name == tag_name.lower())
            )
            tag = result.scalar_one_or_none()
            
            if not tag:
                tag = Tag(name=tag_name.lower())
                session.add(tag)
                await session.commit()
                await session.refresh(tag)
            
            # Link tag to todo
            todo_tag = TodoTag(todo_id=todo.id, tag_id=tag.id)
            session.add(todo_tag)
        
        await session.commit()
    
    return await todo_to_response(todo, session)


# ============================================
# GET /todos - List All Todos
# ============================================
@router.get("", response_model=TodoList)
async def list_todos(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    pagination: PaginationParams = Depends(),
    is_completed: bool = None,  # Optional filter
    priority: str = None,  # Optional filter
):
    """
    List all todos for current user with pagination.
    
    Query Parameters:
    - page: Page number (default: 1)
    - per_page: Items per page (default: 20, max: 100)
    - is_completed: Filter by completion status
    - priority: Filter by priority (low, medium, high)
    
    Returns:
        TodoList: Paginated list of todos with total count
    """
    # ===== Build Query =====
    query = select(Todo).where(Todo.user_id == user.id)
    count_query = select(func.count()).select_from(Todo).where(Todo.user_id == user.id)
    
    # Apply filters
    if is_completed is not None:
        query = query.where(Todo.is_completed == is_completed)
        count_query = count_query.where(Todo.is_completed == is_completed)
    
    if priority:
        query = query.where(Todo.priority == priority.lower())
        count_query = count_query.where(Todo.priority == priority.lower())
    
    # Order by created_at (newest first)
    query = query.order_by(Todo.created_at.desc())
    
    # Apply pagination
    query = query.offset(pagination.skip).limit(pagination.per_page)
    
    # ===== Execute Queries =====
    result = await session.execute(query)
    todos = result.scalars().all()
    
    count_result = await session.execute(count_query)
    total = count_result.scalar()
    
    # ===== Convert to Response =====
    todo_reads = [await todo_to_response(t, session) for t in todos]
    
    return TodoList(
        todos=todo_reads,
        total=total,
        page=pagination.page,
        per_page=pagination.per_page,
    )


# ============================================
# GET /todos/{id} - Get Single Todo
# ============================================
@router.get("/{todo_id}", response_model=TodoRead)
async def get_todo(
    todo_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get a specific todo by ID.
    
    Args:
        todo_id: UUID of the todo
        
    Returns:
        TodoRead: The todo data
        
    Raises:
        404: Todo not found
        403: Todo belongs to another user
    """
    result = await session.execute(
        select(Todo).where(Todo.id == todo_id)
    )
    todo = result.scalar_one_or_none()
    
    if not todo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Todo with ID {todo_id} not found",
        )
    
    # Check ownership
    if todo.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this todo",
        )
    
    return await todo_to_response(todo, session)


# ============================================
# PATCH /todos/{id} - Update Todo
# ============================================
@router.patch("/{todo_id}", response_model=TodoRead)
async def update_todo(
    todo_id: UUID,
    update_data: TodoUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Update a todo (partial update).
    
    Only provided fields are updated.
    
    Args:
        todo_id: UUID of the todo
        update_data: Fields to update
        
    Returns:
        TodoRead: Updated todo data
    """
    # Fetch todo
    result = await session.execute(
        select(Todo).where(Todo.id == todo_id)
    )
    todo = result.scalar_one_or_none()
    
    if not todo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Todo with ID {todo_id} not found",
        )
    
    # Check ownership
    if todo.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this todo",
        )
    
    # Update fields
    update_dict = update_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(todo, field, value)
    
    # Update timestamp
    todo.updated_at = datetime.utcnow()
    
    session.add(todo)
    await session.commit()
    await session.refresh(todo)
    
    return await todo_to_response(todo, session)


# ============================================
# DELETE /todos/{id} - Delete Todo
# ============================================
@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    todo_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Delete a todo permanently.
    
    Args:
        todo_id: UUID of the todo
        
    Returns:
        204 No Content on success
    """
    # Fetch todo
    result = await session.execute(
        select(Todo).where(Todo.id == todo_id)
    )
    todo = result.scalar_one_or_none()
    
    if not todo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Todo with ID {todo_id} not found",
        )
    
    # Check ownership
    if todo.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this todo",
        )
    
    # Delete todo_tags first (foreign key constraint)
    await session.execute(
        select(TodoTag).where(TodoTag.todo_id == todo_id)
    )
    result = await session.execute(
        select(TodoTag).where(TodoTag.todo_id == todo_id)
    )
    for todo_tag in result.scalars().all():
        await session.delete(todo_tag)
    
    # Delete todo
    await session.delete(todo)
    await session.commit()
    
    return None  # 204 No Content
