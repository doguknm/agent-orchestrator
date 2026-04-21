import pytest

@pytest.fixture
def chroma_dir(tmp_path):
    return str(tmp_path / "chroma")
