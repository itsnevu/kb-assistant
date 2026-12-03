import io
import json

import pytest

from core import ingest


def test_title_from_filename():
    assert ingest.title_from_filename("sop_pengadaan-barang.v2.pdf") == "Sop pengadaan barang v2"


def test_txt_md_and_encoding():
    assert ingest.extract_bytes("a.txt", "Halo dunia\r\n\r\n\r\n\r\nbaris".encode("utf-8")) == "Halo dunia\n\nbaris"
    assert "Judul" in ingest.extract_bytes("a.md", "# Judul\nisi".encode("cp1252"))


def test_csv_rows_become_sentences():
    out = ingest.extract_bytes("t.csv", "nama;plafon\nHotel;800000\nTaksi;150000\n".encode())
    assert "nama: Hotel; plafon: 800000" in out


def test_json_flatten():
    out = ingest.extract_bytes("t.json", json.dumps({"kebijakan": {"cuti": 14, "list": ["a", "b"]}}).encode())
    assert "kebijakan.cuti: 14" in out and "kebijakan.list: a" in out


def test_docx_roundtrip():
    import docx

    d = docx.Document()
    d.add_paragraph("Prosedur lembur maksimal 4 jam.")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Level", "Staf"
    buf = io.BytesIO()
    d.save(buf)
    out = ingest.extract_bytes("x.docx", buf.getvalue())
    assert "lembur maksimal 4 jam" in out and "Level | Staf" in out


def test_pdf_roundtrip():
    assert "cuti 14 hari" in ingest.extract_bytes("x.pdf", make_pdf("Kebijakan PDF cuti 14 hari"))


def test_rejections():
    with pytest.raises(ingest.IngestError, match="tidak didukung"):
        ingest.extract_bytes("x.exe", b"MZ")
    with pytest.raises(ingest.IngestError, match="5 MB"):
        ingest.extract_bytes("x.txt", b"a" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ingest.IngestError):
        ingest.extract_bytes("x.pdf", b"bukan pdf")
    with pytest.raises(ingest.IngestError):
        ingest.extract_bytes("x.txt", b"")


def test_html_cleaning():
    html = """<html><head><title>Kebijakan Parkir</title><style>.x{}</style></head><body>
    <nav>Menu Beranda</nav><main><h1>Parkir</h1><p>Parkir motor gratis.</p><script>alert(1)</script>
    <ul><li>Mobil Rp5.000</li></ul></main><footer>Hak cipta</footer></body></html>"""
    title, text = ingest.html_to_text(html)
    assert title == "Kebijakan Parkir"
    assert "Parkir motor gratis." in text and "Mobil Rp5.000" in text
    assert "alert" not in text and "Menu Beranda" not in text and "Hak cipta" not in text


def test_fetch_url_blocks_private():
    with pytest.raises(ingest.IngestError, match="privat"):
        ingest.fetch_url("http://127.0.0.1:9/")


def make_pdf(text: str) -> bytes:
    """PDF minimal satu halaman (tanpa dependensi tambahan)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n".encode() + b"%%" + b"EOF"
    return out


def test_fetch_url_blocks_redirect_to_private(monkeypatch):
    """SSRF: URL 'publik' yang me-redirect ke alamat internal harus ditolak di lompatan kedua."""
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            return None

        def do_GET(self):
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{srv.server_port}/rahasia")
                self.end_headers()
            else:
                body = b"<html><body><main><p>DATA INTERNAL RAHASIA yang tidak boleh terambil oleh pengguna luar.</p></main></body></html>"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    real = ingest._is_private
    calls = []

    def first_hop_public(host):
        calls.append(host)
        return False if len(calls) == 1 else real(host)  # lompatan pertama dianggap situs publik

    monkeypatch.setattr(ingest, "_is_private", first_hop_public)
    try:
        with pytest.raises(ingest.IngestError, match="privat"):
            ingest.fetch_url(f"http://127.0.0.1:{srv.server_port}/redirect")
        assert len(calls) == 2, "setiap lompatan redirect harus dicek"
    finally:
        srv.shutdown()
