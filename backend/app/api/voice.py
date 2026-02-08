"""
Voice API Routes - Audio to Todo Pipeline
==========================================

🎯 PURPOSE:
Handle audio file uploads and convert them to todos using:
1. Groq Whisper (Audio → Text)
2. NVIDIA LLM (Text → Structured Todo)

🔑 ENDPOINTS:

1. POST /voice/transcribe
   - Upload audio → Get transcription

2. POST /voice/create-todo
   - Upload audio → Get transcription → Create todo (full pipeline)

📝 SUPPORTED FORMATS:
MP3, MP4, M4A, WAV, WEBM, MPEG, MPGA
"""

from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import User, Todo
from app.api.deps import get_current_user
from app.services.voice_service import get_voice_service
from app.services.llm_service import get_llm_service, ParsedTodo
from app.schemas.todo import TodoRead


# ============================================
# Create Router
# ============================================
router = APIRouter()


# ============================================
# Response Schemas
# ============================================
class TranscriptionResponse(BaseModel):
    """Response from audio transcription."""
    text: str
    duration_seconds: float
    message: str


class VoiceTodoResponse(BaseModel):
    """Response from voice-to-todo creation."""
    todo: TodoRead
    transcription: str
    parsed: ParsedTodo
    duration_seconds: float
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
# POST /voice/transcribe - Audio to Text
# ============================================
@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    file: UploadFile = File(..., description="Audio file (MP3, WAV, M4A, etc.)"),
    language: Optional[str] = Form(None, description="Language hint (en, ur, etc.)"),
    user: User = Depends(get_current_user),
):
    """
    🎤 Transcribe Audio to Text
    
    Upload an audio file and get the transcription.
    Uses Groq Whisper (whisper-large-v3) for fast, accurate transcription.
    
    Supported formats: MP3, MP4, M4A, WAV, WEBM
    Max file size: 25MB (Groq limit)
    
    Args:
        file: Audio file to transcribe
        language: Optional language hint for better accuracy
        
    Returns:
        TranscriptionResponse: Transcribed text and duration
    """
    # Validate file type
    allowed_types = [
        "audio/mpeg", "audio/mp3", "audio/mp4", "audio/m4a",
        "audio/wav", "audio/webm", "audio/x-wav",
    ]
    
    if file.content_type and file.content_type not in allowed_types:
        # Also check by extension
        ext = file.filename.split(".")[-1].lower() if file.filename else ""
        if ext not in ["mp3", "mp4", "m4a", "wav", "webm", "mpeg", "mpga"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported audio format. Use MP3, WAV, M4A, or WEBM.",
            )
    
    # Read file content
    audio_data = await file.read()
    
    # Check file size (25MB limit for Groq)
    max_size = 25 * 1024 * 1024  # 25MB
    if len(audio_data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size is 25MB.",
        )
    
    try:
        # Get voice service and transcribe
        voice_service = get_voice_service()
        text, duration = await voice_service.transcribe(
            audio_data=audio_data,
            filename=file.filename or "audio.mp3",
            language=language,
        )
        
        return TranscriptionResponse(
            text=text,
            duration_seconds=duration,
            message=f"✅ Transcribed {duration:.1f} seconds of audio",
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================
# POST /voice/create-todo - Full Pipeline
# ============================================
@router.post("/create-todo", response_model=VoiceTodoResponse)
async def voice_to_todo(
    file: UploadFile = File(..., description="Audio file with task description"),
    language: Optional[str] = Form(None, description="Language hint (en, ur, etc.)"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    🎤➡️📋 Voice to Todo - Full Pipeline
    
    Complete voice-to-todo workflow:
    1. Upload audio file
    2. Transcribe with Groq Whisper
    3. Parse with NVIDIA LLM
    4. Create structured todo
    
    Example:
    - You say: "Kal gym jana hai 5 bajey"
    - Gets transcribed: "Kal gym jana hai 5 bajey"
    - AI parses: title="Gym", due=tomorrow 5PM
    - Todo created! ✅
    
    Args:
        file: Audio file with task description
        language: Optional language hint
        
    Returns:
        VoiceTodoResponse: Created todo with transcription details
    """
    # ===== Step 1: Validate file =====
    audio_data = await file.read()
    
    max_size = 25 * 1024 * 1024
    if len(audio_data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 25MB.",
        )
    
    try:
        # ===== Step 2: Transcribe audio =====
        voice_service = get_voice_service()
        transcription, duration = await voice_service.transcribe(
            audio_data=audio_data,
            filename=file.filename or "audio.mp3",
            language=language,
        )
        
        if not transcription.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not detect any speech in the audio file.",
            )
        
        # ===== Step 3: Parse with AI =====
        llm_service = get_llm_service()
        parsed = await llm_service.parse_todo_from_text(transcription)
        
        # ===== Step 4: Create Todo =====
        due_date = None
        if parsed.due_date:
            try:
                due_date = datetime.fromisoformat(parsed.due_date.replace("Z", "+00:00"))
            except ValueError:
                pass
        
        todo = Todo(
            title=parsed.title,
            description=parsed.description,
            due_date=due_date,
            priority=parsed.priority,
            source_type="voice",  # Mark as voice input!
            user_id=user.id,
            extra_data={
                "transcription": transcription,
                "duration_seconds": duration,
                "ai_parsed": True,
                "confidence": parsed.confidence,
                "suggested_tags": parsed.tags,
            },
        )
        
        session.add(todo)
        await session.commit()
        await session.refresh(todo)
        
        # ===== Step 5: Build response =====
        confidence_emoji = "✅" if parsed.confidence >= 0.8 else "⚠️" if parsed.confidence >= 0.5 else "⚡"
        
        return VoiceTodoResponse(
            todo=await todo_to_response(todo),
            transcription=transcription,
            parsed=parsed,
            duration_seconds=duration,
            message=f"{confidence_emoji} Voice todo created! Transcribed {duration:.1f}s, parsed with {parsed.confidence:.0%} confidence.",
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
