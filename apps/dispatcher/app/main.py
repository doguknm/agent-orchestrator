from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield  # scheduler starts in Task 15

app = FastAPI(title="Orchestrator Dispatcher", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.routes import runs as runs_router
from app.routes import jobs as jobs_router
from app.routes import sse as sse_router
app.include_router(runs_router.router)
app.include_router(jobs_router.router)
app.include_router(sse_router.router)

@app.get("/health")
async def health():
    return {"status": "ok"}
