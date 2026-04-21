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
