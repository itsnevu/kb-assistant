from __future__ import annotations

import streamlit as st

import theme
from core import config, index, ingest, logs, store

DEFAULT_CATS = ["Umum", "HR", "Keuangan", "Pengadaan", "Risiko", "Keamanan Informasi", "TI", "Kepatuhan", "Manajemen Pengetahuan"]


def _meta_fields(prefix: str, with_title: bool = True, title_help: str = "") -> dict:
    cats = sorted(set(DEFAULT_CATS) | set(store.categories()))
    c1, c2 = st.columns(2)
    title = c1.text_input("Judul", key=f"{prefix}_title", help=title_help or "Kosongkan untuk judul otomatis.") if with_title else ""
    category = c2.selectbox("Kategori", cats, index=cats.index("Umum"), key=f"{prefix}_cat", accept_new_options=True,
                            help="Pilih atau ketik kategori baru.")
    c3, c4, c5 = st.columns(3)
    tags = c3.text_input("Tag (pisahkan koma)", key=f"{prefix}_tags", placeholder="mis. sop, cuti")
    owner = c4.text_input("Pemilik", key=f"{prefix}_owner", placeholder="mis. Divisi HR")
    source = c5.text_input("Sumber", key=f"{prefix}_source", placeholder="mis. nomor dokumen / URL")
    return {"title": title, "category": category or "Umum", "tags": tags, "owner": owner, "source": source}


def _save(title: str, content: str, meta: dict) -> tuple[str, str]:
    try:
        d = store.add_document(title=title, content=content, category=meta["category"], tags=meta["tags"],
                               owner=meta["owner"], source=meta["source"])
        gap_q = st.session_state.pop("capture_gap", None)
        if gap_q:  # dokumen ini menjawab celah pengetahuan → tutup celahnya
            store.set_gap(logs.gap_key(gap_q), gap_q, status="Selesai", doc_id=d["id"], note=f"Dijawab oleh dokumen: {d['title']}")
            theme.flash(f"Celah \"{gap_q[:50]}\" ditandai Selesai", "🎯")
        return "ok", f"Tersimpan sebagai \"{d['title']}\" ({len(d['content']):,} karakter)"
    except store.DuplicateError as e:
        return "dup", str(e) + " Dokumen tidak disimpan ulang."
    except store.StoreError as e:
        return "err", str(e)


def _reindex_after(n_ok: int) -> None:
    if n_ok:
        r = index.refresh()
        theme.flash(f"{n_ok} dokumen ditambahkan · indeks diperbarui ({r['rechunked']} di-chunk, {r['chunks']} chunk total)")


def render() -> None:
    st.title("Capture")
    st.caption("Tangkap pengetahuan: unggah berkas, tempel teks, atau impor halaman web. Duplikat terdeteksi otomatis lewat SHA-256.")
    hint = st.session_state.pop("capture_hint", None)
    if hint:
        st.session_state["capture_gap"] = hint
    gap = st.session_state.get("capture_gap")
    if gap:
        c1, c2 = st.columns([5, 1.2], vertical_alignment="center")
        c1.info(f"🎯 Celah pengetahuan: **{gap}** — dokumen berikutnya yang Anda simpan akan menutup celah ini.")
        if c2.button("Lupakan celah", width="stretch"):
            st.session_state.pop("capture_gap", None)
            st.rerun()

    tab_file, tab_text, tab_url = st.tabs(["📄 Unggah berkas", "📝 Tempel teks", "🌐 Dari URL"])

    with tab_file:
        files = st.file_uploader(
            f"Seret & lepas berkas (maks {config.MAX_BATCH_FILES} berkas, 5 MB/berkas)", type=list(config.ALLOWED_EXT),
            accept_multiple_files=True, key=f"uploader_{st.session_state.get('upl_n', 0)}",
            help="Format: " + ", ".join(config.ALLOWED_EXT),
        )
        single = files and len(files) == 1
        meta = _meta_fields("f", with_title=bool(single), title_help="Kosongkan agar judul diambil dari nama berkas.")
        if files and not single:
            st.caption("Judul tiap dokumen diambil otomatis dari nama berkas. Metadata lain berlaku untuk semua berkas.")
        if st.button("Simpan berkas", type="primary", disabled=not files, key="save_files"):
            if len(files) > config.MAX_BATCH_FILES:
                st.error(f"Terlalu banyak berkas ({len(files)}). Maksimal {config.MAX_BATCH_FILES} per batch.")
            else:
                ph = st.empty()
                ph.markdown(theme.skeleton(3), unsafe_allow_html=True)
                results, n_ok = [], 0
                prog = st.progress(0.0, text="Memproses…")
                for i, f in enumerate(files, 1):
                    prog.progress(i / len(files), text=f"Memproses {f.name} ({i}/{len(files)})")
                    try:
                        text = ingest.extract_bytes(f.name, f.getvalue())
                        title = (meta["title"] if single and meta["title"].strip() else ingest.title_from_filename(f.name))
                        status, msg = _save(title, text, {**meta, "source": meta["source"] or f.name})
                    except ingest.IngestError as e:
                        status, msg = "err", str(e)
                    n_ok += status == "ok"
                    results.append((f.name, status, msg))
                prog.empty()
                ph.empty()
                _reindex_after(n_ok)
                st.session_state["capture_results"] = results
                if n_ok:
                    st.session_state["upl_n"] = st.session_state.get("upl_n", 0) + 1
                st.rerun()
        for name, status, msg in st.session_state.pop("capture_results", []):
            icon = {"ok": "✅", "dup": "⚠️", "err": "❌"}[status]
            (st.success if status == "ok" else st.warning if status == "dup" else st.error)(f"{icon} **{name}** — {msg}")

    with tab_text:
        with st.form("paste_form", clear_on_submit=False, border=False):
            meta = _meta_fields("t", title_help="Kosongkan agar judul diambil dari baris pertama teks.")
            content = st.text_area("Isi dokumen", height=240, key="t_content",
                                   placeholder="Tempel isi SOP, notulen, FAQ, atau catatan di sini…",
                                   help=f"Maksimal {config.MAX_DOC_CHARS:,} karakter.")
            ok = st.form_submit_button("Simpan teks", type="primary")
        if ok:
            status, msg = _save(meta["title"], content, meta)
            if status == "ok":
                _reindex_after(1)
                for k in ("t_title", "t_content", "t_tags"):
                    st.session_state.pop(k, None)
                st.rerun()
            (st.warning if status == "dup" else st.error)(msg)

    with tab_url:
        with st.form("url_form", border=False):
            url = st.text_input("URL halaman publik", key="u_url", placeholder="https://contoh.go.id/kebijakan")
            meta = _meta_fields("u", title_help="Kosongkan agar memakai judul halaman.")
            ok = st.form_submit_button("Ambil & simpan", type="primary")
        if ok:
            if not url.strip():
                st.error("Isi URL terlebih dahulu.")
            else:
                ph = st.empty()
                ph.markdown(theme.skeleton(4), unsafe_allow_html=True)
                try:
                    title, text = ingest.fetch_url(url)
                    ph.empty()
                    status, msg = _save(meta["title"] or title, text[: config.MAX_DOC_CHARS], {**meta, "source": meta["source"] or url})
                    if status == "ok":
                        note = " (dipotong ke 50.000 karakter)" if len(text) > config.MAX_DOC_CHARS else ""
                        _reindex_after(1)
                        theme.flash(f"Halaman diimpor{note}")
                        st.rerun()
                    (st.warning if status == "dup" else st.error)(msg)
                except ingest.IngestError as e:
                    ph.empty()
                    st.error(f"❌ {e}")
