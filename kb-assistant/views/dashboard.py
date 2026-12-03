from __future__ import annotations

import pandas as pd
import streamlit as st

import theme
from core import config, index, logs, store


def _load_samples() -> None:
    from scripts import seed

    with st.spinner("Memuat 12 dokumen contoh dan membangun indeks…"):
        added = seed.load()
        res = index.refresh()
    theme.flash(f"{added} dokumen contoh dimuat · {res['chunks']} chunk terindeks")


def render() -> None:
    st.title("Dashboard")
    st.caption("Ringkasan knowledge base: kapasitas, distribusi, dan celah pengetahuan.")
    s = store.stats()
    if s["documents"] == 0:
        theme.empty_state(
            "🗂️", "Knowledge base masih kosong",
            "Asisten menjawab pertanyaan hanya dari dokumen yang Anda simpan di sini. Unggah SOP, kebijakan, atau catatan "
            "proyek — setiap jawaban akan menyertakan sitasi ke dokumen sumbernya.",
        )
        c1, c2, _ = st.columns([1.2, 1.2, 2])
        if c1.button("➕ Tambah dokumen pertama", type="primary", width="stretch"):
            theme.go("capture")
        if c2.button("Muat 12 dokumen contoh", width="stretch"):
            _load_samples()
            st.rerun()
        if s["trash"]:
            st.info(f"Ada {s['trash']} dokumen di Trash yang bisa dipulihkan dari halaman Library.")
        return

    ist = index.stats()
    if ist["stale"]:
        c1, c2 = st.columns([4, 1])
        c1.warning("Indeks tidak sinkron dengan dokumen terbaru. Pencarian akan memperbaruinya otomatis, atau perbarui sekarang.")
        if c2.button("Perbarui indeks", width="stretch"):
            r = index.refresh()
            theme.flash(f"Indeks diperbarui: {r['chunks']} chunk ({r['seconds']} dtk)")
            st.rerun()

    answered = s["queries"] - s["unanswered"]
    rate = f"{answered / s['queries'] * 100:.0f}% terjawab" if s["queries"] else "belum ada kueri"
    m = st.columns(4)
    m[0].metric("Dokumen aktif", s["documents"], help=f"{s['trash']} di Trash")
    m[1].metric("Chunk terindeks", ist["chunks"], help=f"Rata-rata {ist['avg_tokens']} token/chunk")
    m[2].metric("Kueri tercatat", s["queries"], delta=rate, delta_color="off")
    m[3].metric("Feedback 👍 / 👎", f"{s['feedback_up']} / {s['feedback_down']}")

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Distribusi kategori")
            cats = store.category_counts()
            df = pd.DataFrame({"Kategori": list(cats), "Dokumen": list(cats.values())})
            theme.bar_chart(df, "Kategori", ["Dokumen"], horizontal=True)
    with right:
        with st.container(border=True):
            st.subheader("Cakupan jawaban per hari")
            cov = logs.coverage_daily()
            if cov.empty:
                st.caption("Grafik muncul setelah ada pertanyaan di halaman Chat.")
                if st.button("Mulai bertanya →", key="dash_chat"):
                    theme.go("chat")
            else:
                t = theme.TOKENS[theme.current_theme()]
                cov = cov.reset_index()
                cov["tanggal"] = pd.to_datetime(cov["tanggal"]).dt.strftime("%d/%m")
                theme.bar_chart(cov, "tanggal", ["Terjawab", "Tak terjawab"], colors=[t["ok"], t["err"]])

    with st.container(border=True):
        st.subheader("5 pertanyaan tak terjawab teratas")
        un = logs.unanswered(5)
        if not un:
            st.caption("Belum ada pertanyaan yang gagal dijawab. 🎉")
        else:
            for g in un:
                c1, c2 = st.columns([5, 1.3])
                status = theme.chip(g["status"], {"Terbuka": "err", "Ditugaskan": "warn"}.get(g["status"], ""))
                owner = f" · PIC {theme.esc(g['owner'])}" if g["owner"] else ""
                c1.markdown(f"**{theme.esc(g['question'])}**  \n{status}<span class='kb-meta'>{g['count']}× ditanyakan · "
                            f"keyakinan terbaik {g['best_conf']:.2f}{owner}</span>", unsafe_allow_html=True)
                if c2.button("Tambah dokumen", key=f"gap_{g['question']}", width="stretch"):
                    st.session_state["capture_hint"] = g["question"]
                    theme.go("capture")

    months = config.load_config()["review_months"]
    due = store.review_due(months)
    with st.container(border=True):
        h1, h2 = st.columns([4, 1.3], vertical_alignment="center")
        h1.subheader(f"🔁 Perlu ditinjau ({len(due)})")
        if due and h2.button("Kelola tinjauan", width="stretch"):
            theme.go("library")
        if not due:
            st.caption(f"Semua dokumen diperbarui/ditinjau dalam {months} bulan terakhir.")
        for d in due[:3]:
            st.markdown(f"<div class='kb-card-title'>{theme.esc(d['title'])}</div><span class='kb-meta'>pemilik "
                        f"{theme.esc(d['owner'] or '—')} · terakhir diperbarui/ditinjau {store.last_checked(d)[:10]}</span>",
                        unsafe_allow_html=True)

    with st.container(border=True):
        st.subheader("Dokumen terbaru")
        for d in store.list_documents()[:5]:
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"<div class='kb-card-title'>{theme.esc(d['title'])}</div>{theme.chips(d['category'], d['tags'][:3])}"
                        f"<div class='kb-meta'>v{d['version']} · {theme.esc(d['owner'] or '—')} · diperbarui {d['updated_at'][:10]}</div>",
                        unsafe_allow_html=True)
            if c2.button("Buka", key=f"dash_open_{d['id']}", width="stretch"):
                st.session_state["open_doc"] = d["id"]
                theme.go("library")
