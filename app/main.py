from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .channels.router import router as channels_router
from .config import get_settings
from .generate.router import router as generate_router
from .memory.router import router as memory_router
from .posts.router import router as posts_router
from .db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="marketok-be", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(channels_router)
app.include_router(generate_router)
app.include_router(posts_router)
app.include_router(memory_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
