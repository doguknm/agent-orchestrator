# ADR 0004 — Separate `_call_*` Functions Per Provider (Not a Unified Client)

**Status:** Accepted  
**Date:** 2024

## Context

The system supports multiple LLM providers (Anthropic, OpenAI, Gemini, Ollama, DeepSeek, Ollama Cloud). Each has a different SDK, streaming API shape, and authentication mechanism. Options: build a unified abstraction layer, or keep per-provider functions that are wired together by a dispatcher.

## Decision

Implement a separate `_call_<provider>()` function for each provider. All functions are routed through `pick_llm_client()` which dispatches by model name prefix.

## Consequences

- **Isolation:** Each provider function can be modified, debugged, or replaced without touching the others.
- **No leaky abstraction:** Provider-specific quirks (streaming chunk shapes, error types, retry semantics) stay inside the function that owns them.
- **Easy to add:** Adding a new provider means adding one new function and one prefix mapping — no interface negotiation.
- **Tradeoff:** Some code is repeated across provider functions (token counting, streaming loop structure). This duplication is accepted as preferable to a premature abstraction.
