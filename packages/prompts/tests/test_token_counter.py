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
    assert len(result) > 0  # must not return empty string

def test_truncate_short_text_unchanged():
    text = "short text"
    assert truncate_to_tokens(text, max_tokens=100) == text

def test_truncate_raises_on_zero_max_tokens():
    with pytest.raises(ValueError, match="max_tokens must be positive"):
        truncate_to_tokens("any text", max_tokens=0)
