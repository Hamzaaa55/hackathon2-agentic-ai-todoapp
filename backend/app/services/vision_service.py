"""
Vision Service - NVIDIA Multimodal Integration
===============================================

🎯 PURPOSE:
Process images to extract text/tasks using NVIDIA multimodal model.
Supports: Handwritten notes, whiteboards, screenshots, etc.

🔑 KEY CONCEPTS:

1. Multimodal Model:
   - kimi-k2.5 can "see" images and understand them
   - Send image as base64 encoded data
   - Get structured text/task extraction

2. Supported Use Cases:
   - Handwritten todo lists
   - Whiteboard photos
   - Screenshot of tasks
   - Image with text

3. Flow:
   Image → Base64 Encode → NVIDIA Model → Extracted Text → LLM Parse → Todo

📝 USAGE:
    from app.services.vision_service import VisionService
    
    vision = VisionService()
    tasks = await vision.extract_tasks_from_image(image_bytes)
"""

from typing import Optional, List, Dict, Any
import base64
import httpx
from pathlib import Path

from app.config import Settings


class VisionService:
    """
    Service for image-to-text/task extraction using NVIDIA multimodal.
    
    Features:
    - Image analysis
    - Text extraction from images
    - Task extraction from photos of lists/notes
    """
    
    def __init__(self):
        """Initialize the NVIDIA client for vision tasks."""
        settings = Settings()
        
        self.api_key = settings.NVIDIA_API_KEY.get_secret_value()
        self.base_url = settings.NVIDIA_BASE_URL
        self.model = settings.NVIDIA_MODEL  # Single model for all
        
        print(f"👁️ Vision service initialized with model: {self.model}")
    
    def _encode_image(self, image_data: bytes) -> str:
        """Convert image bytes to base64 string."""
        return base64.b64encode(image_data).decode("utf-8")
    
    def _get_media_type(self, filename: str) -> str:
        """Get media type from filename."""
        suffix = Path(filename).suffix.lower()
        media_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        return media_types.get(suffix, "image/jpeg")
    
    async def analyze_image(
        self,
        image_data: bytes,
        filename: str,
        prompt: str,
    ) -> str:
        """
        Analyze an image with a custom prompt.
        
        Args:
            image_data: Raw image bytes
            filename: Original filename
            prompt: What to analyze/extract
            
        Returns:
            str: Model's response
        """
        base64_image = self._encode_image(image_data)
        media_type = self._get_media_type(filename)
        
        # Build message with image
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{base64_image}"
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ]
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "max_tokens": 1024,
                        "temperature": 0.3,
                    },
                )
                response.raise_for_status()
                
                result = response.json()
                return result["choices"][0]["message"]["content"]
                
            except httpx.HTTPStatusError as e:
                error_detail = e.response.text if hasattr(e, 'response') else str(e)
                print(f"❌ Vision API error: {error_detail}")
                raise ValueError(f"Vision API error: {error_detail}")
            except Exception as e:
                print(f"❌ Vision error: {e}")
                raise ValueError(f"Vision error: {str(e)}")
    
    async def extract_text(
        self,
        image_data: bytes,
        filename: str,
    ) -> str:
        """
        Extract all text from an image (OCR-like).
        
        Args:
            image_data: Raw image bytes
            filename: Original filename
            
        Returns:
            str: Extracted text
        """
        prompt = """Extract ALL text visible in this image.
Return the text exactly as it appears, preserving line breaks.
If there's no text, say "No text found".
Only output the extracted text, nothing else."""
        
        return await self.analyze_image(image_data, filename, prompt)
    
    async def extract_tasks(
        self,
        image_data: bytes,
        filename: str,
    ) -> Dict[str, Any]:
        """
        Extract tasks/todos from an image of a list, notes, etc.
        
        Args:
            image_data: Raw image bytes (photo of todo list, whiteboard, etc.)
            filename: Original filename
            
        Returns:
            Dict with extracted tasks and raw text
            
        Example:
            Photo of handwritten list:
            - Buy milk
            - Call mom
            - Gym at 5
            
            Returns:
            {
                "raw_text": "- Buy milk\n- Call mom\n- Gym at 5",
                "tasks": ["Buy milk", "Call mom", "Gym at 5"]
            }
        """
        from datetime import datetime
        
        prompt = f"""Analyze this image which may contain a todo list, tasks, notes, or written items.

CURRENT DATE: {datetime.now().strftime("%Y-%m-%d")}

Extract all tasks/items and return as JSON:
{{
    "raw_text": "The exact text as it appears in the image",
    "tasks": ["Task 1", "Task 2", "Task 3"],
    "notes": "Any additional observations about the image"
}}

RULES:
1. Extract each item as a separate task
2. Clean up handwriting interpretation if needed
3. If it's not a list, extract any actionable items mentioned
4. If no tasks found, return empty tasks array

OUTPUT VALID JSON ONLY, no markdown."""

        response = await self.analyze_image(image_data, filename, prompt)
        
        # Try to parse JSON response
        import json
        try:
            # Clean markdown if present
            content = response.strip()
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
            
            return json.loads(content)
        except json.JSONDecodeError:
            # Fallback: return raw text
            return {
                "raw_text": response,
                "tasks": [],
                "notes": "Could not parse structured response"
            }


# ============================================
# Factory Function
# ============================================
def get_vision_service() -> VisionService:
    """Get vision service instance."""
    return VisionService()
