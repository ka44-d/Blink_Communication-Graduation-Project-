from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.database import engine, Base
from app import models
from app.routers.auth import router as auth_router


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)

    async def broadcast_text(self, message: str, sender: WebSocket) -> None:
        disconnected: list[WebSocket] = []
        for connection in list(self.active_connections):
            if connection is sender:
                continue
            try:
                await connection.send_text(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(conn)


cv_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Blink Communication API",
    description="Backend Authentication System",
    version="1.0.0",
    lifespan=lifespan
)
app.include_router(auth_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def home():
    return {
        "message": "Blink Communication API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


@app.get("/db-check")
def database_check():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return {
        "status": "connected",
        "database": "blink_communication"
    }


@app.websocket("/ws")
async def cv_websocket(websocket: WebSocket):
    await cv_manager.connect(websocket)
    try:
        while True:
            payload = await websocket.receive_text()
            await cv_manager.broadcast_text(payload, sender=websocket)
    except WebSocketDisconnect:
        cv_manager.disconnect(websocket)
    except Exception:
        cv_manager.disconnect(websocket)