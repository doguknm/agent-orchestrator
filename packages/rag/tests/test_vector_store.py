from rag.vector_store import VectorStore

def test_upsert_and_query(chroma_dir):
    vs = VectorStore(persist_dir=chroma_dir, collection="test")
    vs.upsert(
        ids=["doc1"],
        texts=["FastAPI async route handlers"],
        metadatas=[{"source": "docs.py"}],
    )
    results = vs.query("async FastAPI", n_results=1)
    assert len(results) == 1
    assert results[0]["source"] == "docs.py"
    assert "FastAPI" in results[0]["content"]

def test_delete_by_source(chroma_dir):
    vs = VectorStore(persist_dir=chroma_dir, collection="test2")
    vs.upsert(
        ids=["a", "b"],
        texts=["first doc", "second doc"],
        metadatas=[{"source": "x.py"}, {"source": "y.py"}],
    )
    vs.delete_by_source("x.py")
    results = vs.query("first doc", n_results=5)
    sources = [r["source"] for r in results]
    assert "x.py" not in sources

def test_empty_collection_returns_empty(chroma_dir):
    vs = VectorStore(persist_dir=chroma_dir, collection="empty")
    results = vs.query("anything", n_results=5)
    assert results == []
