from rag.vector_store import VectorStore
from rag.context_builder import build_context

def test_build_context_returns_formatted_string(chroma_dir):
    vs = VectorStore(persist_dir=chroma_dir, collection="ctx_test")
    vs.upsert(
        ids=["1"],
        texts=["def schedule_job(db): pass  # job scheduler"],
        metadatas=[{"source": "scheduler.py"}],
    )
    ctx = build_context(query="schedule job", vector_store=vs, n_results=3)
    assert "scheduler.py" in ctx
    assert "schedule_job" in ctx

def test_build_context_empty_store_returns_empty(chroma_dir):
    vs = VectorStore(persist_dir=chroma_dir, collection="ctx_empty")
    ctx = build_context(query="anything", vector_store=vs, n_results=3)
    assert ctx == ""
