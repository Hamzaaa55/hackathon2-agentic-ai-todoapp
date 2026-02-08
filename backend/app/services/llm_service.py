"""
LLM Service - NVIDIA NIM Integration
====================================

🎯 PURPOSE:
Provide a unified interface to interact with NVIDIA NIM LLMs.
Uses OpenAI-compatible API so we can use the openai Python package!

🔑 KEY CONCEPTS:

1. OpenAI-Compatible API:
   - NVIDIA NIM exposes same interface as OpenAI
   - We can use `openai` Python package!
   - Just change base_url and api_key

2. Async Operations:
   - LLM calls can take seconds
   - Use async to not block other requests

3. Error Handling:
   - Retry on failures
   - Fallback responses
   - Proper error messages

📝 USAGE:

    from app.services.llm_service import LLMService
    
    llm = LLMService()
    response = await llm.chat("Hello, how are you?")
"""

from typing import Optional, List, Dict, Any
import json
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import get_settings


# ============================================
# Settings
# ============================================
settings = get_settings()


# ============================================
# Response Schemas for Structured Output
# ============================================
class ParsedTodo(BaseModel):
    """Structured todo extracted from natural language."""
    title: str
    description: Optional[str] = None
    due_date: Optional[str] = None  # ISO format string
    priority: str = "medium"
    tags: List[str] = []
    confidence: float = 1.0  # How confident is the AI


class ChatResponse(BaseModel):
    """Chat response from the AI agent."""
    message: str
    action: Optional[str] = None  # e.g., "create_todo", "list_todos"
    data: Optional[Dict[str, Any]] = None


# ============================================
# LLM Service Class
# ============================================
class LLMService:
    """
    Service for interacting with NVIDIA NIM LLMs.
    
    Features:
    - Chat completion
    - Structured output (JSON mode)
    - Natural language to todo parsing
    - Context-aware conversations
    """
    
    def __init__(self):
        """Initialize the OpenAI client with NVIDIA NIM settings."""
        # Reload settings each time to pick up .env changes
        from app.config import Settings
        current_settings = Settings()
        
        self.client = AsyncOpenAI(
            api_key=current_settings.NVIDIA_API_KEY.get_secret_value(),
            base_url=current_settings.NVIDIA_BASE_URL,
            timeout=30.0,  # Add timeout to avoid hanging
        )
        self.model = current_settings.NVIDIA_MODEL
        print(f"🤖 LLM initialized with model: {self.model}")
        
        # System prompt for the AI agent
        self.system_prompt = """You are 'TaskAI', an intelligent productivity assistant.

PERSONALITY:
- Professional but friendly
- Concise responses
- Bilingual: If user speaks Roman Urdu, reply in Roman Urdu. If English, reply in English.

CAPABILITIES:
1. Parse natural language into structured tasks
2. Answer questions about productivity
3. Help organize and prioritize tasks

RULES:
1. When parsing dates, use today's context (current date will be provided)
2. Extract clear, actionable task titles
3. Infer priority from urgency words (urgent, ASAP = high, tomorrow = medium, someday = low)
4. Suggest relevant tags based on content

CURRENT DATE: {current_date}
"""
    
    async def chat(
        self,
        message: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Send a chat message and get a response.
        
        Args:
            message: User's message
            history: Previous conversation messages
            system_prompt: Override default system prompt
            
        Returns:
            str: AI response
        """
        from datetime import datetime
        
        # Build messages list
        messages = []
        
        # Add system prompt
        prompt = system_prompt or self.system_prompt.format(
            current_date=datetime.now().strftime("%Y-%m-%d %H:%M")
        )
        messages.append({"role": "system", "content": prompt})
        
        # Add history
        if history:
            messages.extend(history)
        
        # Add current message
        messages.append({"role": "user", "content": message})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=1024,
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            # Log error and return fallback
            print(f"LLM Error: {e}")
            return f"Sorry, I encountered an error: {str(e)}"
    
    async def parse_todo_from_text(
        self,
        text: str,
    ) -> ParsedTodo:
        """
        Parse natural language into a structured todo.
        
        Args:
            text: Natural language task description
            
        Returns:
            ParsedTodo: Structured task data
            
        Examples:
            "Kal gym jana hai 5 bajey" -> 
            ParsedTodo(title="Gym", due_date="2026-02-09T17:00:00", tags=["health"])
            
            "Remind me to call Boss at 2 PM tomorrow" ->
            ParsedTodo(title="Call Boss", due_date="...", priority="high", tags=["work"])
        """
        from datetime import datetime
        
        # Specialized prompt for todo parsing
        parse_prompt = f"""You are a task parsing AI. Extract structured todo data from natural language.

CURRENT DATE/TIME: {datetime.now().strftime("%Y-%m-%d %H:%M")}

RULES:
1. Extract a clear, concise title (2-5 words)
2. Convert relative dates to ISO format (tomorrow, kal, next week)
3. Infer priority: urgent/ASAP/important = high, normal = medium, someday/later = low
4. Suggest 1-3 relevant tags based on content
5. Provide confidence score (0.0 to 1.0)

OUTPUT FORMAT (JSON only, no markdown):
{{
    "title": "Short task title",
    "description": "Optional longer description or null",
    "due_date": "ISO datetime or null",
    "priority": "low|medium|high",
    "tags": ["tag1", "tag2"],
    "confidence": 0.95
}}

EXAMPLES:
Input: "Kal gym jana hai 5 bajey"
Output: {{"title": "Gym session", "description": null, "due_date": "{(datetime.now().replace(hour=17, minute=0) + __import__('datetime').timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%S')}", "priority": "medium", "tags": ["health", "fitness"], "confidence": 0.95}}

Input: "urgent: call boss about project deadline"
Output: {{"title": "Call boss about deadline", "description": "Discuss project deadline urgently", "due_date": null, "priority": "high", "tags": ["work", "urgent"], "confidence": 0.9}}

Now parse this input:
{text}"""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a JSON-only response bot. Output valid JSON, nothing else."},
                    {"role": "user", "content": parse_prompt}
                ],
                temperature=0.3,  # Lower for more consistent parsing
                max_tokens=512,
            )
            
            # Parse JSON response
            content = response.choices[0].message.content.strip()
            
            # Clean up markdown if present
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
            
            data = json.loads(content)
            return ParsedTodo(**data)
            
        except json.JSONDecodeError as e:
            print(f"JSON Parse Error: {e}")
            # Fallback: create basic todo from input
            return ParsedTodo(
                title=text[:100],  # First 100 chars as title
                description=text if len(text) > 100 else None,
                confidence=0.3,
            )
        except Exception as e:
            print(f"LLM Error: {e}")
            return ParsedTodo(
                title=text[:100],
                confidence=0.1,
            )
    
    async def generate_embedding(
        self,
        text: str,
    ) -> List[float]:
        """
        Generate embedding vector for semantic search.
        
        Args:
            text: Text to embed
            
        Returns:
            List[float]: Embedding vector (1024 dimensions for NVIDIA)
        """
        try:
            # Use NVIDIA embedding model
            response = await self.client.embeddings.create(
                model="nvidia/nv-embedqa-e5-v5",  # 1024 dimensions
                input=text,
            )
            
            return response.data[0].embedding
            
        except Exception as e:
            print(f"Embedding Error: {e}")
            # Return zero vector as fallback
            return [0.0] * 1024


# ============================================
# Factory Function (fresh instance each time)
# ============================================
def get_llm_service() -> LLMService:
    """Get LLM service instance - creates fresh each time to pick up .env changes."""
    return LLMService()
