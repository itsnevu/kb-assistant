from __future__ import annotations

import importlib
import importlib.metadata as md
import platform
import sys
import uuid

import pandas as pd
import streamlit as st

import theme
from core import config, index, providers, store

DEPS = [("streamlit", "streamlit"), ("scikit-learn", "sklearn"), ("rank-bm25", "rank_bm25"), ("pypdf", "pypdf"),
        ("python-docx", "docx"), ("beautifulsoup4", "bs4"), ("requests", "requests"), ("pandas", "pandas")]


def checks(cfg: dict, live_provider: bool = False) -> list[dict]:
    rows = []
    ok_py = sys.version_info >= (3, 11)
    rows.append({"Komponen": "Python", "Status": ok_py, "Detail": f"{platform.python_version()} (butuh ≥ 3.11)"})
    for dist, mod in DEPS:
        try:
            importlib.import_module(mod)
            rows.append({"Komponen": f"Paket {dist}", "Status": True, "Detail": md.version(dist)})
        except Exception as e:  # noqa: BLE001
            rows.append({"Komponen": f"Paket {dist}", "Status": False, "Detail": f"Tidak terpasang: {e}"})
    d = config.data_dir()
    try:
        probe = d / f".write-test-{uuid.uuid4().hex[:6]}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        rows.append({"Komponen": "Izin tulis folder data", "Status": True, "Detail": str(d)})
    except OSError as e:
        rows.append({"Komponen": "Izin tulis folder data", "Status": False, "Detail": f"{d}: {e}"})
    try:
        s = store.stats()
        rows.append({"Komponen": "Database SQLite", "Status": True, "Detail": f"{s['documents']} dokumen, {s['queries']} log"})
    except Exception as e:  # noqa: BLE001
        rows.append({"Komponen": "Database SQLite", "Status": False, "Detail": str(e)})
    ist = index.stats()
    if not ist["built"]:
        rows.append({"Komponen": "Indeks pencarian", "Status": None, "Detail": "Belum dibangun"})
    else:
        rows.append({"Komponen": "Indeks pencarian", "Status": None if ist["stale"] else True,
                     "Detail": f"{ist['chunks']} chunk · {'STALE — perlu reindex' if ist['stale'] else 'sinkron'} · {ist['built_at']}"})
    p = providers.get(cfg["provider"])
    if not p.is_configured(cfg):
        rows.append({"Komponen": "Provider LLM", "Status": None,
                     "Detail": f"{p.name}: belum dikonfigurasi → mode ekstraktif aktif (aplikasi tetap berfungsi)"})
    elif live_provider:
        r = providers.test_connection(cfg["provider"], cfg["model"], cfg)
        rows.append({"Komponen": "Provider LLM", "Status": r["ok"], "Detail": f"{r['message']} ({r['latency_ms']} ms)"})
    else:
        rows.append({"Komponen": "Provider LLM", "Status": True, "Detail": f"{p.name} · {cfg['model']} (key tersedia; tekan uji untuk tes nyata)"})
    return rows


def render() -> None:
    st.title("Health")
    st.caption("Pemeriksaan sistem: runtime, dependensi, penyimpanan, indeks, dan provider.")
    cfg = config.load_config()
    c1, c2, _ = st.columns([1.2, 1.4, 2.5])
    rerun = c1.button("🔁 Periksa ulang", width="stretch")
    live = c2.button("🔌 Uji provider (nyata)", width="stretch")
    ph = st.empty()
    ph.markdown(theme.skeleton(5), unsafe_allow_html=True)
    rows = checks(cfg, live_provider=live)
    ph.empty()
    n_fail = sum(r["Status"] is False for r in rows)
    n_warn = sum(r["Status"] is None for r in rows)
    if n_fail:
        st.error(f"{n_fail} pemeriksaan gagal — lihat detail di bawah.")
    elif n_warn:
        st.warning(f"Sistem berjalan. {n_warn} catatan perlu perhatian.")
    else:
        st.success("Semua pemeriksaan lulus.")
    df = pd.DataFrame(rows)
    df["Status"] = df["Status"].map({True: "✅ OK", False: "❌ Gagal", None: "⚠️ Perhatian"})
    theme.html_table(df, max_height=600)
    if any(r["Komponen"] == "Indeks pencarian" and r["Status"] is not True for r in rows) and store.stats()["documents"]:
        if st.button("Perbarui indeks sekarang", type="primary"):
            res = index.refresh()
            theme.flash(f"Indeks diperbarui ({res['chunks']} chunk)")
            st.rerun()
    st.caption(f"Endpoint health Streamlit: `/_stcore/health` · Platform: {platform.platform()}")
    if rerun:
        st.toast("Pemeriksaan diperbarui.", icon="🔁")
    st.divider()
    evaluation_section()


def evaluation_section() -> None:
    from core import evaluate

    st.subheader("📏 Evaluasi kualitas retrieval")
    st.caption(f"Set uji berlabel: {len(evaluate.IN_DOMAIN)} pertanyaan dalam domain (untuk 12 dokumen contoh) + "
               f"{len(evaluate.OUT_OF_DOMAIN)} pertanyaan luar domain. Mengukur peringkat dokumen benar dan ketepatan ambang keyakinan.")
    if not st.button("▶️ Jalankan evaluasi", key="run_eval"):
        return
    cfg = config.load_config()
    index.ensure_fresh()
    r = evaluate.run(cfg["threshold"], cfg["top_k"])
    if r["n_in"] == 0:
        st.warning("Dokumen contoh tidak ditemukan. Muat 12 dokumen contoh dari Dashboard (state kosong) atau `python scripts/seed.py`.")
        return
    m = st.columns(5)
    m[0].metric("Hit@1", f"{r['hit1']:.0%}")
    m[1].metric("Hit@3", f"{r['hit3']:.0%}")
    m[2].metric("MRR", f"{r['mrr']:.3f}")
    m[3].metric("Luar domain ditolak", f"{r['reject_rate']:.0%}")
    m[4].metric("Akurasi ambang", f"{r['accuracy']:.0%}", help=f"Ambang saat ini {cfg['threshold']}")
    st.caption(f"{r['n_in']} + {r['n_out']} pertanyaan dievaluasi dalam {r['seconds']} detik.")
    st.markdown("**Sapuan ambang keyakinan** — bantu memilih ambang terbaik")
    theme.html_table(pd.DataFrame(evaluate.sweep()), max_height=320)
    with st.expander("Rincian per pertanyaan"):
        theme.html_table(pd.DataFrame(r["rows"]), max_height=420)
        theme.html_table(pd.DataFrame(r["neg_rows"]), max_height=320)
