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
