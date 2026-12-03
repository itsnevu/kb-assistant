import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def tmp_data(tmp_path, monkeypatch):
    """Setiap tes memakai folder data terisolasi dan tanpa API key."""
    monkeypatch.setenv("KB_DATA_DIR", str(tmp_path))
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "CEREBRAS_API_KEY", "CUSTOM_API_KEY", "CUSTOM_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    from core import index
    index._cache.update({"mtime": None, "index": None})
    yield tmp_path
