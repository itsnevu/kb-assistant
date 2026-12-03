"""Konfigurasi lokal: default aman, disimpan atomik ke data/config.json."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Baca KEY=VALUE dari .env (jika ada). Env var yang sudah diset tidak ditimpa."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


_load_dotenv(ROOT / ".env")

# Batas sistem
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_BATCH_FILES = 30
MAX_DOC_CHARS = 50_000
CHUNK_SIZE = 700
CHUNK_OVERLAP = 140
CONTEXT_BUDGET = 6000
ALLOWED_EXT = ("pdf", "docx", "txt", "md", "csv", "json")

DEFAULT_ADMIN_PASSWORD = "admin123"

DEFAULTS = {
    "provider": "groq",
    "model": "llama-3.1-8b-instant",
    "temperature": 0.2,
    "top_k": 5,
    "threshold": 0.14,
    "theme": "dark",
    "admin_hash": "",
    "api_keys": {},
    "custom_base_url": "",
    "review_months": 12,
}


def data_dir() -> Path:
    d = Path(os.environ.get("KB_DATA_DIR") or (ROOT / "data"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return data_dir() / "config.json"


def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    cfg["api_keys"] = {}
    p = config_path()
    if p.exists():
        try:
            stored = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                cfg.update({k: v for k, v in stored.items() if k in DEFAULTS})
        except (json.JSONDecodeError, OSError):
            cfg = {**cfg}  # config rusak -> tetap pakai default aman
    if not cfg.get("admin_hash"):
        cfg["admin_hash"] = hash_password(os.environ.get("KB_ADMIN_PASSWORD") or DEFAULT_ADMIN_PASSWORD)
        save_config(cfg)
    return _sanitize(cfg)


def _sanitize(cfg: dict) -> dict:
    try:
        cfg["temperature"] = min(1.5, max(0.0, float(cfg["temperature"])))
        cfg["top_k"] = min(15, max(1, int(cfg["top_k"])))
        cfg["threshold"] = min(1.0, max(0.0, float(cfg["threshold"])))
        cfg["review_months"] = min(60, max(1, int(cfg["review_months"])))
    except (TypeError, ValueError):
        for k in ("temperature", "top_k", "threshold", "review_months"):
            cfg[k] = DEFAULTS[k]
    if cfg.get("theme") not in ("dark", "light"):
        cfg["theme"] = "dark"
    if not isinstance(cfg.get("api_keys"), dict):
        cfg["api_keys"] = {}
    return cfg


def save_config(cfg: dict) -> None:
    clean = {k: cfg.get(k, DEFAULTS[k]) for k in DEFAULTS}
    atomic_write_text(config_path(), json.dumps(clean, indent=2, ensure_ascii=False))


def update_config(**changes) -> dict:
    cfg = load_config()
    cfg.update(changes)
    cfg = _sanitize(cfg)
    save_config(cfg)
    return cfg
