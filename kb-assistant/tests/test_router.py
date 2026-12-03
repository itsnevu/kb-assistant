import json
import shutil
from pathlib import Path

import pytest
import requests

from router import Router, RouterError

SRC = Path(__file__).resolve().parent.parent / "router" / "models.json"
CHAIN = [m["id"] for m in json.loads(SRC.read_text(encoding="utf-8"))["chain"]]
TOOL_MODEL = "scaledown/toolcall:free"


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError("no body")
        return self._body


def ok(content="halo", tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return Resp(200, {"choices": [{"message": msg}]})


class FakeHTTP:
    """Mock HTTP: script[model] = daftar respons (atau exception) berurutan."""

    def __init__(self, script):
        self.script, self.calls = script, []

    def __call__(self, url, headers=None, json=None, timeout=None):
        self.calls.append(json)
        queue = self.script.get(json["model"], [ok()])
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def make_router(tmp_path):
    def _make(script, **kw):
        models = tmp_path / "models.json"
        shutil.copy(SRC, models)
        http = FakeHTTP(script)
        r = Router(models_path=models, state_path=tmp_path / "state.json", api_key="test",
                   post=http, sleep=lambda s: None, **kw)
        return r, http
    return _make


PAYLOAD = {"messages": [{"role": "user", "content": "apa itu SOP cuti?"}], "temperature": 0.2}


def test_429_on_first_model_moves_to_second(make_router, tmp_path):
    r, http = make_router({CHAIN[0]: [Resp(429)]})
    data = r.chat(PAYLOAD)
    assert [c["model"] for c in http.calls] == CHAIN[:2]
    assert data["_router"] == {"model": CHAIN[1], "attempts": 2}
    # payload diulang persis (selain model)
    a, b = ({k: v for k, v in c.items() if k != "model"} for c in http.calls)
    assert a == b == PAYLOAD
    # cooldown dan sticky tersimpan ke state.json
    st = json.loads((tmp_path / "state.json").read_text())
    assert CHAIN[0] in st["cooldowns"] and st["active"] == CHAIN[1]
    # request berikutnya tetap di model 2 (sticky), tidak mencoba model 1 lagi
    http.calls.clear()
    r.chat(PAYLOAD)
    assert [c["model"] for c in http.calls] == [CHAIN[1]]


def test_all_models_on_cooldown_raises_combined_error(make_router):
    r, http = make_router({})
    for m in CHAIN:
        r.cooldown(m, "429")
    with pytest.raises(RouterError, match="Tidak ada model sehat"):
        r.chat(PAYLOAD)
    assert http.calls == []


def test_max_five_attempts_combined_error(make_router):
    r, http = make_router({m: [Resp(503)] for m in CHAIN})
    with pytest.raises(RouterError) as ei:
        r.chat(PAYLOAD)
    assert len(http.calls) == 5 and len(ei.value.failures) == 5
    assert all(f.status_code == 503 for f in ei.value.failures)
    assert "Gagal setelah 5 percobaan" in str(ei.value)


def test_402_cools_down_all_free_models(make_router):
    r, http = make_router({CHAIN[0]: [Resp(402)]})
    with pytest.raises(RouterError):
        r.chat(PAYLOAD)
    assert len(http.calls) == 1
    assert all(not r.is_healthy(m) for m in CHAIN + [TOOL_MODEL])


def test_model_without_tool_support_is_skipped(make_router):
    tool_call = [{"id": "c1", "type": "function", "function": {"name": "cari", "arguments": '{"q": "cuti"}'}}]
    r, http = make_router({TOOL_MODEL: [ok(None, tool_call)], CHAIN[0]: [ok("Cuti 12 hari.")]})
    payload = {**PAYLOAD, "tools": [{"type": "function", "function": {"name": "cari", "parameters": {}}}]}
    data = r.chat(payload, tool_handlers={"cari": lambda q: {"hasil": f"SOP {q}: 12 hari"}})
    models = [c["model"] for c in http.calls]
    assert models == [TOOL_MODEL, CHAIN[0]]          # chat model tanpa tool di-skip
    assert "tools" in http.calls[0] and "tools" not in http.calls[1]
    assert http.calls[1]["messages"][-1] == {"role": "tool", "tool_call_id": "c1",
                                             "content": '{"hasil": "SOP cuti: 12 hari"}'}
    assert data["choices"][0]["message"]["content"] == "Cuti 12 hari."


def test_tool_capable_chat_model_is_used_directly(make_router):
    r, http = make_router({})
    r.config["chain"][2]["tools"] = True
    r.chat({**PAYLOAD, "tools": [{"type": "function", "function": {"name": "x", "parameters": {}}}]})
    assert [c["model"] for c in http.calls] == [CHAIN[2]]


def test_empty_content_counts_as_failure(make_router):
    r, http = make_router({CHAIN[0]: [ok("   ")], CHAIN[1]: [Resp(200, None)]})
    data = r.chat(PAYLOAD)
    assert [c["model"] for c in http.calls] == CHAIN[:3]
    assert data["_router"]["model"] == CHAIN[2]
    assert not r.is_healthy(CHAIN[0]) and not r.is_healthy(CHAIN[1])


def test_timeout_and_backoff(make_router):
    sleeps = []
    r, http = make_router({CHAIN[0]: [requests.Timeout()], CHAIN[1]: [Resp(500)]})
    r.sleep = sleeps.append
    r.chat(PAYLOAD)
    assert len(sleeps) == 2 and 1 <= sleeps[0] <= 1.3 and 2 <= sleeps[1] <= 2.6
    assert r.state["cooldowns"][CHAIN[0]]["reason"] == "timeout"


def test_context_too_large_is_skipped(make_router):
    r, http = make_router({})
    big = {"messages": [{"role": "user", "content": "x" * 3_500_000}]}  # ~1M token
    r.chat(big)
    assert http.calls[0]["model"] == CHAIN[1]  # model 1 (262k) dilewati, model 2 (1.05M) cukup


def test_state_ttl_cleanup_and_cli_ops(make_router, tmp_path):
    r, _ = make_router({})
    r.cooldown(CHAIN[0], "429")
    r.state["cooldowns"][CHAIN[1]] = {"until": 0, "since": 0, "reason": "lama"}
    r._save_state()
    r2 = Router(models_path=r.models_path, state_path=r.state_path, api_key="t")
    assert CHAIN[0] in r2.state["cooldowns"] and CHAIN[1] not in r2.state["cooldowns"]
    r2.reset(CHAIN[0])
    assert r2.is_healthy(CHAIN[0])
    r2.promote(CHAIN[3])
    assert r2.config["chain"][0]["id"] == CHAIN[3] and r2.state["active"] == CHAIN[3]
    r2.demote(CHAIN[3])
    assert r2.config["chain"][-2]["id"] == CHAIN[3] and r2.config["chain"][-1]["id"] == "openrouter/free"


def test_provider_stream_decodes_utf8_without_charset(monkeypatch):
    """SSE tanpa charset harus tetap dibaca UTF-8 (bukan ISO-8859-1)."""
    import json as _json

    from core import providers

    text = "berturut‑turut — “kutip” é"
    chunks = [f"data: {_json.dumps({'choices': [{'delta': {'content': t}}]})}\n\n" for t in (text[:9], text[9:])]
    raw = ("".join(chunks) + "data: [DONE]\n\n").encode("utf-8")

    r = requests.models.Response()
    r.status_code = 200
    r.headers["Content-Type"] = "text/event-stream"  # tanpa charset
    import io
    r.raw = io.BytesIO(raw)
    monkeypatch.setattr(providers, "_post_with_retry", lambda *a, **k: r)
    out = "".join(providers.PROVIDERS["openrouter"].complete(
        [{"role": "user", "content": "x"}], cfg={"api_keys": {"openrouter": "k"}}, model="m", stream=True))
    assert out == text
