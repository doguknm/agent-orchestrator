import shutil
import tempfile
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run, ContextSource
from app.config import settings
from rag.vector_store import VectorStore
from rag.ingest import ingest_file
from rag.github_fetcher import GitHubFetcher, is_large_repo

router = APIRouter(tags=["context"])

def _get_vector_store() -> VectorStore:
    return VectorStore(persist_dir=settings.chroma_persist_dir)

@router.post("/context/upload", status_code=202)
async def upload_file(
    run_id: UUID,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    with tempfile.NamedTemporaryFile(delete=False, suffix=file.filename) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    vs = _get_vector_store()
    chunks = ingest_file(tmp_path, source_id=file.filename, vector_store=vs)

    src = ContextSource(run_id=run_id, source_type="file", source_path=file.filename,
                        indexed_at=datetime.now(timezone.utc))
    session.add(src)
    await session.commit()
    return {"chunks_indexed": chunks}

class GitHubIngestRequest(BaseModel):
    run_id: UUID
    url: str
    subdirs: list[str] | None = None

@router.post("/context/github", status_code=202)
async def ingest_github(
    body: GitHubIngestRequest,
    session: AsyncSession = Depends(get_session),
):
    run = await session.get(Run, body.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    fetcher = GitHubFetcher(clone_dir="/tmp/repos")
    repo_path = fetcher.clone(body.url)
    files = fetcher.list_files(repo_path, subdirs=body.subdirs)

    vs = _get_vector_store()
    total = 0
    for f in files:
        total += ingest_file(f, source_id=f.replace(repo_path, ""), vector_store=vs)

    src = ContextSource(run_id=body.run_id, source_type="github", source_path=body.url,
                        indexed_at=datetime.now(timezone.utc))
    session.add(src)
    await session.commit()
    return {"files_indexed": len(files), "chunks_indexed": total,
            "large_repo": is_large_repo(files)}
