import textwrap, tempfile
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
