"""Ekstraksi teks dari pdf/docx/csv/json/md/txt dan URL."""
from __future__ import annotations

import csv
import io
import ipaddress
import json
import re
import socket
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from core import config


class IngestError(Exception):
    """Kesalahan ekstraksi yang pesannya aman ditampilkan ke pengguna."""


def title_from_filename(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"[_\-.]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem[:1].upper() + stem[1:] if stem else "Tanpa judul"


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "") for p in reader.pages]
    except Exception as e:  # pypdf melempar banyak jenis error
        raise IngestError(f"PDF tidak bisa dibaca ({type(e).__name__}). Pastikan berkas tidak rusak/terenkripsi.") from e
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if not text:
        raise IngestError("PDF tidak berisi teks yang bisa diekstrak (kemungkinan hasil scan gambar).")
    return text


def _docx(data: bytes) -> str:
    import docx

    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as e:
        raise IngestError("DOCX tidak bisa dibaca. Pastikan formatnya .docx (bukan .doc lama).") from e
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


def _csv(data: bytes) -> str:
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    if not rows:
        return ""
    header, body = rows[0], rows[1:]
    lines = []
    for r in body:
        pairs = [f"{h.strip()}: {v.strip()}" for h, v in zip(header, r) if v.strip()]
        if pairs:
            lines.append("; ".join(pairs))
    return "\n".join(lines) if lines else " | ".join(header)


def _flatten_json(obj, prefix="") -> list[str]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += _flatten_json(v, f"{prefix}{k}." if not isinstance(v, (str, int, float, bool)) else f"{prefix}{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += _flatten_json(v, f"{prefix}{i}." if isinstance(v, (dict, list)) else prefix.rstrip("."))
    elif obj is not None:
        out.append(f"{prefix.rstrip('.')}: {obj}" if prefix else str(obj))
    return out


def _json(data: bytes) -> str:
    try:
        obj = json.loads(_decode(data))
    except json.JSONDecodeError as e:
        raise IngestError(f"JSON tidak valid (baris {e.lineno}).") from e
    return "\n".join(_flatten_json(obj))


def extract_bytes(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in config.ALLOWED_EXT:
        raise IngestError(f"Format .{ext or '?'} tidak didukung. Gunakan: {', '.join(config.ALLOWED_EXT)}.")
    if len(data) > config.MAX_FILE_BYTES:
        raise IngestError(f"Berkas {len(data) / 1e6:.1f} MB melebihi batas 5 MB.")
    if not data:
        raise IngestError("Berkas kosong.")
    text = {"pdf": _pdf, "docx": _docx, "csv": _csv, "json": _json}.get(ext, _decode)(data)
    text = clean_text(text)
    if not text:
        raise IngestError("Tidak ada teks yang bisa diekstrak dari berkas.")
    return text


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def html_to_text(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "iframe"]):
        tag.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    if not title:
        h1 = main.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
    lines = []
    for el in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th", "pre", "blockquote"]):
        t = el.get_text(" ", strip=True)
        if t and (not lines or lines[-1] != t):
            lines.append(t)
    text = "\n".join(lines) if lines else main.get_text("\n", strip=True)
    return title[:200], clean_text(text)


def _is_private(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise IngestError(f"Domain '{host}' tidak ditemukan. Periksa URL atau koneksi internet.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return True
    return False


def fetch_url(url: str, allow_private: bool = False, timeout: int = 20) -> tuple[str, str]:
    """Ambil URL, bersihkan HTML -> (judul, teks)."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    p = urlparse(url)
    if not p.hostname:
        raise IngestError("URL tidak valid.")
    try:
        # Redirect diikuti manual agar SETIAP lompatan dicek (cegah SSRF lewat redirect ke alamat internal).
        for _ in range(6):
            hop = urlparse(url)
            if hop.scheme not in ("http", "https") or not hop.hostname:
                raise IngestError("Redirect ke alamat yang tidak valid.")
            if not allow_private and _is_private(hop.hostname):
                raise IngestError("URL mengarah ke alamat jaringan privat/lokal dan diblokir demi keamanan.")
            r = requests.get(url, timeout=timeout, headers={"User-Agent": "kb-assistant/1.0 (+knowledge-ingest)"},
                             stream=True, allow_redirects=False)
            if r.is_redirect and r.headers.get("location"):
                url = requests.compat.urljoin(url, r.headers["location"])
                r.close()
                continue
            break
        else:
            raise IngestError("Terlalu banyak redirect (lebih dari 5).")
        p = urlparse(url)
        r.raise_for_status()
        raw = r.raw.read(config.MAX_FILE_BYTES + 1, decode_content=True)
    except requests.Timeout as e:
        raise IngestError("Waktu habis saat mengambil URL. Coba lagi atau periksa koneksi.") from e
    except requests.HTTPError as e:
        raise IngestError(f"Server membalas HTTP {e.response.status_code}. Pastikan halaman publik dan alamatnya benar.") from e
    except requests.RequestException as e:
        raise IngestError(f"Gagal terhubung ke URL ({type(e).__name__}).") from e
    if len(raw) > config.MAX_FILE_BYTES:
        raise IngestError("Halaman lebih dari 5 MB, terlalu besar untuk diimpor.")
    ctype = r.headers.get("content-type", "").lower()
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        return title_from_filename(p.path or p.hostname), extract_bytes("x.pdf", raw)
    text_raw = raw.decode(r.encoding or "utf-8", errors="replace")
    if "html" in ctype or "<html" in text_raw[:1000].lower():
        title, text = html_to_text(text_raw)
    else:
        title, text = "", clean_text(text_raw)
    if len(text) < 30:
        raise IngestError("Halaman tidak berisi teks yang cukup (mungkin butuh JavaScript atau login).")
    return title or p.hostname, text
