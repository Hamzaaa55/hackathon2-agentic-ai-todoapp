"""
Voice Service - Groq Whisper Integration
=========================================

🎯 PURPOSE:
Convert audio files to text using Groq's FREE Whisper API.
Super fast speech-to-text with whisper-large-v3 model!

🔑 KEY CONCEPTS:

1. Groq's Whisper:
   - OpenAI-compatible API
   - whisper-large-v3 model (best accuracy)
   - FREE tier available
   - Super fast (LPU chips)

2. Supported Formats:
   - MP3, MP4, MPEG, MPGA, M4A, WAV, WEBM

3. Flow:
   Audio File → Groq Whisper → Transcribed Text → LLM → Structured Todo

📝 USAGE:
    from app.services.voice_service import VoiceService
    
    voice = VoiceService()
    text = await voice.transcribe(audio_bytes, "recording.mp3")
"""

from typing import Optional, Tuple
import httpx
from pathlib import Path

from app.config import Settings


class VoiceService:
    """
    Service for speech-to-text using Groq Whisper.
    
    Features:
    - Audio file transcription
    - Multiple format support
    - Fast processing with Groq
    """
    
    def __init__(self):
        """Initialize the Groq client for Whisper."""
        settings = Settings()
        
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not set in .env")
        
        self.api_key = settings.GROQ_API_KEY.get_secret_value()
        self.base_url = settings.GROQ_BASE_URL
        self.model = settings.GROQ_WHISPER_MODEL
        
        print(f"🎤 Voice service initialized with model: {self.model}")
    
    async def transcribe(
        self,
        audio_data: bytes,
        filename: str,
        language: Optional[str] = None,
    ) -> Tuple[str, float]:
        """
        Transcribe audio to text using Groq Whisper.
        
        Args:
            audio_data: Raw audio bytes
            filename: Original filename (for format detection)
            language: Optional language hint (e.g., "en", "ur")
            
        Returns:
            Tuple[str, float]: (transcribed_text, duration_seconds)
            
        Example:
            text, duration = await voice.transcribe(audio_bytes, "voice.mp3")
            # text = "Kal gym jana hai 5 bajey"
            # duration = 3.5 (seconds)
        """
        # Determine content type from filename
        suffix = Path(filename).suffix.lower()
        content_types = {
            ".mp3": "audio/mpeg",
            ".mp4": "audio/mp4",
            ".m4a": "audio/mp4",
            ".wav": "audio/wav",
            ".webm": "audio/webm",
            ".mpeg": "audio/mpeg",
            ".mpga": "audio/mpeg",
        }
        content_type = content_types.get(suffix, "audio/mpeg")
        
        # Prepare multipart form data
        files = {
            "file": (filename, audio_data, content_type),
        }
        data = {
            "model": self.model,
            "response_format": "verbose_json",  # Get duration info
        }
        
        if language:
            data["language"] = language
        
        # Make request to Groq
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/audio/transcriptions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                    },
                    files=files,
                    data=data,
                )
                response.raise_for_status()
                
                result = response.json()
                
                text = result.get("text", "")
                duration = result.get("duration", 0.0)
                
                print(f"✅ Transcribed {duration:.1f}s audio: '{text[:50]}...'")
                
                return text, duration
                
            except httpx.HTTPStatusError as e:
                error_detail = e.response.text if hasattr(e, 'response') else str(e)
                print(f"❌ Transcription failed: {error_detail}")
                raise ValueError(f"Transcription failed: {error_detail}")
            except Exception as e:
                print(f"❌ Transcription error: {e}")
                raise ValueError(f"Transcription error: {str(e)}")
    
    async def transcribe_file(
        self,
        file_path: str,
        language: Optional[str] = None,
    ) -> Tuple[str, float]:
        """
        Transcribe audio from a file path.
        
        Args:
            file_path: Path to audio file
            language: Optional language hint
            
        Returns:
            Tuple[str, float]: (transcribed_text, duration_seconds)
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {file_path}")
        
        audio_data = path.read_bytes()
        return await self.transcribe(audio_data, path.name, language)


# ============================================
# Factory Function
# ============================================
def get_voice_service() -> VoiceService:
    """Get voice service instance."""
    return VoiceService()
