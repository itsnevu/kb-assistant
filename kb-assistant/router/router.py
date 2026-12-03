"""OpenRouter model router: sticky model, fallback chain, cooldown persisten, tool routing.

Konfigurasi di models.json, state cooldown di state.json (keduanya bisa diganti lewat argumen/env:
ROUTER_MODELS, ROUTER_STATE). Tidak memakai framework agent; hanya `requests`.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import requests

HERE = Path(__file__).resolve().parent
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
MAX_ATTEMPTS = 5
BACKOFF_BASE = 1.0
REQUEST_TIMEOUT = 60
RETRY_STATUSES = {429, 500, 502, 503, 504}
STATE_TTL = 24 * 3600  # entri cooldown/riwayat lebih tua dari ini dibuang

log = logging.getLogger("router")


def _json_log(**fields: Any) -> None:
    fields = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **fields}
    log.info(json.dumps(fields, ensure_ascii=False))


def _atomic_write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def estimate_tokens(payload: dict) -> int:
    """Estimasi kasar: ~3.5 karakter per token untuk messages+tools, ditambah max_tokens yang diminta."""
    text = json.dumps({"m": payload.get("messages", []), "t": payload.get("tools", [])}, ensure_ascii=False)
    return int(len(text) / 3.5) + int(payload.get("max_tokens") or 0)


@dataclass
class Failure:
    model: str
    attempt: int
    error_type: str
    status_code: int | None = None
    detail: str = ""

    def __str__(self) -> str:
        code = f" HTTP {self.status_code}" if self.status_code else ""
        return f"#{self.attempt} {self.model}:{code} {self.error_type} {self.detail}".rstrip()


class RouterError(RuntimeError):
    """Semua percobaan gagal. `failures` berisi tiap kegagalan secara berurutan."""

    def __init__(self, message: str, failures: list[Failure] | None = None):
        self.failures = failures or []
        lines = [message] + [f"  - {f}" for f in self.failures]
        super().__init__("\n".join(lines))


class _AttemptFailed(Exception):
    def __init__(self, failure: Failure, cooldown_key: str | None):
        self.failure, self.cooldown_key = failure, cooldown_key


@dataclass
class Router:
    models_path: Path = field(default_factory=lambda: Path(os.environ.get("ROUTER_MODELS") or HERE / "models.json"))
    state_path: Path = field(default_factory=lambda: Path(os.environ.get("ROUTER_STATE") or HERE / "state.json"))
    api_key: str | None = None
    post: Callable[..., Any] = requests.post          # diganti di tes (mock HTTP)
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.time
    max_attempts: int = MAX_ATTEMPTS

    def __post_init__(self) -> None:
        self.models_path, self.state_path = Path(self.models_path), Path(self.state_path)
        self.config = json.loads(self.models_path.read_text(encoding="utf-8"))
        self.state = self._load_state()

    # ---------- state ----------
    def _load_state(self) -> dict:
        try:
            st = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            st = {}
        st.setdefault("active", None)
        st.setdefault("cooldowns", {})
        now = self.clock()
        # TTL cleanup: buang cooldown yang sudah lewat (dan yang terlalu tua)
        st["cooldowns"] = {m: c for m, c in st["cooldowns"].items()
                           if c.get("until", 0) > now and now - c.get("since", now) < STATE_TTL}
        return st

    def _save_state(self) -> None:
        _atomic_write(self.state_path, self.state)

    def _save_config(self) -> None:
        _atomic_write(self.models_path, self.config)

    def is_healthy(self, model_id: str) -> bool:
        c = self.state["cooldowns"].get(model_id)
        return not c or c["until"] <= self.clock()

    def cooldown(self, model_id: str, key: str, reason: str = "") -> None:
        secs = float(self.config.get("cooldown_seconds", {}).get(key, 30))
        now = self.clock()
        self.state["cooldowns"][model_id] = {"until": now + secs, "since": now, "reason": reason or key}
        if self.state.get("active") == model_id:
            self.state["active"] = None

    # ---------- urutan model ----------
    def _ordered(self, chain_name: str, payload: dict, need_tools: bool) -> list[dict]:
        """Model sehat yang muat konteksnya; model sticky (active) di depan."""
        tokens = estimate_tokens(payload)
        out = []
        for m in self.config.get(chain_name, []):
            if not self.is_healthy(m["id"]):
                continue
            if tokens > int(m.get("max_ctx", 0)):
                _json_log(model=m["id"], event="skip_ctx", est_tokens=tokens, max_ctx=m.get("max_ctx"))
                continue
            if need_tools and not self.supports_tools(m):
                continue
            out.append(m)
        active = self.state.get("active")
        if chain_name == "chain" and active:
            out.sort(key=lambda m: m["id"] != active)  # sort stabil: sisanya tetap urutan config
        return out

    @staticmethod
    def supports_tools(m: dict) -> bool:
        # Default konservatif: model chat dianggap TIDAK mendukung tool kecuali "tools": true di models.json.
        return m.get("role") == "tool_only" or bool(m.get("tools", False))

    # ---------- HTTP ----------
    def _key(self) -> str:
        key = self.api_key or os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not key:
            raise RouterError("OPENROUTER_API_KEY belum diset.")
        return key

    def _attempt(self, model_id: str, payload: dict, attempt: int) -> dict:
        body = {**copy.deepcopy(payload), "model": model_id}
        headers = {"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"}
        t0 = time.perf_counter()
        status, err = None, None
        try:
            try:
                r = self.post(ENDPOINT, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
            except requests.Timeout:
                err = "timeout"
                raise _AttemptFailed(Failure(model_id, attempt, "timeout"), "timeout")
            except requests.RequestException as e:
                err = "network"
                raise _AttemptFailed(Failure(model_id, attempt, "network", detail=type(e).__name__), "5xx")
            status = r.status_code
            if status in (401, 403):
                err = "auth"
                raise RouterError(f"Autentikasi OpenRouter ditolak (HTTP {status}). Periksa OPENROUTER_API_KEY.")
            if status == 402:
                err = "quota"
                raise _AttemptFailed(Failure(model_id, attempt, "quota", status), "402")
            if status in RETRY_STATUSES:
                err = "rate_limit" if status == 429 else "server"
                raise _AttemptFailed(Failure(model_id, attempt, err, status), "429" if status == 429 else "5xx")
            if status >= 400:
                err = "http_error"
                raise _AttemptFailed(Failure(model_id, attempt, err, status, _err_msg(r)), "5xx")
            try:
                data = r.json()
            except ValueError:
                data = None
            if not data:
                err = "empty_body"
                raise _AttemptFailed(Failure(model_id, attempt, err, status), "5xx")
            if "error" in data:  # OpenRouter kadang membalas 200 berisi error dari upstream
                code = _int(data["error"].get("code"))
                err = "upstream_error"
                key = "429" if code == 429 else "402" if code == 402 else "5xx"
                raise _AttemptFailed(Failure(model_id, attempt, err, code or status, str(data["error"].get("message", ""))[:200]), key)
            msg = ((data.get("choices") or [{}])[0] or {}).get("message") or {}
            if not msg.get("tool_calls") and not (msg.get("content") or "").strip():
                err = "empty_content"
                raise _AttemptFailed(Failure(model_id, attempt, err, status), "5xx")
            return data
        finally:
            _json_log(model=model_id, attempt=attempt, status_code=status,
                      latency_ms=round((time.perf_counter() - t0) * 1000), error_type=err)

    def _backoff(self, n: int) -> None:
        """n = jumlah kegagalan sejauh ini → 1s, 2s, 4s, 8s, 16s (+ jitter hingga 30%)."""
        base = BACKOFF_BASE * (2 ** (n - 1))
        self.sleep(base + random.uniform(0, base * 0.3))

    def _run_chain(self, chain_name: str, payload: dict, need_tools: bool, failures: list[Failure]) -> dict:
        tried: set[str] = set()
        while len(failures) < self.max_attempts:
            candidates = [m for m in self._ordered(chain_name, payload, need_tools) if m["id"] not in tried]
            if not candidates:
                break
            m = candidates[0]
            tried.add(m["id"])
            if failures:
                self._backoff(len(failures))
            try:
                data = self._attempt(m["id"], payload, len(failures) + 1)
            except _AttemptFailed as e:
                failures.append(e.failure)
                if e.cooldown_key == "402":
                    for mm in self.config.get("chain", []) + self.config.get("tool_only_chain", []):
                        if mm["id"].endswith(":free") or mm["id"] == "openrouter/free":
                            self.cooldown(mm["id"], "402", "quota")
                else:
                    self.cooldown(m["id"], e.cooldown_key or "5xx", e.failure.error_type)
                self._save_state()
                continue
            if chain_name == "chain":
                self.state["active"] = m["id"]
                self._save_state()
            data["_router"] = {"model": m["id"], "attempts": len(failures) + 1}
            return data
        if len(failures) >= self.max_attempts:
            raise RouterError(f"Gagal setelah {len(failures)} percobaan.", failures)
        raise RouterError(f"Tidak ada model sehat di '{chain_name}' (semua cooldown / konteks tidak cukup).", failures)

    # ---------- API publik ----------
    def chat(self, payload: dict, tool_handlers: dict[str, Callable[..., Any]] | None = None) -> dict:
        """Kirim payload chat/completions. Payload asli tidak diubah dan diulang persis di model berikutnya.

        Jika payload berisi `tools` dan tidak ada model chat yang mendukung tool, request dialihkan ke
        tool_only_chain; tool call yang dihasilkan dieksekusi via `tool_handlers`, lalu hasilnya
        dikirim ke model chat (tanpa `tools`) untuk diringkas.
        """
        payload = copy.deepcopy(payload)  # simpan utuh
        failures: list[Failure] = []
        if not payload.get("tools"):
            return self._run_chain("chain", payload, False, failures)

        if self._ordered("chain", payload, True):
            return self._run_chain("chain", payload, True, failures)

        data = self._run_chain("tool_only_chain", payload, True, failures)
        msg = data["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        if not calls:
            return data
        if not tool_handlers:
            return data  # pemanggil mengeksekusi sendiri
        followup = {k: v for k, v in payload.items() if k not in ("tools", "tool_choice")}
        followup["messages"] = list(payload["messages"]) + [
            {"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls}]
        for c in calls:
            fn = c.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
                handler = tool_handlers[fn.get("name")]
                result = handler(**args)
            except Exception as e:  # hasil error tetap dikirim ke model untuk dijelaskan
                result = {"error": f"{type(e).__name__}: {e}"}
            followup["messages"].append({"role": "tool", "tool_call_id": c.get("id"),
                                         "content": result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)})
        # Ringkasan pakai sisa jatah percobaan yang sama
        return self._run_chain("chain", followup, False, failures)

    # ---------- operasi CLI ----------
    def status(self) -> list[dict]:
        now = self.clock()
        rows = []
        for name in ("chain", "tool_only_chain"):
            for m in self.config.get(name, []):
                c = self.state["cooldowns"].get(m["id"])
                left = max(0, round(c["until"] - now)) if c else 0
                rows.append({"chain": name, "id": m["id"], "max_ctx": m.get("max_ctx"),
                             "active": m["id"] == self.state.get("active"),
                             "status": f"cooldown {left}s ({c.get('reason')})" if left else "healthy"})
        return rows

    def _find(self, model_id: str) -> tuple[str, int]:
        for name in ("chain", "tool_only_chain"):
            for i, m in enumerate(self.config.get(name, [])):
                if m["id"] == model_id:
                    return name, i
        raise KeyError(f"Model tidak ada di models.json: {model_id}")

    def reset(self, model_id: str | None = None) -> None:
        if model_id in (None, "all"):
            self.state["cooldowns"] = {}
        else:
            self._find(model_id)
            self.state["cooldowns"].pop(model_id, None)
        self._save_state()

    def promote(self, model_id: str) -> None:
        """Pindah ke urutan teratas chain-nya, hapus cooldown, jadikan model aktif."""
        name, i = self._find(model_id)
        chain = self.config[name]
        chain.insert(0, chain.pop(i))
        self._save_config()
        self.state["cooldowns"].pop(model_id, None)
        if name == "chain":
            self.state["active"] = model_id
        self._save_state()

    def demote(self, model_id: str) -> None:
        """Pindah ke bawah chain-nya (tetap di atas model last_resort)."""
        name, i = self._find(model_id)
        chain = self.config[name]
        m = chain.pop(i)
        pos = next((j for j, x in enumerate(chain) if x.get("last_resort")), len(chain))
        chain.insert(pos, m)
        self._save_config()
        if self.state.get("active") == model_id:
            self.state["active"] = None
        self._save_state()


def _int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _err_msg(r: Any) -> str:
    try:
        return str(r.json().get("error", {}).get("message", ""))[:200]
    except Exception:
        return ""
