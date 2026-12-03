"""Uji UI jalur LLM streaming memakai server OpenAI-compatible tiruan (lokal, HTTP/1.1 chunked seperti API asli)."""
import json, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import config  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

seen = {}
TOKENS = ["Karyawan tetap ", "berhak atas ", "14 hari kerja ", "cuti tahunan ", "setelah 12 bulan ", "masa kerja [S1].\n\n",
          "Sumber: [S1] Kebijakan Cuti Karyawan 2025"]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        return None

    def _chunk(self, b: bytes) -> None:
        self.wfile.write(f"{len(b):X}\r\n".encode() + b + b"\r\n")
        self.wfile.flush()

    def do_POST(self):
        seen["req"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        for tok in TOKENS:
            self._chunk(f"data: {json.dumps({'choices': [{'delta': {'content': tok}}]})}\n\n".encode())
            time.sleep(0.4)
        self._chunk(b"data: [DONE]\n\n")
        self.wfile.write(b"0\r\n\r\n")


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
old = config.load_config()
config.update_config(provider="custom", model="mock-llm", custom_base_url=f"http://127.0.0.1:{srv.server_port}/v1")
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); p = b.new_page(viewport={"width": 1440, "height": 900})
        p.goto("http://localhost:8501/chat"); p.get_by_text("Sesi").first.wait_for(timeout=30000); time.sleep(2)
        p.get_by_role("button", name="Sesi baru").click(); time.sleep(2)
        p.get_by_test_id("stChatInputTextArea").fill("Berapa hari cuti tahunan karyawan tetap?")
        p.keyboard.press("Enter")
        lengths, t0 = [], time.time()
        for _ in range(50):
            time.sleep(0.1)
            try:
                t = p.locator('[data-testid="stChatMessage"]').last.inner_text(timeout=500)
            except Exception:
                continue
            if "Keyakinan" in t:
                break
            lengths.append((round(time.time() - t0, 1), len(t)))
        distinct = sorted({n for _, n in lengths if n > 5})
        p.locator(".kb-badge").first.wait_for(timeout=30000); time.sleep(1.5)
        final = p.locator('[data-testid="stChatMessage"]').last.inner_text()
        p.screenshot(path=str(ROOT / "docs" / "screenshots" / "02b-chat-llm.png"))
        print("panjang teks yang teramati selama streaming:", distinct)
        print("mode LLM:", "LLM" in final, "| sitasi [S1]:", "[S1]" in final, "| baris Sumber:", "Sumber:" in final)
        print("prompt sistem:", seen["req"]["messages"][0]["content"][:60].replace("\n", " "), "…")
        print("konteks berlabel [S1]:", "[S1]" in seen["req"]["messages"][-1]["content"], "| stream=", seen["req"]["stream"])
        assert len(distinct) >= 3, "teks tidak bertambah bertahap"
        assert "[S1]" in final and "Sumber:" in final and "LLM" in final
        print("PASS  UI: jawaban LLM ter-stream bertahap (", len(distinct), "tahap ), bersitasi, badge mode LLM")
        b.close()
finally:
    config.update_config(provider=old["provider"], model=old["model"], custom_base_url=old["custom_base_url"])
    srv.shutdown()
