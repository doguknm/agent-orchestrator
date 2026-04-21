import pytest
from unittest.mock import MagicMock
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
