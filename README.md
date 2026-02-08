# 🚀 AI-Native Agentic Todo System

A next-level todo application powered by AI - built for the hackathon!

## ✨ Features

- **🤖 AI-Powered Task Creation** - Natural language to structured todos
- **🎙️ Voice Input** - Speak your tasks in English or Urdu
- **📸 Image-to-Task** - Snap a photo of whiteboard/notes
- **🔍 Semantic Search** - Find "health stuff" returns "Gym", "Doctor"
- **💬 AI Chatbot** - Conversational task management
- **🔌 MCP Protocol** - Connect your own tools

## 🛠️ Tech Stack

| Component | Technology                       |
| --------- | -------------------------------- |
| Backend   | FastAPI (Python)                 |
| Database  | Supabase (PostgreSQL + pgvector) |
| LLM       | NVIDIA NIM (Llama 3.1 70B)       |
| Voice     | FastWhisper / OpenAI Whisper     |
| Vision    | NVIDIA VILA                      |
| Storage   | AWS S3                           |

## 📁 Project Structure

```
ai-powered-todo-app/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI entry point
│   │   ├── config.py        # Environment settings
│   │   ├── db/              # Database layer
│   │   ├── api/             # API routes
│   │   ├── services/        # Business logic
│   │   ├── mcp/             # MCP client
│   │   └── schemas/         # Pydantic schemas
│   ├── requirements.txt
│   └── .env.example
├── docs/
└── README.md
```

## 🚀 Quick Start

### 1. Setup Environment

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your credentials
```

### 3. Run Server

```bash
uvicorn app.main:app --reload
```

Visit: http://localhost:8000/docs

## 📝 Development Phases

- [x] Phase 1: Foundation Setup
- [ ] Phase 2: Core Backend (CRUD)
- [ ] Phase 3: AI Integration (LLM)
- [ ] Phase 4: Voice Pipeline
- [ ] Phase 5: Vision Pipeline
- [ ] Phase 6: MCP Client
- [ ] Phase 7: AWS Infrastructure

## 📄 License

MIT
