from pathlib import Path
from rag.vector_store import VectorStore
import hashlib

_PLAIN_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".md", ".yaml", ".toml", ".json", ".txt"}

def chunk_text(text: str, chunk_tokens: int = 500, overlap_tokens: int = 50) -> list[str]:
    from tiktoken import get_encoding
    enc = get_encoding("cl100k_base")
    tokens = enc.encode(text)
    if len(tokens) <= chunk_tokens:
        return [text]
    chunks = []
    step = chunk_tokens - overlap_tokens
    start = 0
    while start < len(tokens):
        chunk_slice = tokens[start: start + chunk_tokens]
        chunks.append(enc.decode(chunk_slice, errors="replace"))
        if start + chunk_tokens >= len(tokens):
            break
        start += step
    return chunks

def _read_file(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in _PLAIN_EXTENSIONS:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    from docling.document_converter import DocumentConverter
    converter = DocumentConverter()
    result = converter.convert(path)
    return result.document.export_to_markdown()

def ingest_file(path: str, source_id: str, vector_store: VectorStore) -> int:
    text = _read_file(path)
    chunks = chunk_text(text)
    ids = [hashlib.md5(f"{source_id}:{i}".encode()).hexdigest() for i in range(len(chunks))]
    metadatas = [{"source": source_id, "chunk": i} for i in range(len(chunks))]
    vector_store.upsert(ids=ids, texts=chunks, metadatas=metadatas)
    return len(chunks)
