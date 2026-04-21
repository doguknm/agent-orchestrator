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
