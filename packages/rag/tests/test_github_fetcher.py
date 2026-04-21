import subprocess
from pathlib import Path
from rag.github_fetcher import GitHubFetcher, is_large_repo

def _make_local_repo(tmp: Path) -> str:
    repo = tmp / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("# My project\nDoes stuff.")
    (repo / "app.py").write_text("def main(): pass")
    (repo / "notes.txt").write_text("ignore me")
    subprocess.run(["git", "init"], cwd=repo, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t.com", "-c", "user.name=t", "commit", "-m", "init"],
        cwd=repo, capture_output=True,
    )
    return str(repo)

def test_list_files_filters_extensions(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".py", ".md"])
    names = [Path(f).name for f in files]
    assert "app.py" in names
    assert "README.md" in names
    assert "notes.txt" not in names

def test_read_file_returns_content(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".md"])
    content = fetcher.read_file(files[0])
    assert "My project" in content

def test_is_large_repo_false_for_small(tmp_path):
    repo_path = _make_local_repo(tmp_path)
    fetcher = GitHubFetcher(clone_dir=str(tmp_path / "clones"))
    files = fetcher.list_files(repo_path, extensions=[".py", ".md", ".txt"])
    assert is_large_repo(files, threshold=70) is False

def test_is_large_repo_true_when_over_threshold(tmp_path):
    fake_files = [f"file_{i}.py" for i in range(80)]
    assert is_large_repo(fake_files, threshold=70) is True
