const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

export interface Todo {
  id: string;
  title: string;
  description: string | null;
  is_completed: boolean;
  due_date: string | null;
  priority: 'low' | 'medium' | 'high';
  source_type: 'text' | 'voice' | 'image';
  created_at: string;
  updated_at: string | null;
}

export interface ParsedTodo {
  title: string;
  description: string | null;
  due_date: string | null;
  priority: 'low' | 'medium' | 'high';
  tags: string[];
  confidence: number;
}

class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      throw new Error(error.detail || 'Request failed');
    }

    return response.json();
  }

  // ============================================
  // Auth
  // ============================================
  async syncUser() {
    return this.request('/api/v1/auth/sync', { method: 'POST' });
  }

  // ============================================
  // Todos
  // ============================================
  async getTodos(): Promise<Todo[]> {
    return this.request<Todo[]>('/api/v1/todos');
  }

  async createTodo(data: Partial<Todo>): Promise<Todo> {
    return this.request<Todo>('/api/v1/todos', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateTodo(id: string, data: Partial<Todo>): Promise<Todo> {
    return this.request<Todo>(`/api/v1/todos/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async deleteTodo(id: string): Promise<void> {
    await this.request(`/api/v1/todos/${id}`, { method: 'DELETE' });
  }

  async toggleComplete(id: string): Promise<Todo> {
    return this.request<Todo>(`/api/v1/todos/${id}/toggle`, { method: 'POST' });
  }

  // ============================================
  // AI Agent
  // ============================================
  async smartCreate(text: string): Promise<{ todo: Todo; parsed: ParsedTodo; message: string }> {
    return this.request('/api/v1/agent/smart-create', {
      method: 'POST',
      body: JSON.stringify({ text }),
    });
  }

  async chat(message: string): Promise<{ response: string }> {
    return this.request('/api/v1/agent/chat', {
      method: 'POST',
      body: JSON.stringify({ message, include_history: true }),
    });
  }

  // ============================================
  // Voice
  // ============================================
  async transcribeVoice(file: File): Promise<{ text: string }> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_URL}/api/v1/voice/transcribe`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${this.token}`,
      },
      body: formData,
    });

    if (!response.ok) throw new Error('Transcription failed');
    return response.json();
  }

  async voiceToTodo(file: File): Promise<{ todo: Todo; transcription: string }> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_URL}/api/v1/voice/create-todo`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${this.token}`,
      },
      body: formData,
    });

    if (!response.ok) throw new Error('Voice to todo failed');
    return response.json();
  }

  // ============================================
  // Vision
  // ============================================
  async imageToTodos(file: File): Promise<{ todos: Todo[]; extracted_tasks: string[] }> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_URL}/api/v1/vision/create-todos`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${this.token}`,
      },
      body: formData,
    });

    if (!response.ok) throw new Error('Image to todos failed');
    return response.json();
  }
}

export const api = new ApiClient();
