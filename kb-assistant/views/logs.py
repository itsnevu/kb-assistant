from __future__ import annotations

import pandas as pd
import streamlit as st

import theme
from core import auth, logs, store


@st.dialog("Bersihkan seluruh log?")
def _confirm_clear() -> None:
    st.warning("Seluruh knowledge log (riwayat pencarian) akan dihapus. Sesi chat dan feedback tetap ada. "
               "Disarankan mengekspor log terlebih dahulu.")
    c1, c2 = st.columns(2)
    if c1.button("Batal", width="stretch"):
        st.rerun()
    if c2.button("Bersihkan log", type="primary", width="stretch"):
        n = store.clear_logs()
        theme.flash(f"{n} entri log dihapus", "🧹")
        st.rerun()


def render() -> None:
    st.title("Knowledge Log")
    st.caption("Setiap pencarian dicatat: pertanyaan, keyakinan, sumber teratas, mode jawaban, dan feedback pengguna.")
    df = logs.dataframe()
    if df.empty:
        theme.empty_state("🧾", "Belum ada log", "Log terisi otomatis setiap kali seseorang bertanya di halaman Chat.")
        if st.button("Buka Chat", type="primary"):
            theme.go("chat")
        return

    tab_log, tab_gap = st.tabs(["📋 Semua pencarian", "🕳️ Analisis tak terjawab"])
    with tab_log:
        c1, c2, c3 = st.columns([2, 1.2, 1.2])
        text = c1.text_input("Cari pertanyaan", key="log_q")
        status = c2.selectbox("Status", ["Semua", "Terjawab", "Tak terjawab"], key="log_status")
        fb = c3.selectbox("Feedback", ["Semua", "👍 Positif", "👎 Negatif", "Tanpa feedback"], key="log_fb")
        c4, c5 = st.columns(2)
        dmin, dmax = df["ts"].min().date(), df["ts"].max().date()
        d_from = c4.date_input("Dari tanggal", dmin, key="log_from", format="DD/MM/YYYY")
        d_to = c5.date_input("Sampai tanggal", dmax, key="log_to", format="DD/MM/YYYY")
        f = logs.filter_logs(df, text, status, fb, d_from, d_to)
        st.caption(f"{len(f)} dari {len(df)} entri")
        view = f.copy()
        view["Waktu"] = view["ts"].dt.tz_convert("Asia/Jakarta").dt.strftime("%d/%m %H:%M")
        view["Status"] = view["answered"].map({True: "✅ Terjawab", False: "❌ Tak terjawab"})
        view["Feedback"] = view["feedback"].map(lambda x: "👍" if x == 1 else ("👎" if x == 0 else "—"))
        theme.html_table(
            view[["Waktu", "question", "Status", "confidence", "mode", "top_doc", "Feedback", "latency_ms", "provider"]].rename(
                columns={"question": "Pertanyaan", "confidence": "Keyakinan", "mode": "Mode", "top_doc": "Sumber teratas",
                         "latency_ms": "Latensi (ms)", "provider": "Provider"}),
            bars={"Keyakinan": 0.6},
        )
        e1, e2, e3 = st.columns([1, 1, 2])
        e1.download_button("⬇️ Ekspor CSV", logs.to_csv(f), file_name="knowledge_log.csv", mime="text/csv", width="stretch")
        e2.download_button("⬇️ Ekspor JSON", logs.to_json(f), file_name="knowledge_log.json", mime="application/json",
                           width="stretch")
        with st.expander("🔐 Admin: bersihkan log"):
            if auth.login_form("login_logs"):
                if st.button("🧹 Bersihkan seluruh log"):
                    _confirm_clear()

    with tab_gap:
        _gap_tab(df)


STATUS_CHIP = {"Terbuka": "err", "Ditugaskan": "warn", "Selesai": "ok", "Diabaikan": ""}


def _gap_tab(df) -> None:
    show_closed = st.toggle("Tampilkan celah yang sudah Selesai/Diabaikan", key="gap_closed")
    allg = logs.unanswered(limit=200, include_closed=True)
    un = [g for g in allg if show_closed or g["status"] not in ("Selesai", "Diabaikan")]
    total_un = int((~df["answered"]).sum())
    by_status = {s: sum(g["status"] == s for g in allg) for s in store.GAP_STATUSES}
    m = st.columns(4)
    m[0].metric("Pertanyaan tak terjawab", total_un)
    m[1].metric("Celah terbuka", by_status["Terbuka"])
    m[2].metric("Ditugaskan", by_status["Ditugaskan"])
    m[3].metric("Selesai", by_status["Selesai"], help="Celah yang sudah ditutup dengan dokumen baru")
    if not un:
        st.success("Tidak ada celah pengetahuan yang perlu ditangani. 🎉")
        return
    admin = auth.is_admin()
    c1, c2 = st.columns([1.5, 1])
    with c1:
        st.subheader("Celah pengetahuan")
        st.caption("Tugaskan celah ke pemilik pengetahuan. Menambah dokumen dari tombol di bawah otomatis menutup celah.")
        for g in un[:25]:
            with st.container(border=True):
                a, b = st.columns([4, 1.4], vertical_alignment="center")
                owner = f" · pemilik <b>{theme.esc(g['owner'])}</b>" if g["owner"] else ""
                a.markdown(f"**{theme.esc(g['question'])}**<br>{theme.chip(g['status'], STATUS_CHIP[g['status']])}"
                           f"<span class='kb-meta'>{g['count']}× · terakhir {g['last'][:10]} · keyakinan terbaik "
                           f"{g['best_conf']:.2f}{owner}</span>", unsafe_allow_html=True)
                if g["note"]:
                    a.caption(g["note"])
                if g["status"] != "Selesai" and b.button("Tambah dokumen", key=f"lg_{g['key']}", width="stretch"):
                    st.session_state["capture_hint"] = g["question"]
                    theme.go("capture")
                if admin:
                    with st.expander("Kelola celah"):
                        with st.form(f"gapf_{g['key']}", border=False):
                            f1, f2 = st.columns(2)
                            status = f1.selectbox("Status", store.GAP_STATUSES, index=store.GAP_STATUSES.index(g["status"]))
                            own = f2.text_input("Pemilik / PIC", g["owner"], placeholder="mis. Divisi Umum")
                            note = st.text_input("Catatan", g["note"])
                            if st.form_submit_button("Simpan", type="primary"):
                                store.set_gap(g["key"], g["question"], status=status, owner=own, note=note)
                                theme.flash(f"Celah diperbarui: {status}")
                                st.rerun()
        if not admin:
            st.caption("🔒 Masuk admin (Library → Admin & Backup) untuk menugaskan celah dan mengubah statusnya.")
    with c2:
        st.subheader("Kata kunci celah")
        terms = logs.gap_terms()
        if terms:
            theme.bar_chart(pd.DataFrame(terms, columns=["Kata", "Frekuensi"]), "Kata", ["Frekuensi"], horizontal=True,
                            colors=[theme.TOKENS[theme.current_theme()]["err"]], height=320)
        st.caption("Akar kata yang paling sering muncul di pertanyaan tak terjawab — prioritas dokumen baru.")
