import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from typing import Any

_ef = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")

class VectorStore:
    def __init__(self, persist_dir: str, collection: str = "default") -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(name=collection, embedding_function=_ef)

    def upsert(self, ids: list[str], texts: list[str], metadatas: list[dict[str, Any]]) -> None:
        self._col.upsert(ids=ids, documents=texts, metadatas=metadatas)

    def query(self, text: str, n_results: int = 5) -> list[dict[str, Any]]:
        if self._col.count() == 0:
            return []
        res = self._col.query(query_texts=[text], n_results=min(n_results, self._col.count()))
        return [{**meta, "content": doc, "score": 1 - dist}
                for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])]

    def delete_by_source(self, source: str) -> None:
        self._col.delete(where={"source": source})
