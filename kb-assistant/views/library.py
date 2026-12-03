from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import theme
from core import auth, config, index, store


# ------------------------------------------------------------------ dialog konfirmasi
@st.dialog("Pindahkan ke Trash?")
def _confirm_trash(ids: list[str]) -> None:
    st.write(f"{len(ids)} dokumen akan dipindahkan ke **Trash**. Anda masih bisa memulihkannya nanti.")
    c1, c2 = st.columns(2)
    if c1.button("Batal", width="stretch"):
        st.rerun()
    if c2.button("Pindahkan", type="primary", width="stretch"):
        n = store.soft_delete(ids)
        index.refresh()
        st.session_state.pop("open_doc", None)
        st.session_state.pop("bulk_sel", None)  # dokumen terpilih sudah tidak ada di daftar aktif
        theme.flash(f"{n} dokumen dipindahkan ke Trash", "🗑️")
        st.rerun()


@st.dialog("Hapus permanen?")
def _confirm_purge(ids: list[str]) -> None:
    st.error(f"{len(ids)} dokumen beserta seluruh versinya akan dihapus **permanen** dan tidak bisa dipulihkan.")
    sure = st.checkbox("Saya mengerti tindakan ini tidak bisa dibatalkan")
    c1, c2 = st.columns(2)
    if c1.button("Batal", width="stretch"):
        st.rerun()
    if c2.button("Hapus permanen", type="primary", width="stretch", disabled=not sure):
        n = store.purge(ids)
        theme.flash(f"{n} dokumen dihapus permanen", "🗑️")
        st.rerun()


@st.dialog("Impor backup?")
def _confirm_import(data: dict) -> None:
    n = len(data.get("documents", []))
    st.write(f"Backup berisi **{n} dokumen**, {len(data.get('sessions', []))} sesi, {len(data.get('query_log', []))} log. "
             "Dokumen dengan ID/isi yang sudah ada akan dilewati.")
    c1, c2 = st.columns(2)
    if c1.button("Batal", width="stretch"):
        st.rerun()
    if c2.button("Impor", type="primary", width="stretch"):
        try:
            r = store.import_backup(data)
            index.refresh()
            theme.flash(f"Impor selesai: {r['documents']} dokumen baru, {r['skipped']} dilewati, {r['logs']} log")
        except (store.StoreError, KeyError, TypeError) as e:
            theme.flash(f"Impor gagal: {e}", "❌")
        st.session_state["imp_n"] = st.session_state.get("imp_n", 0) + 1
        st.rerun()


# ------------------------------------------------------------------ detail dokumen
def _detail(doc_id: str) -> None:
    d = store.get_document(doc_id)
    if st.button("← Kembali ke daftar"):
        st.session_state.pop("open_doc", None)
        st.rerun()
    if not d:
        st.error("Dokumen tidak ditemukan (mungkin sudah dihapus permanen).")
        return
    st.subheader(d["title"])
    st.markdown(theme.chips(d["category"], d["tags"]), unsafe_allow_html=True)
    st.markdown(f"<div class='kb-meta'>ID {d['id']} · versi {d['version']} · pemilik {theme.esc(d['owner'] or '—')} · sumber "
                f"{theme.esc(d['source'] or '—')}<br>dibuat {d['created_at'][:16].replace('T', ' ')} · diperbarui "
                f"{d['updated_at'][:16].replace('T', ' ')} UTC · SHA-256 {d['sha256'][:16]}… · {len(d['content']):,} karakter</div>",
                unsafe_allow_html=True)
    if d["deleted_at"]:
        st.warning("Dokumen ini berada di Trash.")
    t_view, t_edit, t_ver = st.tabs(["Isi", "Edit", f"Riwayat versi ({len(store.list_versions(doc_id))})"])
    with t_view:
        st.markdown(f"<div class='kb-doc' tabindex='0'>{theme.esc_block(d['content'])}</div>", unsafe_allow_html=True)
        st.download_button("⬇️ Unduh .txt", d["content"].encode("utf-8"), file_name=f"{d['title'][:60]}.txt", mime="text/plain")
    with t_edit:
        admin = auth.login_form("login_edit")
        if admin and d["deleted_at"]:
            st.info("Pulihkan dokumen dari Trash untuk mengeditnya.")
        elif admin:
            with st.form(f"edit_{doc_id}_{d['version']}"):
                title = st.text_input("Judul", d["title"])
                c1, c2 = st.columns(2)
                cat = c1.text_input("Kategori", d["category"])
                tags = c2.text_input("Tag (koma)", ", ".join(d["tags"]))
                c3, c4 = st.columns(2)
                owner = c3.text_input("Pemilik", d["owner"])
                source = c4.text_input("Sumber", d["source"])
                content = st.text_area("Isi", d["content"], height=320)
                saved = st.form_submit_button("Simpan sebagai versi baru", type="primary")
            if saved:
                try:
                    new = store.update_document(doc_id, title=title, category=cat, tags=tags, owner=owner, source=source, content=content)
                    if new["version"] == d["version"]:
                        st.info("Tidak ada perubahan.")
                    else:
                        index.refresh()
                        theme.flash(f"Tersimpan sebagai versi {new['version']} · indeks diperbarui")
                        st.rerun()
                except store.StoreError as e:
                    st.error(str(e))
            if st.button("🗑️ Pindahkan ke Trash", key="del_detail"):
                _confirm_trash([doc_id])
    with t_ver:
        vers = store.list_versions(doc_id)
        if not vers:
            st.caption("Belum ada versi sebelumnya — riwayat muncul setelah dokumen diedit.")
        for v in vers:
            with st.expander(f"Versi {v['version']} · disimpan {v['saved_at'][:16].replace('T', ' ')} · {v['title']}"):
                st.markdown(f"<div class='kb-doc'>{theme.esc_block(v['content'])}</div>", unsafe_allow_html=True)
                if auth.is_admin() and not d["deleted_at"] and st.button(f"Pulihkan versi {v['version']}", key=f"rv_{v['version']}"):
                    store.restore_version(doc_id, v["version"])
                    index.refresh()
                    theme.flash(f"Versi {v['version']} dipulihkan sebagai versi terbaru")
                    st.rerun()


# ------------------------------------------------------------------ tab
def _tab_docs() -> None:
    c1, c2, c3 = st.columns([2.2, 1.4, 1])
    q = c1.text_input("Cari judul / tag / pemilik", key="lib_q", placeholder="mis. cuti")
    cat = c2.selectbox("Kategori", ["Semua"] + store.categories(), key="lib_cat")
    view = c3.radio("Tampilan", ["Kartu", "Tabel"], horizontal=True, key="lib_view")
    docs = store.list_documents(category=None if cat == "Semua" else cat, query=q or None)
    if not docs:
        if store.stats()["documents"] == 0:
            theme.empty_state("📚", "Library kosong", "Belum ada dokumen. Mulai dengan menambahkan dokumen pertama Anda.")
            if st.button("➕ Tambah dokumen pertama", type="primary", key="lib_add"):
                theme.go("capture")
        else:
            st.info("Tidak ada dokumen yang cocok dengan pencarian/filter.")
        return
    st.caption(f"{len(docs)} dokumen")
    due = {d["id"] for d in store.review_due(config.load_config()["review_months"])}
    if view == "Kartu":
        cols = st.columns(2)
        for i, d in enumerate(docs):
            with cols[i % 2].container(border=True):
                flag = theme.chip("🔁 Perlu ditinjau", "warn") if d["id"] in due else ""
                st.markdown(f"<div class='kb-card-title'>{theme.esc(d['title'])}</div>{theme.chips(d['category'], d['tags'][:4])}{flag}"
                            f"<div class='kb-preview'>{theme.esc(d['content'][:170].replace(chr(10), ' '))}…</div>"
                            f"<div class='kb-meta'>v{d['version']} · {theme.esc(d['owner'] or '—')} · {d['updated_at'][:10]}</div>",
                            unsafe_allow_html=True)
                if st.button("Buka dokumen", key=f"open_{d['id']}", width="stretch"):
                    st.session_state["open_doc"] = d["id"]
                    st.rerun()
        return
    # Tabel + aksi massal (admin)
    df = pd.DataFrame([{"Judul": d["title"], "Kategori": d["category"], "Tag": ", ".join(d["tags"]), "Pemilik": d["owner"],
                        "Versi": d["version"], "Diperbarui": d["updated_at"][:10]} for d in docs])
    theme.html_table(df)
    if not auth.is_admin():
        st.caption("🔒 Aksi massal (Trash, ubah kategori, tambah tag) tersedia setelah masuk admin di tab Admin & Backup.")
        return
    by_id = {d["id"]: d["title"] for d in docs}
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    if c2.button("Pilih semua", width="stretch"):
        st.session_state["bulk_sel"] = list(by_id)
    sel = c1.multiselect("Pilih dokumen untuk aksi massal", list(by_id), format_func=lambda i: by_id[i], key="bulk_sel")
    sel = [i for i in sel if i in by_id]
    st.markdown(f"**Aksi massal** · {len(sel)} dipilih")
    a1, a2, a3 = st.columns(3)
    if a1.button("🗑️ Pindahkan ke Trash", disabled=not sel, width="stretch"):
        _confirm_trash(sel)
    with a2:
        newcat = st.text_input("Kategori baru", key="bulk_cat", label_visibility="collapsed", placeholder="Kategori baru")
        if st.button("Ubah kategori", disabled=not (sel and newcat.strip()), width="stretch"):
            n = store.set_category(sel, newcat.strip())
            index.refresh()
            theme.flash(f"Kategori {n} dokumen diubah ke {newcat.strip()}")
            st.rerun()
    with a3:
        newtag = st.text_input("Tag", key="bulk_tag", label_visibility="collapsed", placeholder="Tag tambahan")
        if st.button("Tambah tag", disabled=not (sel and newtag.strip()), width="stretch"):
            n = store.add_tag(sel, newtag)
            index.refresh()
            theme.flash(f"Tag ditambahkan ke {n} dokumen")
            st.rerun()


def _tab_trash() -> None:
    docs = store.list_documents(deleted=True)
    if not docs:
        theme.empty_state("🧺", "Trash kosong", "Dokumen yang dihapus akan muncul di sini dan bisa dipulihkan.")
        return
    admin = auth.is_admin()
    if not admin:
        st.caption("🔒 Masuk admin (tab Admin & Backup) untuk memulihkan atau menghapus permanen.")
    if admin:
        c1, c2, _ = st.columns([1.2, 1.2, 3])
        if c1.button("♻️ Pulihkan semua", width="stretch"):
            n = store.restore([d["id"] for d in docs])
            index.refresh()
            theme.flash(f"{n} dokumen dipulihkan")
            st.rerun()
        if c2.button("Kosongkan Trash", width="stretch"):
            _confirm_purge([d["id"] for d in docs])
    for d in docs:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.1, 1.3], vertical_alignment="center")
            c1.markdown(f"<div class='kb-card-title'>{theme.esc(d['title'])}</div>{theme.chip(d['category'], 'cat')}"
                        f"<span class='kb-meta'>dihapus {d['deleted_at'][:16].replace('T', ' ')} UTC</span>", unsafe_allow_html=True)
            if admin and c2.button("Pulihkan", key=f"rs_{d['id']}", width="stretch"):
                store.restore(d["id"])
                index.refresh()
                theme.flash(f"\"{d['title']}\" dipulihkan")
                st.rerun()
            if admin and c3.button("Hapus permanen", key=f"pg_{d['id']}", width="stretch"):
                _confirm_purge([d["id"]])


def _tab_index() -> None:
    s = index.stats()
    if s["stale"]:
        st.warning("⚠️ Indeks **stale**: ada dokumen yang ditambah/diubah/dihapus setelah indeks terakhir dibangun.")
    else:
        st.success("Indeks sinkron dengan knowledge base.")
    m = st.columns(4)
    m[0].metric("Dokumen terindeks", s["documents"])
    m[1].metric("Chunk", s["chunks"])
    m[2].metric("Kosakata (word+bigram)", s["vocab"])
    m[3].metric("Rata-rata token/chunk", s["avg_tokens"])
    st.caption(f"Dibangun: {s['built_at'] or '—'} UTC · ukuran {s.get('size_kb', 0)} KB · chunk 700 karakter, overlap 140 · "
               "TF-IDF word (1-2 gram) + char (3-5 gram) + BM25")
    c1, c2, _ = st.columns([1.3, 1.6, 3])
    if c1.button("🔄 Reindex inkremental", type="primary", width="stretch"):
        r = index.refresh()
        theme.flash(f"Reindex: {r['rechunked']} dokumen di-chunk ulang, {r['chunks']} chunk, {r['seconds']} dtk")
        st.rerun()
    if c2.button("Bangun ulang penuh", width="stretch", help="Chunk ulang semua dokumen"):
        r = index.refresh(force=True)
        theme.flash(f"Rebuild penuh: {r['chunks']} chunk, {r['seconds']} dtk")
        st.rerun()
    idx = index.load()
    if idx and idx["chunks"]:
        with st.expander("Pratinjau chunk"):
            theme.html_table(pd.DataFrame([{"Dokumen": c["title"], "#": c["idx"], "Token": c["tokens"], "Teks": c["text"][:140] + "…"}
                                           for c in idx["chunks"]]), max_height=480)


def _tab_review() -> None:
    months = config.load_config()["review_months"]
    due = store.review_due(months)
    st.caption(f"Pengetahuan bisa usang. Dokumen yang tidak diperbarui atau ditinjau lebih dari **{months} bulan** "
               "perlu dicek pemiliknya: perbarui isinya (versi baru) atau tandai masih valid. Periode diatur di Settings.")
    if not due:
        st.success("Semua dokumen masih dalam periode tinjauan. 👍")
        return
    admin = auth.is_admin()
    if admin and st.button(f"✅ Tandai semua ({len(due)}) sudah ditinjau"):
        n = store.mark_reviewed([d["id"] for d in due])
        theme.flash(f"{n} dokumen ditandai sudah ditinjau")
        st.rerun()
    if not admin:
        st.caption("🔒 Masuk admin (tab Admin & Backup) untuk menandai dokumen sudah ditinjau.")
    for d in due:
        last = store.last_checked(d)[:10]
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.1, 1.5], vertical_alignment="center")
            c1.markdown(f"<div class='kb-card-title'>{theme.esc(d['title'])}</div>{theme.chip(d['category'], 'cat')}"
                        f"<span class='kb-meta'>pemilik {theme.esc(d['owner'] or '—')} · terakhir diperbarui/ditinjau {last}</span>",
                        unsafe_allow_html=True)
            if c2.button("Buka", key=f"rv_open_{d['id']}", width="stretch"):
                st.session_state["open_doc"] = d["id"]
                st.rerun()
            if admin and c3.button("Masih valid", key=f"rv_ok_{d['id']}", width="stretch",
                                   help="Tandai sudah ditinjau tanpa mengubah isi"):
                store.mark_reviewed(d["id"])
                theme.flash(f"\"{d['title'][:50]}\" ditandai sudah ditinjau")
                st.rerun()


def _tab_admin() -> None:
    if not auth.login_form("login_lib"):
        return
    st.success("Anda masuk sebagai admin.")
    with st.container(border=True):
        st.subheader("Ekspor backup")
        st.caption("Seluruh dokumen (termasuk Trash), riwayat versi, sesi, pesan, feedback, dan knowledge log dalam satu berkas JSON.")
        data = json.dumps(store.export_backup(), ensure_ascii=False, indent=1).encode("utf-8")
        st.download_button("⬇️ Unduh backup JSON", data, file_name=f"kb-backup-{store.now()[:10]}.json",
                           mime="application/json", type="primary")
    with st.container(border=True):
        st.subheader("Impor backup")
        up = st.file_uploader("Berkas backup .json", type=["json"], key=f"imp_{st.session_state.get('imp_n', 0)}")
        if up is not None and st.button("Pratinjau & impor"):
            try:
                _confirm_import(json.loads(up.getvalue().decode("utf-8")))
            except (UnicodeDecodeError, json.JSONDecodeError):
                st.error("Berkas bukan JSON yang valid.")
    with st.container(border=True):
        st.subheader("Pemeliharaan")
        c1, c2 = st.columns(2)
        if c1.button("🔄 Reindex sekarang", width="stretch"):
            r = index.refresh()
            theme.flash(f"Reindex selesai: {r['chunks']} chunk")
            st.rerun()
        if c2.button("🧾 Kelola / bersihkan log", width="stretch"):
            theme.go("logs")


def render() -> None:
    st.title("Library")
    st.caption("Penyimpanan pengetahuan berversi: telusuri, edit (membuat versi baru), hapus ke Trash, dan pulihkan.")
    if st.session_state.get("open_doc"):
        _detail(st.session_state["open_doc"])
        return
    n_trash = store.stats()["trash"]
    n_due = len(store.review_due(config.load_config()["review_months"]))
    t1, t5, t2, t3, t4 = st.tabs(["📄 Dokumen", f"🔁 Tinjauan ({n_due})", f"🧺 Trash ({n_trash})", "🧠 Indeks", "🔐 Admin & Backup"])
    with t5:
        _tab_review()
    with t1:
        _tab_docs()
    with t2:
        _tab_trash()
    with t3:
        _tab_index()
    with t4:
        _tab_admin()
