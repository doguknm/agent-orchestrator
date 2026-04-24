import asyncio
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine, AsyncSessionLocal
from app.models import Job
from app.log_setup import log
from app.scheduler import scheduler_loop
from app.routes import runs as runs_router
from app.routes import jobs as jobs_router
from app.routes import sse as sse_router
from app.routes import context as context_router
from app.routes import providers as providers_router
from app.routes import settings as settings_router
from app.routes import token_inspector as token_inspector_router
from app.routes import checkpoints as checkpoints_router
from app.routes.settings import _build_effective_settings
from providers.registry import build_registry

_scheduler_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSessionLocal() as session:
        effective = await _build_effective_settings(session)
        app.state.provider_registry = build_registry(effective)
    
    from app.dispatcher import execute_job, _handle_job_timeout

    async def dispatch_wrapper(job_id):
        _timed_out = False
        async with AsyncSessionLocal() as session:
            try:
                await asyncio.wait_for(
                    execute_job(job_id, session),
                    timeout=settings.max_job_duration_seconds,
                )
            except asyncio.TimeoutError:
                _timed_out = True
            except asyncio.CancelledError:
                # Graceful shutdown: reset job to "ready" so it restarts on next boot.
                async with AsyncSessionLocal() as s:
                    job = await s.get(Job, job_id)
                    if job and job.status == "running":
                        job.status = "ready"
                        await s.commit()
                raise
        if _timed_out:
            await _handle_job_timeout(job_id)

    global _scheduler_task
    _scheduler_task = asyncio.create_task(scheduler_loop(engine, dispatch_wrapper))
    log.info("[STARTUP   ] Dispatcher started")
    yield
    if _scheduler_task:
        _scheduler_task.cancel()
    log.info("[SHUTDOWN  ] Dispatcher stopped")


app = FastAPI(title="Orchestrator Dispatcher", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    # Pass provider registry to request state for use in routes
    request.state.provider_registry = request.app.state.provider_registry

    # Skip noisy health-check and SSE stream endpoints
    if request.url.path in ("/health", "/favicon.ico") or request.url.path.endswith("/stream"):
        return await call_next(request)

    start = time.perf_counter()

    # Buffer body so the route handler can still read it
    body_bytes = b""
    if request.method in ("POST", "PUT", "PATCH"):
        body_bytes = await request.body()

        async def _receive():
            return {"type": "http.request", "body": body_bytes}

        request = Request(request.scope, _receive)

    body_preview = body_bytes.decode("utf-8", errors="replace")[:500].replace("\n", " ") if body_bytes else "-"
    log.info(f"[API_REQ   ] {request.method} {request.url.path} | body={body_preview}")

    response = await call_next(request)
    duration_ms = int((time.perf_counter() - start) * 1000)

    log.info(
        f"[API_RESP  ] {request.method} {request.url.path} | "
        f"status={response.status_code} duration_ms={duration_ms}"
    )
    return response


app.include_router(runs_router.router)
app.include_router(jobs_router.router)
app.include_router(sse_router.router)
app.include_router(context_router.router)
app.include_router(providers_router.router)
app.include_router(settings_router.router)
app.include_router(token_inspector_router.router)
app.include_router(checkpoints_router.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
