"""Abstraksi multi-provider LLM (semua lewat API OpenAI-compatible /chat/completions)."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Iterator

import requests

TIMEOUT = 45
RETRIES = 2


class ProviderError(Exception):
    """Pesan sudah dalam bahasa Indonesia dan bisa ditindaklanjuti."""

    def __init__(self, message: str, kind: str = "other"):
        super().__init__(message)
        self.kind = kind


@dataclass
class Provider:
    key: str
    name: str
    base_url: str
    env_key: str
    models: list[str] = field(default_factory=list)
    needs_key: bool = True
    signup: str = ""

    def api_key(self, cfg: dict | None = None) -> str:
        env = os.environ.get(self.env_key, "").strip() if self.env_key else ""
        if env:
            return env
        return ((cfg or {}).get("api_keys") or {}).get(self.key, "").strip()

    def resolved_base(self, cfg: dict | None = None) -> str:
        if self.key == "custom":
            return ((cfg or {}).get("custom_base_url") or os.environ.get("CUSTOM_BASE_URL") or "").rstrip("/")
        if self.key == "ollama":
            return (os.environ.get("OLLAMA_BASE_URL") or self.base_url).rstrip("/")
        return self.base_url.rstrip("/")

    def is_configured(self, cfg: dict | None = None) -> bool:
        if not self.resolved_base(cfg):
            return False
        return bool(self.api_key(cfg)) or not self.needs_key

    def complete(self, messages: list[dict], cfg: dict | None = None, model: str | None = None,
                 temperature: float = 0.2, stream: bool = True, max_tokens: int = 900) -> Iterator[str]:
        """Generator token. stream=False menghasilkan satu potongan berisi jawaban penuh."""
        base = self.resolved_base(cfg)
        if not base:
            raise ProviderError("Base URL provider kosong. Isi di Settings (provider Custom).", "config")
        key = self.api_key(cfg)
        if self.needs_key and not key:
            raise ProviderError(f"API key {self.name} belum diisi. Tambahkan di Settings atau env {self.env_key}.", "auth")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        if self.key == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/kb-assistant"
            headers["X-Title"] = "KB Assistant"
        body = {"model": model or (self.models[0] if self.models else ""), "messages": messages,
                "temperature": temperature, "stream": stream, "max_tokens": max_tokens}
        resp = _post_with_retry(f"{base}/chat/completions", headers, body, stream, self.name)
        if not stream:
            try:
                data = resp.json()
                yield data["choices"][0]["message"]["content"] or ""
            except (ValueError, KeyError, IndexError) as e:
                raise ProviderError(f"Respons {self.name} tidak sesuai format OpenAI.", "format") from e
            return
        got_any = False
        # SSE sering dikirim tanpa charset → requests menebak ISO-8859-1 dan teks rusak ("berturutâ€‘turut").
        # API OpenAI-compatible selalu UTF-8, jadi paksa UTF-8.
        # Baca per baris langsung dari stream agar token tampil segera (juga tanpa Content-Length/chunked).
        resp.raw.decode_content = True
        try:
            for raw_line in resp.raw:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                if chunk.get("error"):
                    raise ProviderError(_map_message(str(chunk["error"]), self.name), "upstream")
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") or {}).get("content") if choices else None
                if delta:
                    got_any = True
                    yield delta
        except requests.RequestException as e:
            raise ProviderError(f"Koneksi ke {self.name} terputus saat streaming. Coba lagi.", "network") from e
        finally:
            resp.close()
        if not got_any:
            raise ProviderError(f"{self.name} tidak mengirim jawaban (respons kosong). Coba model lain.", "empty")


PROVIDERS: dict[str, Provider] = {
    "groq": Provider("groq", "Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY",
                     ["llama-3.1-8b-instant", "llama-3.3-70b-versatile", "openai/gpt-oss-20b", "gemma2-9b-it"],
                     signup="https://console.groq.com/keys"),
    "gemini": Provider("gemini", "Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY",
                       ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.0-flash-lite"],
                       signup="https://aistudio.google.com/apikey"),
    "openrouter": Provider("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                           ["openrouter/free", "google/gemma-4-26b-a4b-it:free", "nvidia/nemotron-3.5-lightning:free"],
                           signup="https://openrouter.ai/keys"),
    "cerebras": Provider("cerebras", "Cerebras", "https://api.cerebras.ai/v1", "CEREBRAS_API_KEY",
                         ["llama3.1-8b", "llama-3.3-70b"], signup="https://cloud.cerebras.ai"),
    "ollama": Provider("ollama", "Ollama (lokal)", "http://localhost:11434/v1", "", ["llama3.2", "qwen2.5", "gemma2"],
                       needs_key=False, signup="https://ollama.com/download"),
    "custom": Provider("custom", "Custom (OpenAI-compatible)", "", "CUSTOM_API_KEY", [], needs_key=False),
}


def get(key: str) -> Provider:
    return PROVIDERS.get(key) or PROVIDERS["groq"]


def _map_status(status: int, text: str, name: str) -> ProviderError:
    low = text.lower()
    if status in (401, 403) or any(k in low for k in ("invalid api key", "api key not valid", "valid api key", "api_key_invalid")):
        return ProviderError(f"API key {name} salah atau tidak punya akses. Periksa kembali key di Settings.", "auth")
    if status == 429 or "quota" in low or "rate limit" in low:
        return ProviderError(f"Kuota/limit {name} habis. Tunggu beberapa menit atau ganti provider/model. Sementara memakai mode ekstraktif.", "quota")
    if status == 404 or "model" in low and "not" in low and "found" in low:
        return ProviderError(f"Model tidak ditemukan di {name}. Pilih model lain di Settings.", "model")
    if status == 400:
        return ProviderError(f"Permintaan ditolak {name} (HTTP 400): {_short(text)}", "request")
    if status >= 500:
        return ProviderError(f"Server {name} sedang bermasalah (HTTP {status}). Coba lagi nanti.", "server")
    return ProviderError(f"{name} membalas HTTP {status}: {_short(text)}", "other")


def _map_message(text: str, name: str) -> str:
    low = text.lower()
    if "rate" in low or "quota" in low:
        return _map_status(429, text, name).args[0]
    return f"{name} mengirim error: {_short(text)}"


def _short(text: str) -> str:
    try:
        j = json.loads(text)
        if isinstance(j, list) and j:
            j = j[0]
        msg = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else j.get("error") or j.get("message")
        text = str(msg or text)
    except (ValueError, AttributeError):
        text = str(text)  # bukan JSON: pakai teks mentah
    return text.strip().replace("\n", " ")[:160]


def _post_with_retry(url: str, headers: dict, body: dict, stream: bool, name: str) -> requests.Response:
    last: ProviderError | None = None
    for attempt in range(RETRIES + 1):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=TIMEOUT, stream=stream)
        except requests.Timeout:
            last = ProviderError(f"{name} tidak merespons dalam {TIMEOUT} detik (timeout). Coba lagi atau pilih model lebih kecil.", "timeout")
        except requests.ConnectionError:
            last = ProviderError(f"Tidak bisa terhubung ke {name}. Periksa koneksi internet / alamat server.", "network")
        else:
            if r.status_code < 400:
                return r
            last = _map_status(r.status_code, r.text, name)
            r.close()
            if last.kind not in ("quota", "server"):
                raise last  # error permanen: jangan diulang
        if attempt < RETRIES:
            time.sleep(0.8 * (2 ** attempt))  # backoff 0.8s, 1.6s
    raise last  # type: ignore[misc]


def test_connection(provider_key: str, model: str, cfg: dict) -> dict:
    """Uji nyata: kirim prompt kecil dan ukur latensi."""
    p = get(provider_key)
    t0 = time.perf_counter()
    try:
        out = "".join(p.complete([{"role": "user", "content": "Balas hanya dengan kata: OK"}], cfg=cfg, model=model,
                                 temperature=0, stream=False, max_tokens=5))
        return {"ok": True, "message": f"Terhubung ke {p.name}.",
                "latency_ms": int((time.perf_counter() - t0) * 1000)}
    except ProviderError as e:
        return {"ok": False, "message": str(e), "kind": e.kind, "latency_ms": int((time.perf_counter() - t0) * 1000)}
