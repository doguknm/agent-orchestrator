# ADR 0006 — ChromaDB for RAG (Not pgvector)

**Status:** Accepted  
**Date:** 2024

## Context

The RAG system needs a vector store to embed and retrieve context documents. Options: pgvector (extension to the existing Postgres instance) or ChromaDB (in-process vector database).

## Decision

Use ChromaDB with a local persistence directory.

## Consequences

- **Zero additional service:** ChromaDB runs in-process alongside the dispatcher. No extra container, no extra port, no extra credentials.
- **Simplicity at current scale:** For per-run context retrieval on a single machine, in-process ChromaDB is sufficient.
- **Tradeoff:** ChromaDB is not Postgres — it cannot be queried with SQL, does not participate in transactions, and does not scale horizontally as easily as pgvector would.
- **Migration path:** If the system needs shared vector search across multiple instances, pgvector or a managed vector database would be the natural migration target.
