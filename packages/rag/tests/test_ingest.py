import tempfile
from pathlib import Path
from rag.ingest import ingest_file, chunk_text
from rag.vector_store import VectorStore

def test_chunk_text_splits_long_text():
    text = "word " * 600
    chunks = chunk_text(text, chunk_tokens=500, overlap_tokens=50)
    assert len(chunks) >= 2

def test_chunk_text_short_text_single_chunk():
    chunks = chunk_text("short", chunk_tokens=500, overlap_tokens=50)
    assert len(chunks) == 1
    assert chunks[0] == "short"

def test_ingest_markdown_file(tmp_path, chroma_dir):
    md = tmp_path / "doc.md"
    md.write_text("# Hello\nThis is a test document about FastAPI routing.")
    vs = VectorStore(persist_dir=chroma_dir, collection="ingest_test")
    ingest_file(str(md), source_id="doc.md", vector_store=vs)
    results = vs.query("FastAPI routing", n_results=3)
    assert len(results) >= 1
    assert any("FastAPI" in r["content"] for r in results)
