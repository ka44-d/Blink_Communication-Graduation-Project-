from app.email_outbox_service import process_pending_emails
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.rate_limiter import limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.database import engine, Base, settings
from app.dependencies import get_current_user
from app import models
from app.routers.auth import router as auth_router
from app.routers.room import router as room_router
from app.routers.monitor import router as monitor_router
import logging
import asyncio
from app.maintenance import cleanup_expired_revoked_tokens
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables
    Base.metadata.create_all(bind=engine)

    async def cleanup_scheduler():
        while True:
            try:
                await asyncio.to_thread(
                    cleanup_expired_revoked_tokens
                )
            except Exception:
                logger.exception(
                    "Revoked tokens cleanup failed"
                )

            await asyncio.sleep(24 * 60 * 60)



    async def email_outbox_scheduler():
        while True:
            try:
                await asyncio.to_thread(process_pending_emails)
            except Exception:
                logger.exception("Email outbox processing failed")

            await asyncio.sleep(60)




    cleanup_task = asyncio.create_task(cleanup_scheduler())
    email_task = asyncio.create_task(email_outbox_scheduler())

    try:
        yield

    finally:
        cleanup_task.cancel()
        email_task.cancel()

        for task in (cleanup_task, email_task):
            try:
                await task
            except asyncio.CancelledError:
                pass

app = FastAPI(
    title="Blink Communication API",
    description="Backend Authentication System + My Room hardware + Smart Monitor",
    version="1.1.0",
    lifespan=lifespan
)

app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)
app.include_router(auth_router)
app.include_router(room_router)
app.include_router(monitor_router)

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
def database_check(current_user=Depends(get_current_user)):
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return {
        "status": "connected",
        "database": settings.DB_NAME
    }