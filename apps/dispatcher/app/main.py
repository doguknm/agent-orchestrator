import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine, AsyncSessionLocal
from app.scheduler import scheduler_loop, mark_jobs_ready
from app.routes import runs as runs_router
from app.routes import jobs as jobs_router
from app.routes import sse as sse_router
from app.routes import context as context_router

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

_scheduler_task: asyncio.Task | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.dispatcher import execute_job

    async def dispatch_wrapper(job_id):
        async with AsyncSessionLocal() as session:
            await execute_job(job_id, session)

    global _scheduler_task
    _scheduler_task = asyncio.create_task(scheduler_loop(engine, dispatch_wrapper))
    yield
    if _scheduler_task:
        _scheduler_task.cancel()

app = FastAPI(title="Orchestrator Dispatcher", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(runs_router.router)
app.include_router(jobs_router.router)
app.include_router(sse_router.router)
app.include_router(context_router.router)

@app.get("/health")
async def health():
    return {"status": "ok"}
