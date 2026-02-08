Backend Product Requirement Document (PRD)
Project Name: AI-Native Agentic Todo System (The "Next Level" App)

1. Executive Summary
Yeh backend system aik high-performance, Event-Driven API hai jo sirf CRUD operations nahi karta, balkay aik Autonomous Agent ki tarah act karta hai. Yeh system text, voice (Urdu/English), aur images (Multimodal) ko process karke actionable tasks create karta hai using NVIDIA NIMs and OpenAI Whisper.

2. Technical Stack (The Backend Arsenal)
Python 3.11+Core LanguageFrameworkFastAPI (Async)High-performance APIDatabaseSupabase (PostgreSQL)Relational Data + AuthORMSQLModelDatabase InteractionVector Storepgvector (on Supabase)AI Memory (RAG)LLM InferenceNVIDIA NIM (Llama 3 70B)Intelligence / ReasoningVoice ProcessingOpenAI WhisperSpeech-to-Text (Urdu Support)VisionNVIDIA VILA / NeVAImage-to-Text (Handwritten notes)File StorageAWS S3Storing Voice Notes & ImagesNotificationsAWS SESEmail Reminders

3. System Architecture Diagram (Textual Representation)
Flow: Client (Next.js) -> FastAPI Gateway -> Router (Decision Engine) -> AI Agent (LangGraph/Chain) -> Tools (MCP) -> Database/AWS.

4. Functional Requirements (Backend Modules)
Module A: Intelligent Task Management (The Core)
FR-01 (Natural Language Creation): System user ki raw text input ("Kal gym jana hai") ko structured data mein convert karega ({"title": "Gym", "due_date": "Tomorrow", "tag": "Health"}).

FR-02 (Semantic Search): User agar search kare "health stuff", toh system vector search (pgvector) use karke "Gym" aur "Doctor appointment" wapis layega, even if exact keyword match na ho.

Module B: The AI Agent & Chatbot (The Brain)
FR-03 (Context Awareness): Chatbot ko purani conversation yaad honi chahiye (Chat History in DB).

FR-04 (MCP - Tool Use): Agent ke paas "Tools" honge jo wo zaroorat parne par call karega:

create_todo_tool(title, date)

query_calendar_tool(date)

send_email_tool(recipient, body)

FR-05 (Urdu Personality): System Prompt mein define hoga ke agar input Roman Urdu mein hai, toh output bhi Roman Urdu mein ho.

Module C: Multimodal Capabilities (Voice & Vision)
FR-06 (Voice-to-Action): Endpoint /api/v1/agent/voice accept karega .webm or .mp3 blob.

Step 1: Upload to AWS S3 (Backup).

Step 2: Pass to Whisper for transcription.

Step 3: Text to Agent for execution.

FR-07 (Image-to-Task): Endpoint /api/v1/agent/vision accept karega image.

Logic: NVIDIA VILA model image scan karega (e.g., whiteboard) aur usmein likhay hue tasks extract karke DB mein save karega.

5. Database Schema (SQLModel Design)
Yeh schema tumhari "Memory" handle karega.

Python
# models.py
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship
from datetime import datetime
from pgvector.sqlalchemy import Vector  # For AI Memory

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str
    full_name: str
    todos: List["Todo"] = Relationship(back_populates="user")

class Todo(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    description: Optional[str] = None
    is_completed: bool = False
    due_date: Optional[datetime] = None
    priority: str = "Medium"  # Low, Medium, High
    
    # AI Specific Fields
    embedding: List[float] = Field(default=None, sa_column=Vector(1536)) # For Semantic Search
    source_type: str = "text" # text, voice, image
    s3_url: Optional[str] = None # Agar voice/image se bana ho

    user_id: int = Field(foreign_key="user.id")
    user: Optional[User] = Relationship(back_populates="todos")

class ChatHistory(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int
    role: str # user / assistant
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


6. API Endpoints Specification
Backend ko clean rakhne ke liye routes ko categorize karo.

1. Authentication & Users
POST /api/v1/auth/sync - Supabase se user data sync karne ke liye.

2. Todos (Smart CRUD)
GET /api/v1/todos/ - Get all tasks.

POST /api/v1/todos/smart-create - Magic Endpoint.

Input: {"text": "Remind me to call Boss at 5 PM"}

Process: LLM parses intent -> creates Todo.

POST /api/v1/todos/search - Vector search endpoint.

3. Agentic Workflow (The Fun Part)
POST /api/v1/agent/chat

Payload: {"message": "Mera schedule kya hai aaj ka?", "history": [...]}

Response: Agent checks DB, formats answer in Urdu, sends back.

POST /api/v1/agent/voice

Payload: Multipart/Form-Data (Audio File)

Response: {"transcription": "...", "action_taken": "Task Created"}

POST /api/v1/agent/vision

Payload: Image File

Response: Extracted tasks list.

4. Utilities (AWS)
GET /api/v1/utils/presigned-url - S3 pe direct frontend upload ke liye secure URL.

7. The Agent "System Prompt" (Backend Logic)
Yeh logic services/agent_service.py mein jayegi.

Python
SYSTEM_PROMPT = """
You are 'HamzaAI', an intelligent productivity assistant for a Software Engineer.
Your goal is to manage tasks, answer queries, and analyze images/voice.

RULES:
1. **Language:** If the user speaks Roman Urdu, reply in Roman Urdu. If English, reply in English.
2. **Personality:** Be professional but friendly. Concise answers.
3. **Capabilities:** You have access to tools: [create_todo, get_todos, send_email].
4. **Context:** Always check the 'current_date' before scheduling tasks.

EXAMPLE:
User: "Yaar kal meeting hai 2 bajey boss ke sath."
You (Thought): Intent is create_todo. Date is tomorrow 2 PM.
You (Action): Call create_todo_tool("Meeting with Boss", "2024-02-XX 14:00")
You (Reply): "Done Hamza, maine kal 2 bajey ki meeting add kardi hai."
"""
8. AWS & Infrastructure Requirements
8.1 AWS S3 (Storage)
Bucket Name: hackathon-todo-assets

Folder Structure:

/voice-notes/{user_id}/

/task-images/{user_id}/

Lifecycle Policy: Delete objects after 30 days (Cost saving).

8.2 AWS SES (Email)
Verified Identity: Apni email verify kar lena testing ke liye.

Trigger: Jab koi task "High Priority" ho aur deadline 1 hour reh jaye -> Email trigger hogi.

9. Next Level Implementation Strategy (Step-by-Step)
Hamza, backend start karne ke liye ye sequence follow karo:

Setup: fastapi-slim, sqlmodel, uvicorn, boto3, openai install karo.

Database: Supabase pe project banao aur connection string .env mein daalo.

Basic API: Pehle simple /todos CRUD chalao.

AI Integration: Phr POST /agent/chat banao aur usay NVIDIA LLM se connect karo.

Voice/Vision: End mein AWS S3 aur Whisper integrate karna.