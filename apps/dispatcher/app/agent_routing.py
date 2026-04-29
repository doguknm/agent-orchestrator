from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

RoleGroup = Literal["coding", "planning"]

COMPLEXITY_THRESHOLD = 3   # complexity > 3 → strong model
TOKEN_THRESHOLD = 4000     # estimated_tokens > 4000 → strong model

@dataclass(frozen=True)
class RoleConfig:
    default_model: str   # strong — high complexity or high tokens
    fallback_model: str  # cheap  — low complexity and low tokens
    role_group: RoleGroup

ROUTING_TABLE: dict[str, RoleConfig] = {
    "planner":            RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "project_manager":    RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "solution_designer":  RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "reviewer_backend":   RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "reviewer_frontend":  RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "devops":             RoleConfig("openai/gpt-4o",          "openai/gpt-4o-mini",      "planning"),
    "backend_developer":  RoleConfig("gemini/gemini-2.5-pro",  "gemini/gemini-2.0-flash", "coding"),
    "frontend_developer": RoleConfig("gemini/gemini-2.5-pro",  "gemini/gemini-2.0-flash", "coding"),
    "database_architect": RoleConfig("gemini/gemini-2.5-pro",  "gemini/gemini-2.0-flash", "coding"),
    "debugger":             RoleConfig("gemini/gemini-2.5-pro",   "gemini/gemini-2.0-flash", "coding"),
    "unit_tester":          RoleConfig("gemini/gemini-2.0-flash", "gemini/gemini-2.0-flash", "coding"),
    "integration_tester":   RoleConfig("gemini/gemini-2.5-pro",   "gemini/gemini-2.0-flash", "coding"),
    "context_summarizer":   RoleConfig("gemini/gemini-2.0-flash", "gemini/gemini-2.0-flash", "coding"),
    "documentation_writer": RoleConfig("openai/gpt-4o-mini",      "gemini/gemini-2.0-flash", "planning"),
}

PROVIDER_TIERS: dict[str, tuple[str, str]] = {
    "openai":       ("openai/gpt-4o",                    "openai/gpt-4o-mini"),
    "gemini":       ("gemini/gemini-2.5-pro",            "gemini/gemini-2.0-flash"),
    "anthropic":    ("claude-sonnet-4-6",                "claude-haiku-4-5"),
    "local":        ("ollama/qwen2.5:14b",               "ollama/llama3.1:8b"),
    "deepseek":     ("deepseek/deepseek-v4-pro",         "deepseek/deepseek-v4-flash"),
    "ollama-cloud": ("ollama-cloud/kimi-k2-thinking",    "ollama-cloud/qwen3-coder"),
}

PROVIDER_OVERRIDES: dict[str, dict[str, tuple[str, str]]] = {
    "deepseek": {
        "planner":           ("deepseek/deepseek-reasoner", "deepseek/deepseek-v4-flash"),
        "project_manager":   ("deepseek/deepseek-reasoner", "deepseek/deepseek-v4-flash"),
        "solution_designer": ("deepseek/deepseek-reasoner", "deepseek/deepseek-v4-flash"),
    },
    "ollama-cloud": {
        "backend_developer":  ("ollama-cloud/qwen3-coder",     "ollama-cloud/qwen3-coder"),
        "frontend_developer": ("ollama-cloud/qwen3-coder",     "ollama-cloud/qwen3-coder"),
        "database_architect": ("ollama-cloud/qwen3-coder",     "ollama-cloud/qwen3-coder"),
        "debugger":           ("ollama-cloud/qwen3-coder",     "ollama-cloud/qwen3-coder"),
        "reviewer_backend":   ("ollama-cloud/mistral-large-3", "ollama-cloud/qwen3-coder"),
        "reviewer_frontend":  ("ollama-cloud/mistral-large-3", "ollama-cloud/qwen3-coder"),
    },
}


def _normalize_role(role: str) -> str:
    return role.lower().replace("-", "_").replace(" ", "_")


def _pick_tier(
    strong: str,
    fallback: str,
    complexity: int | None,
    estimated_tokens: int | None,
    is_first_turn: bool = False,
) -> str:
    if is_first_turn:
        return strong
    high = (
        (complexity is not None and complexity > COMPLEXITY_THRESHOLD) or
        (estimated_tokens is not None and estimated_tokens > TOKEN_THRESHOLD)
    )
    if high:
        return strong
    if complexity is not None and estimated_tokens is not None:
        return fallback
    if complexity is not None and complexity <= COMPLEXITY_THRESHOLD:
        return fallback
    if estimated_tokens is not None and estimated_tokens <= TOKEN_THRESHOLD:
        return fallback
    return strong  # no signals → conservative


def resolve_model(
    role: str,
    complexity: int | None = None,
    estimated_tokens: int | None = None,
    user_override: str | None = None,
    preferred_provider: str | None = None,
    is_first_turn: bool = False,
    frontmatter_default: str | None = None,
) -> str:
    """
    Priority order:
    1. user_override      — explicit user selection (manual mode or review-panel confirm)
    2. preferred_provider — force all models from one vendor (auto_route)
    3. ROUTING_TABLE      — role-based with complexity tier (auto_route)
    4. frontmatter_default — model field from agent .md file
    5. global fallback    — openai/gpt-4o-mini
    """
    if user_override:
        return user_override
    if preferred_provider and preferred_provider in PROVIDER_TIERS:
        key = _normalize_role(role)
        overrides = PROVIDER_OVERRIDES.get(preferred_provider, {})
        if key in overrides:
            strong, fallback = overrides[key]
        else:
            strong, fallback = PROVIDER_TIERS[preferred_provider]
        return _pick_tier(strong, fallback, complexity, estimated_tokens, is_first_turn)
    key = _normalize_role(role)
    if key in ROUTING_TABLE:
        cfg = ROUTING_TABLE[key]
        return _pick_tier(cfg.default_model, cfg.fallback_model, complexity, estimated_tokens, is_first_turn)
    if frontmatter_default:
        return frontmatter_default
    return "openai/gpt-4o-mini"


def suggest_models_for_subtasks(
    subtasks: list[dict],
    preferred_provider: str | None,
) -> list[dict]:
    """
    Given a list of subtask dicts from the planner, return the same list
    with a `suggested_model` field added to each entry. Used to populate
    the auto_route review panel.
    """
    result = []
    for st in subtasks:
        suggested = resolve_model(
            role=st["role"],
            complexity=st.get("complexity"),
            estimated_tokens=st.get("estimated_tokens"),
            preferred_provider=preferred_provider,
            frontmatter_default=st.get("model"),
        )
        result.append({**st, "suggested_model": suggested})
    return result
