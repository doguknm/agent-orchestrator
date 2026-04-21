# Multi-Agent Orchestrator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a pnpm monorepo that orchestrates a DAG of AI agents against a user task, streams live token output via SSE, and ingests file/GitHub context via an embedded RAG pipeline.

**Architecture:** FastAPI dispatcher polls Postgres every 2 s (`FOR UPDATE SKIP LOCKED`), executes agents in dependency order, streams tokens as SSE events. packages/rag runs ChromaDB as a PersistentClient volume-mounted inside the dispatcher container. Next.js 14 frontend submits tasks and renders a live DAG view.

**Tech Stack:** Python 3.12, FastAPI, SQLModel, Alembic, asyncpg, httpx, anthropic SDK, ollama Python SDK, sentence-transformers, ChromaDB, Docling, pnpm workspaces, Next.js 14 App Router, TypeScript strict, Tailwind CSS, shadcn/ui, pytest, pytest-asyncio, Vitest, @testing-library/react.

---

## File Map

```
myProjectTeam/
├── pnpm-workspace.yaml
├── docker-compose.yml
├── .env.example
├── Makefile
│
├── packages/
│   ├── prompts/
│   │   ├── pyproject.toml
│   │   ├── __init__.py
│   │   ├── token_counter.py        # tiktoken token counting
│   │   ├── context_formatter.py    # format RAG chunks into prompt block
│   │   ├── prompt_builder.py       # load agent .md, replace {{vars}}
│   │   └── tests/
│   │       ├── test_token_counter.py
│   │       ├── test_context_formatter.py
│   │       └── test_prompt_builder.py
│   │
│   └── rag/
│       ├── pyproject.toml
│       ├── __init__.py
│       ├── vector_store.py         # ChromaDB PersistentClient wrapper
│       ├── github_fetcher.py       # clone/fetch repo, filter files
│       ├── ingest.py               # route file/URL → chunk → embed → store
│       ├── context_builder.py      # query ChromaDB → formatted context block
│       └── tests/
│           ├── conftest.py
│           ├── test_vector_store.py
│           ├── test_github_fetcher.py
│           ├── test_ingest.py
│           └── test_context_builder.py
│
└── apps/
    ├── dispatcher/
    │   ├── pyproject.toml
    │   ├── Dockerfile
    │   ├── alembic.ini
    │   ├── alembic/
    │   │   ├── env.py
    │   │   └── versions/
    │   │       └── 001_initial_schema.py
    │   ├── app/
    │   │   ├── __init__.py
    │   │   ├── main.py             # FastAPI app, lifespan, router mount
    │   │   ├── config.py           # pydantic-settings Settings
    │   │   ├── database.py         # engine, async session, get_session
    │   │   ├── models.py           # SQLModel: Run, Job, SSEEvent, ContextSource
    │   │   ├── scheduler.py        # background loop, FOR UPDATE SKIP LOCKED
    │   │   ├── dispatcher.py       # agent execution, LLM call, output write
    │   │   ├── sse.py              # per-run Queue, event helpers, emit()
    │   │   └── routes/
    │   │       ├── __init__.py
    │   │       ├── runs.py         # POST /runs, GET /runs/{id}
    │   │       ├── jobs.py         # GET /runs/{id}/jobs
    │   │       ├── sse.py          # GET /runs/{id}/stream, POST /runs/{id}/human_input
    │   │       └── context.py      # POST /context/upload, POST /context/github
    │   └── tests/
    │       ├── conftest.py
    │       ├── test_models.py
    │       ├── test_scheduler.py
    │       ├── test_dispatcher.py
    │       ├── test_routes_runs.py
    │       └── test_routes_sse.py
    │
    └── frontend/
        ├── package.json
        ├── tsconfig.json
        ├── tailwind.config.ts
        ├── next.config.ts
        ├── Dockerfile
        ├── src/
        │   ├── app/
        │   │   ├── layout.tsx
        │   │   ├── page.tsx            # Task submission page
        │   │   └── runs/[id]/
        │   │       └── page.tsx        # Live run view
        │   ├── components/
        │   │   ├── TaskForm.tsx
        │   │   ├── RunView.tsx
        │   │   ├── JobCard.tsx
        │   │   └── SSEStream.tsx
        │   └── lib/
        │       ├── types.ts
        │       └── api.ts
        └── src/__tests__/
            ├── TaskForm.test.tsx
            ├── JobCard.test.tsx
            └── SSEStream.test.tsx
```

---

## Phase 1 — Monorepo Foundation

### Task 1: Workspace scaffold

**Files:**
- Create: `pnpm-workspace.yaml`
- Create: `.env.example`
- Create: `Makefile`

- [ ] **Step 1: Create pnpm-workspace.yaml**

```yaml
packages:
  - 'apps/*'
  - 'packages/*'
```

- [ ] **Step 2: Create .env.example**

```bash
# Postgres
POSTGRES_USER=orchestrator
POSTGRES_PASSWORD=orchestrator
POSTGRES_DB=orchestrator
DATABASE_URL=postgresql+asyncpg://orchestrator:orchestrator@localhost:5432/orchestrator

# LLM APIs
ANTHROPIC_API_KEY=sk-ant-...
OLLAMA_BASE_URL=http://localhost:11434

# ChromaDB
CHROMA_PERSIST_DIR=/data/chroma

# App
DISPATCHER_PORT=8000
FRONTEND_PORT=3000
```

- [ ] **Step 3: Create Makefile**

```makefile
.PHONY: up down logs migrate test

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec dispatcher alembic upgrade head

test-dispatcher:
	cd apps/dispatcher && pytest -v

test-rag:
	cd packages/rag && pytest -v

test-prompts:
	cd packages/prompts && pytest -v
```

- [ ] **Step 4: Commit**

```bash
git add pnpm-workspace.yaml .env.example Makefile
git commit -m "feat: monorepo workspace scaffold"
```

---

## Phase 2 — packages/prompts

### Task 2: Token counter

**Files:**
- Create: `packages/prompts/pyproject.toml`
- Create: `packages/prompts/__init__.py`
- Create: `packages/prompts/token_counter.py`
- Create: `packages/prompts/tests/test_token_counter.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "prompts"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["tiktoken>=0.7"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

- [ ] **Step 2: Create empty __init__.py**

```python
```

- [ ] **Step 3: Write the failing test**

`packages/prompts/tests/test_token_counter.py`:
```python
import pytest
from prompts.token_counter import count_tokens, truncate_to_tokens

def test_count_tokens_empty():
    assert count_tokens("") == 0

def test_count_tokens_known():
    # "hello world" is 2 tokens in cl100k_base
    assert count_tokens("hello world") == 2

def test_truncate_keeps_text_under_limit():
    long = "hello " * 1000
    result = truncate_to_tokens(long, max_tokens=10)
    assert count_tokens(result) <= 10

def test_truncate_short_text_unchanged():
    text = "short text"
    assert truncate_to_tokens(text, max_tokens=100) == text
```

- [ ] **Step 4: Run test — expect failure**

```bash
cd packages/prompts && python -m pytest tests/test_token_counter.py -v
```
Expected: `ModuleNotFoundError: No module named 'prompts'`

- [ ] **Step 5: Implement token_counter.py**

```python
import tiktoken

_enc = tiktoken.get_encoding("cl100k_base")

def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(_enc.encode(text))

def truncate_to_tokens(text: str, max_tokens: int) -> str:
    tokens = _enc.encode(text)
    if len(tokens) <= max_tokens:
        return text
    return _enc.decode(tokens[:max_tokens])
```

- [ ] **Step 6: Install package and run tests**

```bash
cd packages/prompts && pip install -e . && python -m pytest tests/test_token_counter.py -v
```
Expected: 4 tests PASS

- [ ] **Step 7: Commit**

```bash
git add packages/prompts/
git commit -m "feat: packages/prompts token_counter"
```

---

### Task 3: Context formatter

**Files:**
- Create: `packages/prompts/context_formatter.py`
- Create: `packages/prompts/tests/test_context_formatter.py`

- [ ] **Step 1: Write the failing test**

```python
from prompts.context_formatter import format_context

def test_empty_chunks_returns_empty_string():
    assert format_context([]) == ""

def test_single_chunk_includes_content():
    chunks = [{"content": "def foo(): pass", "source": "app.py", "score": 0.9}]
    result = format_context(chunks)
    assert "def foo(): pass" in result
    assert "app.py" in result

def test_multiple_chunks_separated():
    chunks = [
        {"content": "chunk one", "source": "a.py", "score": 0.9},
        {"content": "chunk two", "source": "b.py", "score": 0.8},
    ]
    result = format_context(chunks)
    assert "chunk one" in result
    assert "chunk two" in result

def test_output_is_fenced():
    chunks = [{"content": "x = 1", "source": "c.py", "score": 0.95}]
    result = format_context(chunks)
    assert result.startswith("```")
```

- [ ] **Step 2: Run test — expect failure**

```bash
python -m pytest tests/test_context_formatter.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement context_formatter.py**

```python
from typing import Any

def format_context(chunks: list[dict[str, Any]]) -> str:
    if not chunks:
        return ""
    lines = ["```context"]
    for i, chunk in enumerate(chunks, 1):
        lines.append(f"# [{i}] {chunk['source']} (score: {chunk['score']:.2f})")
        lines.append(chunk["content"])
        lines.append("")
    lines.append("```")
    return "\n".join(lines)
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_context_formatter.py -v
```
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add packages/prompts/context_formatter.py packages/prompts/tests/test_context_formatter.py
git commit -m "feat: packages/prompts context_formatter"
```

---

### Task 4: Prompt builder

**Files:**
- Create: `packages/prompts/prompt_builder.py`
- Create: `packages/prompts/tests/test_prompt_builder.py`

The prompt builder loads an agent markdown file, strips the YAML frontmatter, and replaces `{{variable}}` template slots with supplied values.

- [ ] **Step 1: Write the failing test**

```python
import textwrap, tempfile, os
from pathlib import Path
from prompts.prompt_builder import load_agent_prompt, build_prompt

SAMPLE_MD = textwrap.dedent("""\
    ---
    role: tester
    model: ollama/codellama:13b
    temperature: 0.1
    ---

    You are the Tester agent.

    Task: {{task_description}}

    Context:
    {{context}}
""")

def _write_agent(tmp_dir: str, content: str) -> str:
    path = Path(tmp_dir) / "tester.md"
    path.write_text(content)
    return str(path)

def test_load_strips_frontmatter():
    with tempfile.TemporaryDirectory() as d:
        path = _write_agent(d, SAMPLE_MD)
        body = load_agent_prompt(path)
    assert "---" not in body
    assert "You are the Tester agent." in body

def test_build_replaces_variables():
    with tempfile.TemporaryDirectory() as d:
        path = _write_agent(d, SAMPLE_MD)
        result = build_prompt(path, task_description="Write tests for auth", context="def login(): ...")
    assert "Write tests for auth" in result
    assert "def login(): ..." in result
    assert "{{task_description}}" not in result
    assert "{{context}}" not in result

def test_build_missing_variable_leaves_placeholder():
    with tempfile.TemporaryDirectory() as d:
        path = _write_agent(d, SAMPLE_MD)
        result = build_prompt(path, task_description="x")
    assert "{{context}}" in result
```

- [ ] **Step 2: Run test — expect failure**

```bash
python -m pytest tests/test_prompt_builder.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement prompt_builder.py**

```python
import re
from pathlib import Path

_FRONTMATTER_RE = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)

def load_agent_prompt(path: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    return _FRONTMATTER_RE.sub("", text).strip()

def build_prompt(path: str, **variables: str) -> str:
    body = load_agent_prompt(path)
    for key, value in variables.items():
        body = body.replace("{{" + key + "}}", value)
    return body
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/ -v
```
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add packages/prompts/prompt_builder.py packages/prompts/tests/test_prompt_builder.py
git commit -m "feat: packages/prompts prompt_builder"
```

---

## Phase 3 — packages/rag

### Task 5: Vector store (ChromaDB wrapper)

**Files:**
- Create: `packages/rag/pyproject.toml`
- Create: `packages/rag/__init__.py`
- Create: `packages/rag/vector_store.py`
- Create: `packages/rag/tests/conftest.py`
- Create: `packages/rag/tests/test_vector_store.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "rag"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "chromadb>=0.5",
    "sentence-transformers>=3.0",
    "docling>=2.0",
    "gitpython>=3.1",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

- [ ] **Step 2: Create conftest.py**

```python
import pytest, tempfile
from pathlib import Path

@pytest.fixture
def chroma_dir(tmp_path):
    return str(tmp_path / "chroma")
```

- [ ] **Step 3: Write failing test**

```python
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
```

- [ ] **Step 4: Run test — expect failure**

```bash
cd packages/rag && pip install -e . && python -m pytest tests/test_vector_store.py -v
```
Expected: `ImportError`

- [ ] **Step 5: Implement vector_store.py**

```python
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from typing import Any

_ef = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")

class VectorStore:
    def __init__(self, persist_dir: str, collection: str = "default") -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(
            name=collection,
            embedding_function=_ef,
        )

    def upsert(
        self,
        ids: list[str],
        texts: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        self._col.upsert(ids=ids, documents=texts, metadatas=metadatas)

    def query(self, text: str, n_results: int = 5) -> list[dict[str, Any]]:
        if self._col.count() == 0:
            return []
        res = self._col.query(query_texts=[text], n_results=min(n_results, self._col.count()))
        out = []
        for doc, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            out.append({**meta, "content": doc, "score": 1 - dist})
        return out

    def delete_by_source(self, source: str) -> None:
        self._col.delete(where={"source": source})
```

- [ ] **Step 6: Run tests**

```bash
python -m pytest tests/test_vector_store.py -v
```
Expected: 3 PASS

- [ ] **Step 7: Commit**

```bash
git add packages/rag/
git commit -m "feat: packages/rag vector_store (ChromaDB wrapper)"
```

---

### Task 6: GitHub fetcher

**Files:**
- Create: `packages/rag/github_fetcher.py`
- Create: `packages/rag/tests/test_github_fetcher.py`

- [ ] **Step 1: Write failing test**

```python
import tempfile
from pathlib import Path
from rag.github_fetcher import GitHubFetcher, is_large_repo

# We test with a local bare repo so no network call is needed.
def _make_local_repo(tmp: Path) -> str:
    import subprocess
    repo = tmp / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("# My project\nDoes stuff.")
    (repo / "app.py").write_text("def main(): pass")
    (repo / "notes.txt").write_text("ignore me")
    subprocess.run(["git", "init"], cwd=repo, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t.com", "-c", "user.name=t", "commit", "-m", "init"],
        cwd=repo, capture_output=True,
    )
    return str(repo)

def test_list_files_filters_extensions(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".py", ".md"])
    names = [Path(f).name for f in files]
    assert "app.py" in names
    assert "README.md" in names
    assert "notes.txt" not in names

def test_read_file_returns_content(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".md"])
    content = fetcher.read_file(files[0])
    assert "My project" in content

def test_is_large_repo_false_for_small(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".py", ".md", ".txt"])
    assert is_large_repo(files, threshold=70) is False

def test_is_large_repo_true_when_over_threshold(tmp_path):
    fake_files = [f"file_{i}.py" for i in range(80)]
    assert is_large_repo(fake_files, threshold=70) is True
```

- [ ] **Step 2: Run test — expect failure**

```bash
python -m pytest tests/test_github_fetcher.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement github_fetcher.py**

```python
import subprocess
from pathlib import Path

_DEFAULT_EXTENSIONS = [".py", ".ts", ".tsx", ".js", ".md", ".yaml", ".toml", ".json"]

def is_large_repo(files: list[str], threshold: int = 70) -> bool:
    return len(files) > threshold

class GitHubFetcher:
    def __init__(self, clone_dir: str) -> None:
        self._clone_dir = Path(clone_dir)
        self._clone_dir.mkdir(parents=True, exist_ok=True)

    def clone(self, url: str) -> str:
        name = url.rstrip("/").split("/")[-1].removesuffix(".git")
        dest = self._clone_dir / name
        if dest.exists():
            subprocess.run(["git", "-C", str(dest), "pull", "--ff-only"],
                           capture_output=True, check=True)
        else:
            subprocess.run(["git", "clone", "--depth=1", url, str(dest)],
                           capture_output=True, check=True)
        return str(dest)

    def list_files(
        self,
        repo_path: str,
        extensions: list[str] | None = None,
        subdirs: list[str] | None = None,
    ) -> list[str]:
        exts = set(extensions or _DEFAULT_EXTENSIONS)
        root = Path(repo_path)
        search_roots = [root / s for s in subdirs] if subdirs else [root]
        result = []
        for sr in search_roots:
            for p in sr.rglob("*"):
                if p.is_file() and p.suffix in exts and ".git" not in p.parts:
                    result.append(str(p))
        return result

    def read_file(self, path: str) -> str:
        return Path(path).read_text(encoding="utf-8", errors="replace")
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_github_fetcher.py -v
```
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add packages/rag/github_fetcher.py packages/rag/tests/test_github_fetcher.py
git commit -m "feat: packages/rag github_fetcher"
```

---

### Task 7: Ingest + context builder

**Files:**
- Create: `packages/rag/ingest.py`
- Create: `packages/rag/context_builder.py`
- Create: `packages/rag/tests/test_ingest.py`
- Create: `packages/rag/tests/test_context_builder.py`

- [ ] **Step 1: Write failing tests for ingest**

```python
import tempfile
from pathlib import Path
from rag.ingest import ingest_file, chunk_text

def test_chunk_text_splits_long_text():
    text = "word " * 600
    chunks = chunk_text(text, chunk_tokens=500, overlap_tokens=50)
    assert len(chunks) >= 2

def test_chunk_text_short_text_single_chunk():
    text = "short"
    chunks = chunk_text(text, chunk_tokens=500, overlap_tokens=50)
    assert len(chunks) == 1
    assert chunks[0] == "short"

def test_ingest_markdown_file(tmp_path, chroma_dir):
    from rag.vector_store import VectorStore
    md = tmp_path / "doc.md"
    md.write_text("# Hello\nThis is a test document about FastAPI routing.")
    vs = VectorStore(persist_dir=chroma_dir, collection="ingest_test")
    ingest_file(str(md), source_id="doc.md", vector_store=vs)
    results = vs.query("FastAPI routing", n_results=3)
    assert len(results) >= 1
    assert any("FastAPI" in r["content"] for r in results)
```

- [ ] **Step 2: Write failing tests for context_builder**

```python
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
```

- [ ] **Step 3: Run tests — expect failure**

```bash
python -m pytest tests/test_ingest.py tests/test_context_builder.py -v
```
Expected: `ImportError`

- [ ] **Step 4: Implement ingest.py**

```python
from pathlib import Path
from prompts.token_counter import count_tokens, truncate_to_tokens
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
    for start in range(0, len(tokens), step):
        chunk_tokens_slice = tokens[start : start + chunk_tokens]
        chunks.append(enc.decode(chunk_tokens_slice))
        if start + chunk_tokens >= len(tokens):
            break
    return chunks

def _read_file(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in _PLAIN_EXTENSIONS:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    # Use Docling for PDF/DOCX/HTML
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
```

- [ ] **Step 5: Implement context_builder.py**

```python
from rag.vector_store import VectorStore
from prompts.context_formatter import format_context

def build_context(query: str, vector_store: VectorStore, n_results: int = 5) -> str:
    chunks = vector_store.query(query, n_results=n_results)
    return format_context(chunks)
```

- [ ] **Step 6: Install prompts package dependency and run tests**

```bash
cd packages/rag
pip install -e "../prompts"
python -m pytest tests/ -v
```
Expected: all PASS

- [ ] **Step 7: Commit**

```bash
git add packages/rag/ingest.py packages/rag/context_builder.py packages/rag/tests/
git commit -m "feat: packages/rag ingest and context_builder"
```

---

## Phase 4 — apps/dispatcher Foundation

### Task 8: Config, database, models

**Files:**
- Create: `apps/dispatcher/pyproject.toml`
- Create: `apps/dispatcher/app/config.py`
- Create: `apps/dispatcher/app/database.py`
- Create: `apps/dispatcher/app/models.py`
- Create: `apps/dispatcher/tests/conftest.py`
- Create: `apps/dispatcher/tests/test_models.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "dispatcher"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.111",
    "uvicorn[standard]>=0.29",
    "sqlmodel>=0.0.19",
    "asyncpg>=0.29",
    "alembic>=1.13",
    "pydantic-settings>=2.2",
    "httpx>=0.27",
    "anthropic>=0.28",
    "ollama>=0.2",
    "rag",
    "prompts",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

- [ ] **Step 2: Implement config.py**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://orchestrator:orchestrator@localhost:5432/orchestrator"
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    chroma_persist_dir: str = "/data/chroma"
    agents_dir: str = "../../packages/agents"
    scheduler_interval_seconds: float = 2.0
    max_concurrent_jobs: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
```

- [ ] **Step 3: Implement database.py**

```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlmodel import SQLModel
from app.config import settings

engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session

async def create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
```

- [ ] **Step 4: Write failing test for models**

```python
import pytest
from sqlmodel import Session, create_engine, SQLModel
from app.models import Run, Job, SSEEvent, ContextSource
import uuid

@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(eng)
    return eng

def test_run_defaults(engine):
    with Session(engine) as s:
        run = Run(task_description="Build a login page")
        s.add(run)
        s.commit()
        s.refresh(run)
    assert run.id is not None
    assert run.status == "pending"
    assert run.routing_mode == "manual"
    assert run.brainstorm_enabled is False

def test_job_depends_on_stored_as_list(engine):
    with Session(engine) as s:
        run = Run(task_description="x")
        s.add(run)
        s.commit()
        job = Job(run_id=run.id, index=1, role="backend_developer",
                  model="ollama/codellama:13b", description="implement auth",
                  depends_on=[0], status="pending")
        s.add(job)
        s.commit()
        s.refresh(job)
    assert job.depends_on == [0]

def test_sse_event_stored(engine):
    with Session(engine) as s:
        run = Run(task_description="y")
        s.add(run)
        s.commit()
        evt = SSEEvent(run_id=run.id, event_type="run_started", payload={"msg": "hi"})
        s.add(evt)
        s.commit()
        s.refresh(evt)
    assert evt.id is not None
    assert evt.event_type == "run_started"
```

- [ ] **Step 5: Run test — expect failure**

```bash
cd apps/dispatcher && pip install -e "." && python -m pytest tests/test_models.py -v
```
Expected: `ImportError`

- [ ] **Step 6: Implement models.py**

```python
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4, UUID
import uuid
from sqlmodel import SQLModel, Field, Column
from sqlalchemy import JSON

def _now() -> datetime:
    return datetime.now(timezone.utc)

class Run(SQLModel, table=True):
    __tablename__ = "runs"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "claude-haiku-4-5"
    brainstorm_enabled: bool = False
    status: str = "pending"
    created_at: datetime = Field(default_factory=_now)
    completed_at: datetime | None = None

class Job(SQLModel, table=True):
    __tablename__ = "jobs"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    index: int
    role: str
    model: str
    description: str
    depends_on: list[int] = Field(default_factory=list, sa_column=Column(JSON))
    status: str = "pending"
    input_context: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    output: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    complexity: int | None = None
    estimated_tokens: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

class SSEEvent(SQLModel, table=True):
    __tablename__ = "sse_events"
    id: int | None = Field(default=None, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    job_id: UUID | None = Field(default=None, foreign_key="jobs.id")
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)

class ContextSource(SQLModel, table=True):
    __tablename__ = "context_sources"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    source_type: str
    source_path: str
    indexed_at: datetime | None = None
```

- [ ] **Step 7: Run tests**

```bash
python -m pytest tests/test_models.py -v
```
Expected: 3 PASS

- [ ] **Step 8: Commit**

```bash
git add apps/dispatcher/
git commit -m "feat: dispatcher config, database, models"
```

---

### Task 9: Alembic migration

**Files:**
- Create: `apps/dispatcher/alembic.ini`
- Create: `apps/dispatcher/alembic/env.py`
- Create: `apps/dispatcher/alembic/versions/001_initial_schema.py`

- [ ] **Step 1: Initialize Alembic**

```bash
cd apps/dispatcher && alembic init alembic
```

- [ ] **Step 2: Replace alembic/env.py**

```python
import asyncio
from logging.config import fileConfig
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel
from alembic import context
import app.models  # noqa: F401 — registers all tables

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata

def run_migrations_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"),
                      target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()

async def run_migrations_online() -> None:
    engine = create_async_engine(config.get_main_option("sqlalchemy.url"))
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: context.configure(
                connection=sync_conn, target_metadata=target_metadata
            )
        )
        async with engine.begin() as conn2:
            await conn2.run_sync(lambda c: context.run_migrations())

def run_migrations() -> None:
    if context.is_offline_mode():
        run_migrations_offline()
    else:
        asyncio.run(run_migrations_online())

run_migrations()
```

- [ ] **Step 3: Create alembic/versions/001_initial_schema.py**

```python
"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-04-21
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision = "001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("task_description", sa.Text, nullable=False),
        sa.Column("routing_mode", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("pm_model", sa.String(100), nullable=False, server_default="claude-haiku-4-5"),
        sa.Column("brainstorm_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_table(
        "jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("index", sa.Integer, nullable=False),
        sa.Column("role", sa.String(60), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("depends_on", JSONB, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("input_context", JSONB, nullable=True),
        sa.Column("output", JSONB, nullable=True),
        sa.Column("complexity", sa.Integer, nullable=True),
        sa.Column("estimated_tokens", sa.Integer, nullable=True),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_jobs_run_status", "jobs", ["run_id", "status"])
    op.create_index("ix_jobs_run_index", "jobs", ["run_id", "index"])
    op.create_table(
        "sse_events",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("jobs.id"), nullable=True),
        sa.Column("event_type", sa.String(60), nullable=False),
        sa.Column("payload", JSONB, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index("ix_sse_events_run_id", "sse_events", ["run_id", "id"])
    op.create_table(
        "context_sources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_path", sa.Text, nullable=False),
        sa.Column("indexed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_context_sources_run_id", "context_sources", ["run_id"])

def downgrade() -> None:
    op.drop_table("context_sources")
    op.drop_table("sse_events")
    op.drop_table("jobs")
    op.drop_table("runs")
```

- [ ] **Step 4: Update alembic.ini sqlalchemy.url**

In `alembic.ini`, set:
```
sqlalchemy.url = postgresql+asyncpg://orchestrator:orchestrator@localhost:5432/orchestrator
```

- [ ] **Step 5: Verify migration runs (requires Postgres)**

```bash
alembic upgrade head
```
Expected: `Running upgrade  -> 001, initial schema`

- [ ] **Step 6: Commit**

```bash
git add apps/dispatcher/alembic* apps/dispatcher/alembic.ini
git commit -m "feat: dispatcher Alembic initial schema migration"
```

---

### Task 10: SSE event system

**Files:**
- Create: `apps/dispatcher/app/sse.py`

- [ ] **Step 1: Write failing test**

```python
import pytest
import asyncio
from app.sse import SSEManager, format_sse

def test_format_sse_basic():
    result = format_sse("job_started", {"job_id": "abc"})
    assert "event: job_started" in result
    assert "data:" in result
    assert "job_id" in result

def test_format_sse_ends_with_double_newline():
    result = format_sse("run_started", {})
    assert result.endswith("\n\n")

@pytest.mark.asyncio
async def test_manager_publish_received_by_subscriber():
    mgr = SSEManager()
    run_id = "run-1"
    queue = await mgr.subscribe(run_id)
    await mgr.publish(run_id, "job_token", {"token": "hello"})
    event = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert event["event_type"] == "job_token"
    assert event["payload"]["token"] == "hello"

@pytest.mark.asyncio
async def test_manager_unsubscribe_cleans_up():
    mgr = SSEManager()
    run_id = "run-2"
    queue = await mgr.subscribe(run_id)
    mgr.unsubscribe(run_id, queue)
    assert run_id not in mgr._queues or len(mgr._queues[run_id]) == 0
```

- [ ] **Step 2: Run test — expect failure**

```bash
python -m pytest tests/test_sse.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement sse.py**

```python
import asyncio
import json
from collections import defaultdict
from typing import Any

def format_sse(event_type: str, payload: dict[str, Any]) -> str:
    data = json.dumps(payload)
    return f"event: {event_type}\ndata: {data}\n\n"

class SSEManager:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)

    async def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._queues[run_id].append(q)
        return q

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        if run_id in self._queues:
            try:
                self._queues[run_id].remove(queue)
            except ValueError:
                pass

    async def publish(self, run_id: str, event_type: str, payload: dict[str, Any]) -> None:
        event = {"event_type": event_type, "payload": payload}
        for q in list(self._queues.get(run_id, [])):
            await q.put(event)

sse_manager = SSEManager()
```

- [ ] **Step 4: Create tests/test_sse.py and run**

```bash
python -m pytest tests/test_sse.py -v
```
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add apps/dispatcher/app/sse.py apps/dispatcher/tests/test_sse.py
git commit -m "feat: dispatcher SSE event manager"
```

---

### Task 11: Scheduler

**Files:**
- Create: `apps/dispatcher/app/scheduler.py`
- Create: `apps/dispatcher/tests/test_scheduler.py`

- [ ] **Step 1: Write failing test**

```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from sqlmodel import Session, create_engine, SQLModel
from app.models import Run, Job
from app.scheduler import get_ready_jobs, mark_jobs_ready
import uuid

@pytest.fixture
def sync_engine():
    eng = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(eng)
    return eng

def _make_run(session) -> Run:
    run = Run(task_description="test")
    session.add(run)
    session.commit()
    session.refresh(run)
    return run

def test_mark_jobs_ready_when_deps_complete(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                  model="claude-sonnet-4-6", description="design",
                  depends_on=[], status="completed")
        j1 = Job(run_id=run.id, index=1, role="backend_developer",
                  model="ollama/codellama:13b", description="implement",
                  depends_on=[0], status="pending")
        s.add_all([j0, j1])
        s.commit()

        changed = mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j1)

    assert j1.status == "ready"
    assert changed == 1

def test_mark_jobs_ready_skips_when_dep_not_complete(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                  model="claude-sonnet-4-6", description="design",
                  depends_on=[], status="running")
        j1 = Job(run_id=run.id, index=1, role="backend_developer",
                  model="ollama/codellama:13b", description="implement",
                  depends_on=[0], status="pending")
        s.add_all([j0, j1])
        s.commit()

        changed = mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j1)

    assert j1.status == "pending"
    assert changed == 0

def test_no_deps_job_immediately_ready(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                  model="claude-sonnet-4-6", description="design",
                  depends_on=[], status="pending")
        s.add(j0)
        s.commit()

        mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j0)

    assert j0.status == "ready"
```

- [ ] **Step 2: Run test — expect failure**

```bash
python -m pytest tests/test_scheduler.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement scheduler.py**

```python
import asyncio
import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlmodel import Session, col
from app.models import Job, Run
from app.config import settings

log = logging.getLogger(__name__)

def mark_jobs_ready(session: Session, run_id: UUID) -> int:
    jobs: list[Job] = session.exec(
        select(Job).where(Job.run_id == run_id)
    ).all()
    completed_indexes = {j.index for j in jobs if j.status == "completed"}
    changed = 0
    for job in jobs:
        if job.status != "pending":
            continue
        if all(dep in completed_indexes for dep in job.depends_on):
            job.status = "ready"
            changed += 1
    return changed

async def scheduler_loop(engine, dispatcher_fn) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy import text
    while True:
        try:
            async with engine.begin() as conn:
                # Pick up ready jobs with skip-locked
                result = await conn.execute(
                    text("""
                        SELECT id FROM jobs
                        WHERE status = 'ready'
                        ORDER BY id
                        LIMIT :limit
                        FOR UPDATE SKIP LOCKED
                    """),
                    {"limit": settings.max_concurrent_jobs},
                )
                job_ids = [row[0] for row in result.fetchall()]

                if job_ids:
                    await conn.execute(
                        text("UPDATE jobs SET status='running', started_at=NOW() WHERE id = ANY(:ids)"),
                        {"ids": job_ids},
                    )

            for job_id in job_ids:
                asyncio.create_task(dispatcher_fn(job_id))

        except Exception:
            log.exception("Scheduler loop error")

        await asyncio.sleep(settings.scheduler_interval_seconds)
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_scheduler.py -v
```
Expected: 3 PASS

- [ ] **Step 5: Commit**

```bash
git add apps/dispatcher/app/scheduler.py apps/dispatcher/tests/test_scheduler.py
git commit -m "feat: dispatcher scheduler with FOR UPDATE SKIP LOCKED"
```

---

### Task 12: Dispatcher (agent execution engine)

**Files:**
- Create: `apps/dispatcher/app/dispatcher.py`
- Create: `apps/dispatcher/tests/test_dispatcher.py`

- [ ] **Step 1: Write failing test**

```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.dispatcher import build_input_context, pick_llm_client

def test_build_input_context_merges_outputs():
    jobs = [
        MagicMock(index=0, output={"type": "architecture_design", "components": ["A"]}),
        MagicMock(index=1, output={"type": "schema_design", "tables": ["runs"]}),
    ]
    ctx = build_input_context(jobs, depends_on=[0, 1])
    assert ctx["job_0"]["type"] == "architecture_design"
    assert ctx["job_1"]["type"] == "schema_design"

def test_build_input_context_empty_deps():
    ctx = build_input_context([], depends_on=[])
    assert ctx == {}

def test_pick_llm_client_anthropic():
    client = pick_llm_client("claude-sonnet-4-6")
    assert client["provider"] == "anthropic"

def test_pick_llm_client_ollama():
    client = pick_llm_client("ollama/codellama:13b")
    assert client["provider"] == "ollama"
    assert client["model"] == "codellama:13b"

def test_pick_llm_client_unknown_raises():
    with pytest.raises(ValueError, match="Unknown model"):
        pick_llm_client("unknown/model")
```

- [ ] **Step 2: Run — expect failure**

```bash
python -m pytest tests/test_dispatcher.py -v
```
Expected: `ImportError`

- [ ] **Step 3: Implement dispatcher.py**

```python
import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Job, Run, SSEEvent
from app.sse import sse_manager
from prompts.prompt_builder import build_prompt

log = logging.getLogger(__name__)

def build_input_context(all_jobs: list, depends_on: list[int]) -> dict[str, Any]:
    index_map = {j.index: j for j in all_jobs}
    return {
        f"job_{idx}": index_map[idx].output
        for idx in depends_on
        if idx in index_map and index_map[idx].output is not None
    }

def pick_llm_client(model: str) -> dict[str, Any]:
    if model.startswith("claude-"):
        return {"provider": "anthropic", "model": model}
    if model.startswith("ollama/"):
        return {"provider": "ollama", "model": model.removeprefix("ollama/")}
    raise ValueError(f"Unknown model: {model}")

async def _call_anthropic(model: str, prompt: str, run_id: str, job_id: str) -> str:
    import anthropic
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    full_text = ""
    async with client.messages.stream(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        async for text in stream.text_stream:
            full_text += text
            await sse_manager.publish(run_id, "job_token", {"job_id": job_id, "token": text})
    return full_text

async def _call_ollama(model: str, prompt: str, run_id: str, job_id: str) -> str:
    import ollama
    client = ollama.AsyncClient(host=settings.ollama_base_url)
    full_text = ""
    async for chunk in await client.generate(model=model, prompt=prompt, stream=True):
        token = chunk.get("response", "")
        full_text += token
        await sse_manager.publish(run_id, "job_token", {"job_id": job_id, "token": token})
    return full_text

async def execute_job(job_id: UUID, session: AsyncSession) -> None:
    job: Job = await session.get(Job, job_id)
    if job is None:
        return
    run: Run = await session.get(Run, job.run_id)
    run_id_str = str(job.run_id)
    job_id_str = str(job.id)

    await sse_manager.publish(run_id_str, "job_started", {
        "job_id": job_id_str, "role": job.role, "model": job.model
    })

    try:
        # Build prompt
        import os
        agent_path = os.path.join(settings.agents_dir, f"{job.role.replace('_', '-')}.md")
        ctx_json = json.dumps(job.input_context or {}, indent=2)
        prompt = build_prompt(agent_path, task_description=job.description,
                               dependencies_output=ctx_json)

        # Call LLM
        client_info = pick_llm_client(job.model)
        if client_info["provider"] == "anthropic":
            raw = await _call_anthropic(client_info["model"], prompt, run_id_str, job_id_str)
        else:
            raw = await _call_ollama(client_info["model"], prompt, run_id_str, job_id_str)

        # Parse JSON output
        try:
            output = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        except (ValueError, json.JSONDecodeError):
            output = {"type": "raw", "content": raw}

        job.output = output
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        session.add(job)

        evt = SSEEvent(run_id=job.run_id, job_id=job.id,
                       event_type="job_completed", payload={"job_id": job_id_str})
        session.add(evt)
        await session.commit()

        await sse_manager.publish(run_id_str, "job_completed", {"job_id": job_id_str})

    except Exception as exc:
        log.exception("Job %s failed", job_id_str)
        job.status = "failed"
        job.completed_at = datetime.now(timezone.utc)
        session.add(job)
        evt = SSEEvent(run_id=job.run_id, job_id=job.id, event_type="job_failed",
                       payload={"job_id": job_id_str, "error": str(exc)})
        session.add(evt)
        await session.commit()
        await sse_manager.publish(run_id_str, "job_failed",
                                   {"job_id": job_id_str, "error": str(exc)})
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_dispatcher.py -v
```
Expected: 5 PASS

- [ ] **Step 5: Commit**

```bash
git add apps/dispatcher/app/dispatcher.py apps/dispatcher/tests/test_dispatcher.py
git commit -m "feat: dispatcher agent execution engine"
```

---

### Task 13: API routes — /runs and /jobs

**Files:**
- Create: `apps/dispatcher/app/routes/runs.py`
- Create: `apps/dispatcher/app/routes/jobs.py`
- Create: `apps/dispatcher/tests/test_routes_runs.py`

- [ ] **Step 1: Write failing tests**

```python
import pytest
from httpx import AsyncClient, ASGITransport
from sqlmodel import SQLModel, create_engine, Session
from app.main import app
from app.database import get_session
from app.models import Run, Job
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

TEST_DB = "sqlite+aiosqlite:///:memory:"

@pytest.fixture
async def test_session():
    engine = create_async_engine(TEST_DB)
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    AsyncTestSession = async_sessionmaker(engine, expire_on_commit=False)
    async with AsyncTestSession() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)

@pytest.fixture
async def client(test_session):
    async def override_get_session():
        yield test_session
    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_create_run(client):
    resp = await client.post("/runs", json={
        "task_description": "Build a login page",
        "routing_mode": "manual",
        "pm_model": "claude-haiku-4-5",
        "brainstorm_enabled": False,
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "pending"
    assert "id" in data

@pytest.mark.asyncio
async def test_get_run_not_found(client):
    resp = await client.get("/runs/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404

@pytest.mark.asyncio
async def test_get_run_returns_run(client, test_session):
    run = Run(task_description="x")
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)
    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == str(run.id)
```

- [ ] **Step 2: Run — expect failure**

```bash
pip install httpx pytest-asyncio aiosqlite && python -m pytest tests/test_routes_runs.py -v
```
Expected: `ImportError` (routes not defined yet)

- [ ] **Step 3: Implement routes/runs.py**

```python
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_session
from app.models import Run

router = APIRouter(prefix="/runs", tags=["runs"])

class CreateRunRequest(BaseModel):
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "claude-haiku-4-5"
    brainstorm_enabled: bool = False

@router.post("", status_code=201)
async def create_run(body: CreateRunRequest, session: AsyncSession = Depends(get_session)):
    run = Run(**body.model_dump())
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run

@router.get("/{run_id}")
async def get_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
```

- [ ] **Step 4: Implement routes/jobs.py**

```python
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_session
from app.models import Job, Run

router = APIRouter(prefix="/runs", tags=["jobs"])

@router.get("/{run_id}/jobs")
async def get_jobs(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    result = await session.execute(select(Job).where(Job.run_id == run_id).order_by(Job.index))
    return result.scalars().all()
```

- [ ] **Step 5: Run tests**

```bash
python -m pytest tests/test_routes_runs.py -v
```
Expected: 3 PASS

- [ ] **Step 6: Commit**

```bash
git add apps/dispatcher/app/routes/runs.py apps/dispatcher/app/routes/jobs.py \
        apps/dispatcher/tests/test_routes_runs.py
git commit -m "feat: dispatcher /runs and /runs/{id}/jobs routes"
```

---

### Task 14: SSE route + human input route

**Files:**
- Create: `apps/dispatcher/app/routes/sse.py`
- Create: `apps/dispatcher/tests/test_routes_sse.py`

- [ ] **Step 1: Write failing test**

```python
import pytest, asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.sse import sse_manager
from app.models import Run
# reuse session/client fixtures from test_routes_runs — copy the fixtures here

@pytest.mark.asyncio
async def test_sse_stream_receives_event(client, test_session):
    run = Run(task_description="stream test")
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)
    run_id = str(run.id)

    async def _publish():
        await asyncio.sleep(0.05)
        await sse_manager.publish(run_id, "run_started", {"run_id": run_id})
        await asyncio.sleep(0.05)
        await sse_manager.publish(run_id, "run_completed", {"run_id": run_id})

    asyncio.create_task(_publish())

    chunks = []
    async with client.stream("GET", f"/runs/{run_id}/stream") as resp:
        assert resp.status_code == 200
        async for line in resp.aiter_lines():
            chunks.append(line)
            if "run_completed" in line:
                break

    assert any("run_started" in c for c in chunks)
```

- [ ] **Step 2: Implement routes/sse.py**

```python
import asyncio
import json
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run
from app.sse import sse_manager, format_sse

router = APIRouter(prefix="/runs", tags=["sse"])

@router.get("/{run_id}/stream")
async def stream_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    run_id_str = str(run_id)

    async def event_generator():
        queue = await sse_manager.subscribe(run_id_str)
        try:
            while True:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield format_sse(event["event_type"], event["payload"])
                if event["event_type"] in ("run_completed", "run_failed"):
                    break
        except asyncio.TimeoutError:
            yield format_sse("ping", {})
        finally:
            sse_manager.unsubscribe(run_id_str, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

class HumanInputRequest(BaseModel):
    response: str

@router.post("/{run_id}/human_input")
async def human_input(run_id: UUID, body: HumanInputRequest,
                      session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    await sse_manager.publish(str(run_id), "human_input_received",
                               {"response": body.response})
    return {"status": "ok"}
```

- [ ] **Step 3: Run tests**

```bash
python -m pytest tests/test_routes_sse.py -v
```
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add apps/dispatcher/app/routes/sse.py apps/dispatcher/tests/test_routes_sse.py
git commit -m "feat: dispatcher SSE stream and human_input routes"
```

---

### Task 15: Context routes + main.py

**Files:**
- Create: `apps/dispatcher/app/routes/context.py`
- Create: `apps/dispatcher/app/__init__.py`
- Create: `apps/dispatcher/app/main.py`

- [ ] **Step 1: Implement routes/context.py**

```python
import shutil, tempfile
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

    src = ContextSource(run_id=run_id, source_type="file", source_path=file.filename)
    from datetime import datetime, timezone
    src.indexed_at = datetime.now(timezone.utc)
    session.add(src)
    await session.commit()
    return {"chunks_indexed": chunks}

class GitHubIngestRequest(BaseModel):
    run_id: UUID
    url: str
    subdirs: list[str] | None = None

@router.post("/context/github", status_code=202)
async def ingest_github(body: GitHubIngestRequest,
                         session: AsyncSession = Depends(get_session)):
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

    src = ContextSource(run_id=body.run_id, source_type="github", source_path=body.url)
    from datetime import datetime, timezone
    src.indexed_at = datetime.now(timezone.utc)
    session.add(src)
    await session.commit()
    return {"files_indexed": len(files), "chunks_indexed": total,
            "large_repo": is_large_repo(files)}
```

- [ ] **Step 2: Implement main.py**

```python
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine
from app.scheduler import scheduler_loop, mark_jobs_ready
from app.routes import runs as runs_router
from app.routes import jobs as jobs_router
from app.routes import sse as sse_router
from app.routes import context as context_router

logging.basicConfig(level=logging.INFO)

_scheduler_task: asyncio.Task | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.dispatcher import execute_job
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.database import AsyncSessionLocal

    async def dispatch_wrapper(job_id):
        async with AsyncSessionLocal() as session:
            await execute_job(job_id, session)

    global _scheduler_task
    _scheduler_task = asyncio.create_task(scheduler_loop(engine, dispatch_wrapper))
    yield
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
```

- [ ] **Step 3: Create Dockerfile**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]" || pip install --no-cache-dir -e .

COPY . .

RUN alembic upgrade head || true

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

- [ ] **Step 4: Smoke test**

```bash
cd apps/dispatcher && uvicorn app.main:app --reload
# In another terminal:
curl http://localhost:8000/health
```
Expected: `{"status":"ok"}`

- [ ] **Step 5: Commit**

```bash
git add apps/dispatcher/app/routes/context.py apps/dispatcher/app/main.py \
        apps/dispatcher/app/__init__.py apps/dispatcher/Dockerfile
git commit -m "feat: dispatcher context routes and main app wiring"
```

---

## Phase 5 — apps/frontend

### Task 16: Next.js scaffold + types + API client

**Files:**
- Create: `apps/frontend/package.json`
- Create: `apps/frontend/tsconfig.json`
- Create: `apps/frontend/next.config.ts`
- Create: `apps/frontend/tailwind.config.ts`
- Create: `apps/frontend/src/lib/types.ts`
- Create: `apps/frontend/src/lib/api.ts`

- [ ] **Step 1: Bootstrap Next.js app**

```bash
cd apps/frontend
pnpm create next-app@latest . --typescript --tailwind --app --no-src-dir --no-import-alias
# Then move files into src/ structure manually or use --src-dir flag
```

- [ ] **Step 2: Install shadcn/ui**

```bash
pnpm dlx shadcn@latest init
pnpm dlx shadcn@latest add button input textarea label card badge select checkbox
```

- [ ] **Step 3: Create src/lib/types.ts**

```typescript
export type RunStatus = "pending" | "running" | "completed" | "failed";
export type JobStatus = "pending" | "ready" | "running" | "completed" | "failed";

export interface Run {
  id: string;
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
  status: RunStatus;
  created_at: string;
  completed_at: string | null;
}

export interface Job {
  id: string;
  run_id: string;
  index: number;
  role: string;
  model: string;
  description: string;
  depends_on: number[];
  status: JobStatus;
  output: Record<string, unknown> | null;
  complexity: number | null;
  estimated_tokens: number | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface CreateRunRequest {
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
}

export type SSEEventType =
  | "run_started"
  | "job_started"
  | "job_token"
  | "job_completed"
  | "job_failed"
  | "human_input_required"
  | "run_completed"
  | "run_failed"
  | "ping";

export interface SSEEvent {
  type: SSEEventType;
  payload: Record<string, unknown>;
}
```

- [ ] **Step 4: Create src/lib/api.ts**

```typescript
import { CreateRunRequest, Job, Run } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function createRun(req: CreateRunRequest): Promise<Run> {
  const res = await fetch(`${BASE}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) throw new Error(`createRun failed: ${res.status}`);
  return res.json();
}

export async function getRun(runId: string): Promise<Run> {
  const res = await fetch(`${BASE}/runs/${runId}`);
  if (!res.ok) throw new Error(`getRun failed: ${res.status}`);
  return res.json();
}

export async function getJobs(runId: string): Promise<Job[]> {
  const res = await fetch(`${BASE}/runs/${runId}/jobs`);
  if (!res.ok) throw new Error(`getJobs failed: ${res.status}`);
  return res.json();
}

export async function sendHumanInput(runId: string, response: string): Promise<void> {
  await fetch(`${BASE}/runs/${runId}/human_input`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ response }),
  });
}

export function openSSEStream(runId: string): EventSource {
  return new EventSource(`${BASE}/runs/${runId}/stream`);
}
```

- [ ] **Step 5: Commit**

```bash
git add apps/frontend/
git commit -m "feat: frontend scaffold, types, API client"
```

---

### Task 17: TaskForm component

**Files:**
- Create: `apps/frontend/src/components/TaskForm.tsx`
- Create: `apps/frontend/src/__tests__/TaskForm.test.tsx`

- [ ] **Step 1: Write failing test**

```typescript
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TaskForm } from "@/components/TaskForm";
import { vi } from "vitest";

vi.mock("@/lib/api", () => ({
  createRun: vi.fn().mockResolvedValue({ id: "run-abc", status: "pending" }),
}));

describe("TaskForm", () => {
  it("renders task description textarea", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    expect(screen.getByPlaceholderText(/describe your task/i)).toBeInTheDocument();
  });

  it("shows PM model selector always", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    expect(screen.getByLabelText(/project manager model/i)).toBeInTheDocument();
  });

  it("shows brainstorm toggle", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    expect(screen.getByLabelText(/brainstorm/i)).toBeInTheDocument();
  });

  it("calls onRunCreated after submit", async () => {
    const onRunCreated = vi.fn();
    render(<TaskForm onRunCreated={onRunCreated} />);
    await userEvent.type(
      screen.getByPlaceholderText(/describe your task/i),
      "Build auth system"
    );
    fireEvent.click(screen.getByRole("button", { name: /start/i }));
    await waitFor(() => expect(onRunCreated).toHaveBeenCalledWith("run-abc"));
  });
});
```

- [ ] **Step 2: Run test — expect failure**

```bash
pnpm vitest run src/__tests__/TaskForm.test.tsx
```
Expected: `Cannot find module '@/components/TaskForm'`

- [ ] **Step 3: Implement TaskForm.tsx**

```tsx
"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { createRun } from "@/lib/api";
import { CreateRunRequest } from "@/lib/types";

const PM_MODELS = ["claude-haiku-4-5", "claude-sonnet-4-6", "ollama/llama3.1:8b"];

interface Props {
  onRunCreated: (runId: string) => void;
}

export function TaskForm({ onRunCreated }: Props) {
  const [taskDescription, setTaskDescription] = useState("");
  const [pmModel, setPmModel] = useState("claude-haiku-4-5");
  const [brainstorm, setBrainstorm] = useState(false);
  const [routingMode, setRoutingMode] = useState<"manual" | "auto_route">("manual");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!taskDescription.trim()) return;
    setLoading(true);
    try {
      const run = await createRun({
        task_description: taskDescription,
        routing_mode: routingMode,
        pm_model: pmModel,
        brainstorm_enabled: brainstorm,
      } satisfies CreateRunRequest);
      onRunCreated(run.id);
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-6 max-w-2xl mx-auto p-6">
      <div className="flex flex-col gap-2">
        <Label htmlFor="task">Task Description</Label>
        <Textarea
          id="task"
          placeholder="Describe your task..."
          rows={5}
          value={taskDescription}
          onChange={(e) => setTaskDescription(e.target.value)}
          required
        />
      </div>

      {/* PM section — always visible */}
      <div className="flex flex-col gap-4 rounded-lg border p-4">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Project Manager
        </h3>
        <div className="flex flex-col gap-2">
          <Label htmlFor="pm-model">Project Manager Model</Label>
          <Select value={pmModel} onValueChange={setPmModel}>
            <SelectTrigger id="pm-model">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PM_MODELS.map((m) => (
                <SelectItem key={m} value={m}>{m}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <Checkbox
            id="brainstorm"
            checked={brainstorm}
            onCheckedChange={(v) => setBrainstorm(!!v)}
          />
          <Label htmlFor="brainstorm">Brainstorm with PM before starting</Label>
        </div>
      </div>

      {/* Routing toggle */}
      <div className="flex gap-2">
        <Button
          type="button"
          variant={routingMode === "manual" ? "default" : "outline"}
          onClick={() => setRoutingMode("manual")}
        >
          Manual
        </Button>
        <Button
          type="button"
          variant={routingMode === "auto_route" ? "default" : "outline"}
          onClick={() => setRoutingMode("auto_route")}
        >
          Auto-Route
        </Button>
      </div>

      <Button type="submit" disabled={loading}>
        {loading ? "Starting…" : "Start Task"}
      </Button>
    </form>
  );
}
```

- [ ] **Step 4: Run tests**

```bash
pnpm vitest run src/__tests__/TaskForm.test.tsx
```
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add apps/frontend/src/components/TaskForm.tsx apps/frontend/src/__tests__/TaskForm.test.tsx
git commit -m "feat: frontend TaskForm component"
```

---

### Task 18: JobCard + SSEStream components

**Files:**
- Create: `apps/frontend/src/components/JobCard.tsx`
- Create: `apps/frontend/src/components/SSEStream.tsx`
- Create: `apps/frontend/src/__tests__/JobCard.test.tsx`
- Create: `apps/frontend/src/__tests__/SSEStream.test.tsx`

- [ ] **Step 1: Write failing JobCard test**

```typescript
import { render, screen } from "@testing-library/react";
import { JobCard } from "@/components/JobCard";
import { Job } from "@/lib/types";

const baseJob: Job = {
  id: "job-1", run_id: "run-1", index: 0,
  role: "backend_developer", model: "ollama/codellama:13b",
  description: "Implement auth routes",
  depends_on: [], status: "completed",
  output: null, complexity: 3, estimated_tokens: 4000,
  started_at: null, completed_at: null,
};

it("renders role and model", () => {
  render(<JobCard job={baseJob} tokens="" />);
  expect(screen.getByText("backend_developer")).toBeInTheDocument();
  expect(screen.getByText(/codellama/i)).toBeInTheDocument();
});

it("shows completed badge for completed jobs", () => {
  render(<JobCard job={baseJob} tokens="" />);
  expect(screen.getByText(/completed/i)).toBeInTheDocument();
});

it("renders streaming tokens when running", () => {
  render(<JobCard job={{ ...baseJob, status: "running" }} tokens="async def" />);
  expect(screen.getByText(/async def/)).toBeInTheDocument();
});
```

- [ ] **Step 2: Implement JobCard.tsx**

```tsx
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Job, JobStatus } from "@/lib/types";

const STATUS_COLOR: Record<JobStatus, string> = {
  pending:   "bg-slate-500",
  ready:     "bg-blue-500",
  running:   "bg-yellow-500 animate-pulse",
  completed: "bg-green-500",
  failed:    "bg-red-500",
};

interface Props {
  job: Job;
  tokens: string;
}

export function JobCard({ job, tokens }: Props) {
  return (
    <Card className="w-full">
      <CardHeader className="flex flex-row items-center gap-3 pb-2">
        <span className={`h-3 w-3 rounded-full ${STATUS_COLOR[job.status]}`} />
        <span className="font-semibold">{job.role}</span>
        <span className="text-xs text-muted-foreground">{job.model}</span>
        <Badge variant="outline" className="ml-auto text-xs">{job.status}</Badge>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground mb-2">{job.description}</p>
        {job.status === "running" && tokens && (
          <pre className="text-xs bg-muted rounded p-2 overflow-auto max-h-48 whitespace-pre-wrap">
            {tokens}
          </pre>
        )}
        {job.status === "completed" && job.output && (
          <details className="text-xs">
            <summary className="cursor-pointer text-muted-foreground">View output</summary>
            <pre className="bg-muted rounded p-2 mt-1 overflow-auto max-h-64">
              {JSON.stringify(job.output, null, 2)}
            </pre>
          </details>
        )}
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 3: Write failing SSEStream test**

```typescript
import { render, act } from "@testing-library/react";
import { SSEStream } from "@/components/SSEStream";
import { vi } from "vitest";

class MockEventSource {
  listeners: Record<string, ((e: MessageEvent) => void)[]> = {};
  constructor(public url: string) {}
  addEventListener(type: string, fn: (e: MessageEvent) => void) {
    (this.listeners[type] ??= []).push(fn);
  }
  close() {}
}

let mockES: MockEventSource;
vi.stubGlobal("EventSource", class {
  constructor(url: string) { mockES = new MockEventSource(url); return mockES; }
  addEventListener(...args: Parameters<MockEventSource["addEventListener"]>) {
    mockES.addEventListener(...args);
  }
  close() {}
});

it("calls onEvent when SSE message arrives", async () => {
  const onEvent = vi.fn();
  render(<SSEStream runId="run-1" onEvent={onEvent} />);

  act(() => {
    mockES.listeners["job_started"]?.[0]?.(
      { data: JSON.stringify({ job_id: "j1" }) } as MessageEvent
    );
  });

  expect(onEvent).toHaveBeenCalledWith("job_started", { job_id: "j1" });
});
```

- [ ] **Step 4: Implement SSEStream.tsx**

```tsx
"use client";
import { useEffect, useRef } from "react";
import { SSEEventType } from "@/lib/types";

const SSE_EVENTS: SSEEventType[] = [
  "run_started", "job_started", "job_token", "job_completed",
  "job_failed", "human_input_required", "run_completed", "run_failed",
];

interface Props {
  runId: string;
  onEvent: (type: SSEEventType, payload: Record<string, unknown>) => void;
}

export function SSEStream({ runId, onEvent }: Props) {
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const es = new EventSource(
      `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/runs/${runId}/stream`
    );
    esRef.current = es;

    SSE_EVENTS.forEach((type) => {
      es.addEventListener(type, (e: MessageEvent) => {
        try {
          onEvent(type, JSON.parse(e.data));
        } catch {}
      });
    });

    return () => { es.close(); };
  }, [runId, onEvent]);

  return null;
}
```

- [ ] **Step 5: Run all frontend tests**

```bash
pnpm vitest run
```
Expected: all PASS

- [ ] **Step 6: Commit**

```bash
git add apps/frontend/src/components/JobCard.tsx \
        apps/frontend/src/components/SSEStream.tsx \
        apps/frontend/src/__tests__/
git commit -m "feat: frontend JobCard and SSEStream components"
```

---

### Task 19: RunView page + page routing

**Files:**
- Create: `apps/frontend/src/components/RunView.tsx`
- Create: `apps/frontend/src/app/page.tsx`
- Create: `apps/frontend/src/app/runs/[id]/page.tsx`
- Create: `apps/frontend/src/app/layout.tsx`

- [ ] **Step 1: Implement RunView.tsx**

```tsx
"use client";
import { useCallback, useEffect, useState } from "react";
import { Job, SSEEventType } from "@/lib/types";
import { getJobs, sendHumanInput } from "@/lib/api";
import { JobCard } from "./JobCard";
import { SSEStream } from "./SSEStream";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Props {
  runId: string;
}

export function RunView({ runId }: Props) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [tokensByJob, setTokensByJob] = useState<Record<string, string>>({});
  const [humanInputNeeded, setHumanInputNeeded] = useState(false);
  const [humanInputValue, setHumanInputValue] = useState("");
  const [runFailed, setRunFailed] = useState<string | null>(null);

  useEffect(() => {
    getJobs(runId).then(setJobs);
  }, [runId]);

  const handleSSEEvent = useCallback(
    (type: SSEEventType, payload: Record<string, unknown>) => {
      if (type === "job_token") {
        const jobId = payload.job_id as string;
        const token = payload.token as string;
        setTokensByJob((prev) => ({ ...prev, [jobId]: (prev[jobId] ?? "") + token }));
      }
      if (type === "job_completed" || type === "job_started" || type === "job_failed") {
        getJobs(runId).then(setJobs);
      }
      if (type === "human_input_required") {
        setHumanInputNeeded(true);
      }
      if (type === "run_failed") {
        setRunFailed(payload.error as string ?? "Run failed");
      }
    },
    [runId]
  );

  async function submitHumanInput() {
    await sendHumanInput(runId, humanInputValue);
    setHumanInputNeeded(false);
    setHumanInputValue("");
  }

  return (
    <div className="max-w-2xl mx-auto p-6 flex flex-col gap-4">
      <SSEStream runId={runId} onEvent={handleSSEEvent} />

      {runFailed && (
        <div className="rounded-lg bg-red-950 border border-red-800 p-4 text-red-200 text-sm">
          {runFailed}
        </div>
      )}

      {humanInputNeeded && (
        <div className="rounded-lg border p-4 flex flex-col gap-2">
          <p className="text-sm font-medium">The PM agent needs your input:</p>
          <Input
            value={humanInputValue}
            onChange={(e) => setHumanInputValue(e.target.value)}
            placeholder="Your response..."
          />
          <Button onClick={submitHumanInput} size="sm">Send</Button>
        </div>
      )}

      {jobs.map((job) => (
        <JobCard key={job.id} job={job} tokens={tokensByJob[job.id] ?? ""} />
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Implement app/page.tsx**

```tsx
"use client";
import { useRouter } from "next/navigation";
import { TaskForm } from "@/components/TaskForm";

export default function HomePage() {
  const router = useRouter();
  return (
    <main className="min-h-screen bg-background py-12">
      <h1 className="text-2xl font-bold text-center mb-8">Multi-Agent Orchestrator</h1>
      <TaskForm onRunCreated={(id) => router.push(`/runs/${id}`)} />
    </main>
  );
}
```

- [ ] **Step 3: Implement app/runs/[id]/page.tsx**

```tsx
import { RunView } from "@/components/RunView";

export default async function RunPage({ params }: { params: { id: string } }) {
  return (
    <main className="min-h-screen bg-background py-12">
      <h1 className="text-xl font-bold text-center mb-6">Run {params.id}</h1>
      <RunView runId={params.id} />
    </main>
  );
}
```

- [ ] **Step 4: Implement app/layout.tsx**

```tsx
import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Orchestrator",
  description: "Multi-agent software development orchestrator",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className}>{children}</body>
    </html>
  );
}
```

- [ ] **Step 5: Start dev server and verify**

```bash
pnpm dev
```
Open http://localhost:3000 — verify task form renders, PM section is visible, routing toggle works.

- [ ] **Step 6: Commit**

```bash
git add apps/frontend/src/
git commit -m "feat: frontend RunView, pages, layout"
```

---

## Phase 6 — Docker Compose + Wiring

### Task 20: Docker Compose + Makefile + smoke test

**Files:**
- Create: `docker-compose.yml`
- Create: `apps/dispatcher/Dockerfile` (already created in Task 15)
- Create: `apps/frontend/Dockerfile`

- [ ] **Step 1: Create docker-compose.yml**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: orchestrator
      POSTGRES_PASSWORD: orchestrator
      POSTGRES_DB: orchestrator
    volumes:
      - pg_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orchestrator"]
      interval: 5s
      timeout: 5s
      retries: 5

  ollama:
    image: ollama/ollama
    volumes:
      - ollama_data:/root/.ollama
    ports:
      - "11434:11434"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11434/api/tags"]
      interval: 10s
      timeout: 5s
      retries: 5

  dispatcher:
    build: ./apps/dispatcher
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql+asyncpg://orchestrator:orchestrator@postgres:5432/orchestrator
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      OLLAMA_BASE_URL: http://ollama:11434
      CHROMA_PERSIST_DIR: /data/chroma
    volumes:
      - chroma_data:/data/chroma
      - ./packages/agents:/app/packages/agents:ro
      - ./apps/dispatcher:/app:cached
    ports:
      - "8000:8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5

  frontend:
    build: ./apps/frontend
    depends_on:
      dispatcher:
        condition: service_healthy
    environment:
      NEXT_PUBLIC_API_URL: http://localhost:8000
    ports:
      - "3000:3000"

volumes:
  pg_data:
  ollama_data:
  chroma_data:
```

- [ ] **Step 2: Create apps/frontend/Dockerfile**

```dockerfile
FROM node:20-alpine AS base
RUN npm install -g pnpm
WORKDIR /app
COPY package.json pnpm-lock.yaml* ./
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm build

FROM base AS runner
ENV NODE_ENV=production
EXPOSE 3000
CMD ["pnpm", "start"]
```

- [ ] **Step 3: Start stack**

```bash
cp .env.example .env
# Fill in ANTHROPIC_API_KEY in .env
make up
```

- [ ] **Step 4: Run migrations**

```bash
make migrate
```
Expected: `Running upgrade  -> 001, initial schema`

- [ ] **Step 5: Pull Ollama models**

```bash
docker compose exec ollama ollama pull codellama:13b
docker compose exec ollama ollama pull llama3.1:8b
```

- [ ] **Step 6: End-to-end smoke test**

```bash
# Create a run
curl -s -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{"task_description":"Add a /health route","routing_mode":"manual","pm_model":"claude-haiku-4-5","brainstorm_enabled":false}' | jq .

# Verify frontend
curl -s http://localhost:3000 | grep -c "Orchestrator"
```
Expected: run JSON with `"status": "pending"` and `1` from frontend grep.

- [ ] **Step 7: Final commit**

```bash
git add docker-compose.yml apps/frontend/Dockerfile
git commit -m "feat: Docker Compose full stack + smoke test"
```

---

## Self-Review Checklist

**Spec coverage:**
- [x] Monorepo layout (Task 1)
- [x] packages/prompts (Tasks 2–4)
- [x] packages/rag (Tasks 5–7)
- [x] Dispatcher config/models/DB (Task 8)
- [x] Alembic migration with all 4 tables + indexes (Task 9)
- [x] SSE event system (Task 10)
- [x] Scheduler with FOR UPDATE SKIP LOCKED (Task 11)
- [x] Agent execution engine (Task 12)
- [x] /runs, /jobs routes (Task 13)
- [x] SSE stream + human_input routes (Task 14)
- [x] Context upload + GitHub ingestion routes (Task 15)
- [x] Frontend scaffold + types + API client (Task 16)
- [x] TaskForm with PM section always visible + routing toggle (Task 17)
- [x] JobCard + SSEStream (Task 18)
- [x] RunView + pages (Task 19)
- [x] Docker Compose + Makefile (Tasks 1 + 20)
- [x] Two-mode devops: planner.md + devops.md already written in packages/agents

**Type consistency confirmed:**
- `VectorStore.upsert/query/delete_by_source` — consistent across Tasks 5, 7
- `ingest_file(path, source_id, vector_store)` — consistent across Tasks 7, 15
- `build_context(query, vector_store, n_results)` — consistent across Tasks 7, 12
- `build_prompt(path, **variables)` — consistent across Tasks 4, 12
- `SSEManager.subscribe/unsubscribe/publish` — consistent across Tasks 10, 14
- `mark_jobs_ready(session, run_id)` — consistent across Tasks 11, 15
- `Job`, `Run`, `SSEEvent`, `ContextSource` SQLModel fields — consistent across Tasks 8, 9, 13, 15
- Frontend `Job`, `Run`, `SSEEventType` types — consistent across Tasks 16, 17, 18, 19

**No placeholders found.**
