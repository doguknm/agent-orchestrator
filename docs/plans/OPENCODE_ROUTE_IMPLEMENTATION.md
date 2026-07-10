# Implementation Plan: OpenCode-Style Provider Architecture & Brainstorm Chat

This document outlines the phased implementation plan to refactor the model provider architecture to be more robust and extensible (like OpenCode's), and to correctly implement the multi-turn brainstorm chat flow with the Project Manager agent.

**Final Decision on Brainstorm Flow:** The user's "Plan" action will trigger one final `project_manager` job with `finalize: true` in its context. This ensures the PM synthesizes the entire conversation into a structured `brief` for the planner, providing a clean, predictable input.

---

## Roadmap

### Phase 0 — Brainstorm Chat Flow

**Goal:** Implement a multi-turn, chat-style conversation between the user and the Project Manager agent, culminating in a final "Plan" action that generates a structured brief for the Planner.

**Key Changes:**
1.  **Backend Model:** Add `brainstorm_history: JSONB` to the `Run` model in `models.py` and a new `awaiting_human_input` status.
2.  **Backend Routes:**
    *   `POST /runs`: If `brainstorm_enabled`, create a `project_manager` job instead of a `planner` job.
    *   `POST /runs/{id}/human_input`: A new endpoint to handle intermediate "Send" messages from the user during the chat. It appends the message to history and spawns a new PM job to continue the conversation.
    *   `POST /runs/{id}/plan`: A new endpoint for the final "Plan" action. It triggers a final PM job with a `finalize: true` flag.
3.  **Backend Dispatcher:**
    *   Modify `execute_job` to handle `project_manager` outputs.
    *   If output is `human_input_request`: update run status to `awaiting_human_input`, append the PM's question to `brainstorm_history`, and publish an SSE event to pause execution.
    *   If output is `brief`: spawn the `planner` job, feeding it the structured brief and the full conversation history as context.
4.  **Agent Prompt:** Update `project-manager.md` to understand the `finalize: true` flag and guarantee a `brief` output.
5.  **Alembic Migration:** Create a new migration to add the `brainstorm_history` column to the `runs` table.
6.  **Frontend:**
    *   Create a new `BrainstormChat.tsx` component to render the chat interface, including chat bubbles and "Send" / "Plan" buttons.
    *   Update `RunView.tsx` to mount the chat component when the run status is `awaiting_human_input`.
    *   Update `api.ts` and `types.ts` with the new endpoints, statuses, and data structures.

---

### Phase 1 — Provider Package (`packages/providers/`)

**Goal:** Decouple provider logic from the dispatcher by creating a dedicated, OpenCode-style provider registry package.

**Key Changes:**
1.  **New Package:** Create `packages/providers/` with a `pyproject.toml` and necessary dependencies (`anthropic`, `openai`, `google-generativeai`, `ollama`).
2.  **Core Abstractions (`base.py`):**
    *   `ModelInfo`: A dataclass for rich model metadata (context limits, cost tier, `supports_brainstorm` flag, etc.).
    *   `ProviderInfo`: A dataclass for provider metadata (ID, name, configured status, list of `ModelInfo`s).
    *   `Provider` (Protocol): A standard interface with a `.stream()` method that all provider implementations will adhere to.
    *   `ProviderRegistry`: A class to manage the registration and retrieval of provider implementations.
3.  **Provider Implementations:** Create `openai_provider.py`, `anthropic_provider.py`, etc. Each class will encapsulate the logic from the old `_call_*` functions and expose its capabilities via the `Provider` protocol.
4.  **Dispatcher Refactoring:** Replace the `pick_llm_client()` switch statement and the four `_call_*` functions in `dispatcher.py` with clean calls to the `ProviderRegistry`.
5.  **Initialization:** The `ProviderRegistry` will be built and attached to the FastAPI app state during the `lifespan` startup event in `main.py`.

---

### Phase 2 — Provider Availability Endpoint (`GET /providers`)

**Goal:** Expose the configured state and model capabilities to the frontend.

**Key Changes:**
1.  **New Route:** Create a new router in `apps/dispatcher/app/routes/providers.py`.
2.  **`GET /providers` Endpoint:** This endpoint will use the `ProviderRegistry` to return a list of all `ProviderInfo` objects, including their configuration status and detailed `ModelInfo` for each of their models.

---

### Phase 3 — Frontend Provider-Aware Dropdowns

**Goal:** Make the UI smarter by using the data from the `GET /providers` endpoint.

**Key Changes:**
1.  **`useProviders()` Hook:** A new React hook to fetch and cache the provider data.
2.  **UI Enhancements:**
    *   In `TaskForm.tsx` and `PlannerReview.tsx`, disable provider groups and models in dropdowns if they are marked as `configured: false`.
    *   In `TaskForm.tsx`, show an inline warning if the user selects a PM model where `supports_brainstorm: false` while `brainstorm_enabled` is true.
    *   In `PlannerReview.tsx`, display model metadata (like context window size or cost tier) next to the model selector to help users make informed decisions.

---

### Phase 4 — Manual Mode: Provider-First Two-Level Selector

**Goal:** Improve the UX for manual model selection to be more intuitive and aligned with a provider-centric mental model.

**Key Changes:**
1.  **`TaskForm.tsx` Refactoring:** Replace the single, long per-agent model dropdown with a two-level selection system:
    *   First dropdown: "Provider" (e.g., OpenAI, Gemini).
    *   Second dropdown: "Model" (e.g., gpt-4o, gpt-4o-mini).
    *   Changing the provider will filter the available models in the second dropdown.

---

### Phase 5 — Cross-Provider Fallback

**Goal:** Increase the system's resilience to individual provider failures.

**Key Changes:**
1.  **`dispatcher.py` Enhancement:**
    *   Define a `FALLBACK_CHAIN` dictionary (e.g., `{"openai": ["gemini", "anthropic"]}`).
    *   Modify the `_call_with_fallback` logic. If a model call fails and its same-provider fallback also fails, the system will attempt to use the next provider in the chain, selecting the appropriate model tier for the given role from the new provider.
2.  **New SSE Event:** Create a `job_provider_fallback` event to notify the frontend when a fallback has occurred, so the user is aware of the change.

