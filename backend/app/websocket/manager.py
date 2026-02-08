"""
WebSocket Manager - Real-time Updates
======================================

🎯 PURPOSE:
Enable real-time updates when todos are created/updated/deleted.
Frontend can subscribe to get instant notifications.

🔑 EVENTS:
- todo:created - New todo added
- todo:updated - Todo modified
- todo:deleted - Todo removed

📝 USAGE:
    from app.websocket.manager import ws_manager
    
    # In your endpoint after creating todo:
    await ws_manager.broadcast_to_user(
        user_id=user.id,
        event="todo:created",
        data={"id": todo.id, "title": todo.title}
    )
"""

from typing import Dict, List, Any
from fastapi import WebSocket
import json


class ConnectionManager:
    """
    Manages WebSocket connections per user.
    Each user can have multiple connections (multiple tabs/devices).
    """
    
    def __init__(self):
        # user_id -> list of active connections
        self.active_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: str):
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        
        self.active_connections[user_id].append(websocket)
        print(f"🔌 WebSocket connected: user={user_id}, total={len(self.active_connections[user_id])}")
    
    def disconnect(self, websocket: WebSocket, user_id: str):
        """Remove a WebSocket connection."""
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            
            # Clean up empty lists
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        
        print(f"🔌 WebSocket disconnected: user={user_id}")
    
    async def send_personal(self, websocket: WebSocket, event: str, data: Any):
        """Send message to a specific connection."""
        message = json.dumps({"event": event, "data": data})
        try:
            await websocket.send_text(message)
        except Exception as e:
            print(f"❌ WebSocket send error: {e}")
    
    async def broadcast_to_user(self, user_id: str, event: str, data: Any):
        """
        Broadcast event to all connections of a specific user.
        Used when todo is created/updated/deleted.
        """
        if user_id not in self.active_connections:
            return
        
        message = json.dumps({"event": event, "data": data})
        
        disconnected = []
        for connection in self.active_connections[user_id]:
            try:
                await connection.send_text(message)
            except Exception:
                disconnected.append(connection)
        
        # Clean up dead connections
        for conn in disconnected:
            self.disconnect(conn, user_id)
    
    async def broadcast_all(self, event: str, data: Any):
        """Broadcast to all connected users (admin notifications)."""
        message = json.dumps({"event": event, "data": data})
        
        for user_id, connections in list(self.active_connections.items()):
            for connection in connections:
                try:
                    await connection.send_text(message)
                except Exception:
                    self.disconnect(connection, user_id)
    
    def get_connected_users(self) -> List[str]:
        """Get list of connected user IDs."""
        return list(self.active_connections.keys())
    
    def get_connection_count(self) -> int:
        """Get total number of active connections."""
        return sum(len(conns) for conns in self.active_connections.values())


# Singleton instance
ws_manager = ConnectionManager()
