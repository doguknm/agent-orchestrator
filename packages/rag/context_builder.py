from rag.vector_store import VectorStore
from prompts.context_formatter import format_context

def build_context(query: str, vector_store: VectorStore, n_results: int = 5) -> str:
    chunks = vector_store.query(query, n_results=n_results)
    return format_context(chunks)
