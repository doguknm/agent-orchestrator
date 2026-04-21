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
