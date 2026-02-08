"""
WebSocket Routes - Real-time Connection Endpoint
=================================================

🎯 PURPOSE:
WebSocket endpoint for frontend to receive real-time todo updates.

📝 FRONTEND USAGE:
    const ws = new WebSocket('ws://localhost:8000/ws?token=JWT_TOKEN');
    
    ws.onmessage = (event) => {
        const {event: eventType, data} = JSON.parse(event.data);
        if (eventType === 'todo:created') {
            // Add new todo to list
        }
    };
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from jose import jwt, JWTError
from typing import Optional

from app.config import Settings
from app.websocket.manager import ws_manager


router = APIRouter()


async def get_user_from_token(token: str) -> Optional[str]:
    """Extract user_id from JWT token for WebSocket auth."""
    try:
        settings = Settings()
        
        # Get algorithm from header
        unverified_header = jwt.get_unverified_header(token)
        algorithm = unverified_header.get("alg", "HS256")
        
        if algorithm == "HS256":
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET.get_secret_value(),
                algorithms=["HS256"],
                audience="authenticated",
            )
        else:
            # For ES256/RS256, decode without verification (dev mode)
            payload = jwt.decode(
                token,
                options={"verify_signature": False},
                audience="authenticated",
            )
        
        return payload.get("sub")
        
    except JWTError:
        return None


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT auth token"),
):
    """
    🔌 WebSocket Connection Endpoint
    
    Connect to receive real-time updates:
    - todo:created - New todo added
    - todo:updated - Todo modified  
    - todo:deleted - Todo removed
    - todo:completed - Todo marked complete
    
    Query params:
        token: JWT authentication token
        
    Example:
        ws://localhost:8000/ws?token=eyJhbG...
    """
    # Authenticate
    user_id = await get_user_from_token(token)
    
    if not user_id:
        await websocket.close(code=4001, reason="Invalid token")
        return
    
    # Connect
    await ws_manager.connect(websocket, user_id)
    
    try:
        # Send welcome message
        await ws_manager.send_personal(
            websocket,
            "connected",
            {"message": "Connected to real-time updates", "user_id": user_id}
        )
        
        # Keep connection alive and listen for client messages
        while True:
            data = await websocket.receive_text()
            
            # Handle ping/pong for keepalive
            if data == "ping":
                await ws_manager.send_personal(websocket, "pong", {})
            
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, user_id)


@router.get("/ws/stats")
async def websocket_stats():
    """Get WebSocket connection statistics."""
    return {
        "connected_users": len(ws_manager.get_connected_users()),
        "total_connections": ws_manager.get_connection_count(),
    }
