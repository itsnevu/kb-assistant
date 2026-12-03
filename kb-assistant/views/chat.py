from __future__ import annotations

from datetime import date

import streamlit as st

import theme
from core import answer, config, index, retrieve, store


# ------------------------------------------------------------------ helpers
def _session_id() -> str:
    sid = st.session_state.get("session_id")
    if sid and store.get_session(sid):
        return sid
    sessions = store.list_sessions()
    sid = sessions[0]["id"] if sessions else store.create_session()["id"]
    st.session_state["session_id"] = sid
    return sid


def _copy_button(text: str, key: str) -> None:
    t = theme.TOKENS[theme.current_theme()]
    # Teks jawaban bisa berisi isi dokumen/LLM: escape '<', '>' dan '&' agar tidak bisa menutup <script> (anti-XSS).
    safe = theme.js_string(text)
    st.iframe(
        f"""<body style="margin:0;background:transparent"><button id="b" aria-label="Salin jawaban" style="height:40px;box-sizing:border-box;width:100%;border-radius:10px;cursor:pointer;
        border:1px solid {t['border']};background:{t['surface2']};color:{t['text']};font:500 14px Inter,system-ui,sans-serif;display:flex;align-items:center;justify-content:center;gap:8px"><svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M9 18q-.825 0-1.412-.587T7 16V4q0-.825.588-1.412T9 2h9q.825 0 1.413.588T20 4v12q0 .825-.587 1.413T18 18zm0-2h9V4H9zm-4 6q-.825 0-1.412-.587T3 20V6h2v14h11v2z"/></svg><span id="t">Salin</span></button>
        <script>
        const txt = {safe};
        const b = document.getElementById('b');
        b.onclick = async () => {{
          let ok = false;
          try {{ await navigator.clipboard.writeText(txt); ok = true; }} catch (e) {{
            const ta = document.createElement('textarea'); ta.value = txt; document.body.appendChild(ta); ta.select();
            try {{ ok = document.execCommand('copy'); }} catch (e2) {{}} ta.remove();
          }}
          const t = document.getElementById('t');
          t.textContent = ok ? 'Tersalin ✓' : 'Gagal menyalin';
          setTimeout(() => t.textContent = 'Salin', 1800);
        }};
        </script></body>""",
        height=40,
    )


def _save_feedback(mid: str) -> None:
    val = st.session_state.get(f"fb_{mid}")
    if val is not None:
        store.set_feedback(mid, 1 if val == 1 else 0)
        st.toast("Terima kasih, feedback tersimpan.", icon="🙏")


def _highlight(content: str, start: int, end: int) -> str:
    if 0 <= start < end <= len(content):
        return (theme.esc_block(content[:start]) + "<mark id='kb-hit'>" + theme.esc_block(content[start:end]) + "</mark>"
                + theme.esc_block(content[end:]))
    return theme.esc_block(content)


def _source_panel(cfg: dict) -> None:
    cit = st.session_state.get("source")
    if not cit:
        return
    doc = store.get_document(cit["doc_id"])
    with st.container(border=True):
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"**[{cit['label']}] Sumber**")
        if c2.button("✕", key="close_src", help="Tutup panel sumber"):
            st.session_state.pop("source", None)
            st.rerun()
        if not doc:
            st.error("Dokumen sumber sudah dihapus permanen.")
            return
        if doc["deleted_at"]:
            st.warning("Dokumen ini sudah dipindahkan ke Trash.")
        st.markdown(f"<div class='kb-card-title'>{theme.esc(doc['title'])}</div>{theme.chips(doc['category'], doc['tags'])}",
                    unsafe_allow_html=True)
        st.markdown(f"<div class='kb-meta'>Pemilik: {theme.esc(doc['owner'] or '—')} · Sumber: {theme.esc(doc['source'] or '—')}<br>"
                    f"Versi {doc['version']} · diperbarui {doc['updated_at'][:10]} · skor relevansi {cit['score']:.3f}</div>",
                    unsafe_allow_html=True)
        st.markdown("**Potongan yang dikutip**")
        st.markdown(f"<div class='kb-snippet'><mark>{theme.esc_block(cit['snippet'])}</mark></div>", unsafe_allow_html=True)
        st.markdown("**Dokumen lengkap** <span class='kb-meta'>(bagian dikutip disorot)</span>", unsafe_allow_html=True)
        st.markdown(f"<div class='kb-doc' tabindex='0' aria-label='Isi dokumen lengkap'>{_highlight(doc['content'], cit.get('start', -1), cit.get('end', -1))}</div>",
                    unsafe_allow_html=True)
        if st.button("📂 Buka di Library", key="open_in_lib", width="stretch"):
            st.session_state["open_doc"] = doc["id"]
            theme.go("library")


def _save_faq(question: str, m: dict) -> None:
    try:
        doc = answer.save_as_faq(question, m)
        theme.flash(f"Disimpan sebagai dokumen \"{doc['title'][:60]}\" (kategori FAQ) dan langsung terindeks", "💾")
    except store.DuplicateError:
        theme.flash("FAQ untuk jawaban ini sudah ada di knowledge base.", "ℹ️")
    except store.StoreError as e:
        theme.flash(str(e), "⚠️")


def _render_assistant(m: dict, cfg: dict, is_last: bool, question: str = "") -> None:
    extra = m.get("extra") or {}
    st.markdown(theme.safe_md(m["content"]))
    mode = extra.get("mode")
    if mode in ("llm", "extractive"):
        label, level = retrieve.confidence_label(m["confidence"] or 0, cfg["threshold"])
    else:
        label, level = "Tidak ditemukan", "none"
    mode_txt = {"llm": "LLM", "extractive": "Ekstraktif", "not_found": "Tidak ada di KB", "llm_not_found": "LLM · tidak ada di KB"}.get(mode, mode or "-")
    st.markdown(f"{theme.badge(label, level, m['confidence'] or 0)} <span class='kb-meta'>&nbsp;{mode_txt} · {theme.esc(m['provider'])} · "
                f"{(m['latency_ms'] or 0) / 1000:.2f} dtk</span>", unsafe_allow_html=True)
    if m["citations"]:
        st.caption("Sitasi — klik untuk melihat sumber:")
        # Satu chip per dokumen: [S1] [S2] Judul. Klik membuka potongan terbaik (yang dikutip lebih dulu).
        cited = [c for c in m["citations"] if c.get("cited")]
        shown = cited or m["citations"]          # bila model tidak menandai sitasi, tampilkan semua
        groups: dict[str, list[dict]] = {}
        for c in shown:
            groups.setdefault(c["doc_id"], []).append(c)
        extra_n = len(m["citations"]) - len(shown)
        narrow = bool(st.session_state.get("source"))          # panel sumber terbuka → kolom chat lebih sempit
        cols = st.columns(2 if narrow else 3)
        for i, cs in enumerate(groups.values()):
            best = sorted(cs, key=lambda c: (not c.get("cited"), -c["score"]))[0]
            labels = " ".join(f"[{c['label']}]" for c in cs)
            lim = 22 if narrow else 30
            title = best["title"] if len(best["title"]) <= lim else best["title"][:lim - 1].rstrip() + "…"
            tip = f"{best['title']} · {len(cs)} potongan · skor tertinggi {max(c['score'] for c in cs):.3f}"
            if cols[i % len(cols)].button(f"{labels} {title}", key=f"cit_{m['id']}_{best['label']}", help=tip,
                                          width="stretch", type="primary" if any(c.get("cited") for c in cs) else "secondary"):
                st.session_state["source"] = best
                st.rerun()
        if extra_n:
            st.caption(f"+{extra_n} potongan lain ikut dipertimbangkan tetapi tidak dikutip.")
    a1, a2, a4, a3 = st.columns([1, 1.3, 1.6, 1.2])
    with a1:
        _copy_button(m["content"], m["id"])
    if is_last and a2.button("Ulangi", icon=":material/refresh:", key=f"regen_{m['id']}", width="stretch",
                             help="Hapus jawaban ini dan jawab ulang pertanyaan terakhir"):
        st.session_state["regen"] = m["id"]
        st.rerun()
    if mode in ("llm", "extractive") and question and a4.button(
            "Jadikan FAQ", icon=":material/bookmark_add:", key=f"faq_{m['id']}", width="stretch",
            help="Jadikan tanya-jawab terverifikasi ini dokumen FAQ baru di knowledge base"):
        _save_faq(question, m)
        st.rerun()
    with a3:
        fb = store.get_feedback(m["id"])
        key = f"fb_{m['id']}"
        if fb and key not in st.session_state:
            st.session_state[key] = 1 if fb["rating"] > 0 else 0
        st.feedback("thumbs", key=key, on_change=_save_feedback, args=(m["id"],))
    if mode == "not_found" and is_last:
        if st.button("Tambah dokumen tentang ini", icon=":material/add:", key=f"add_{m['id']}"):
            st.session_state["capture_hint"] = question or extra.get("rewritten") or ""
            theme.go("capture")
    if is_last and extra.get("followups"):
        st.caption("Pertanyaan lanjutan yang disarankan:")
        for i, q in enumerate(extra["followups"]):
            if st.button(q, key=f"fu_{m['id']}_{i}", type="tertiary"):
                st.session_state["pending_q"] = q
                st.rerun()


def _filters() -> dict:
    with st.expander("🔎 Filter & parameter pencarian", expanded=False):
        c1, c2 = st.columns(2)
        cats = c1.multiselect("Kategori", store.categories(), key="f_cats")
        tags = c2.multiselect("Tag", store.all_tags(), key="f_tags")
        c3, c4 = st.columns(2)
        use_date = c3.toggle("Filter tanggal pembaruan dokumen", key="f_use_date")
        rng = c4.date_input("Rentang tanggal", value=(date(2024, 1, 1), date.today()), key="f_dates", disabled=not use_date,
                            format="DD/MM/YYYY")
        cfg = st.session_state["_cfg"]
        c5, c6 = st.columns(2)
        st.session_state["_cfg"]["top_k"] = c5.slider("Top-k potongan", 1, 15, cfg["top_k"], key="f_topk")
        st.session_state["_cfg"]["threshold"] = c6.slider("Ambang keyakinan", 0.0, 0.6, float(cfg["threshold"]), 0.01, key="f_thr",
                                                          help="Di bawah ambang → dijawab 'belum ada di knowledge base'.")
    f = {}
    if cats:
        f["categories"] = cats
    if tags:
        f["tags"] = tags
    if use_date and isinstance(rng, (tuple, list)) and len(rng) == 2:
        f["date_from"], f["date_to"] = rng[0].isoformat(), rng[1].isoformat()
    return f


def _answer(question: str, sid: str, cfg: dict, filters: dict, history: list[dict]) -> None:
    with st.chat_message("assistant", avatar="📚"):
        ph = st.empty()
        ph.markdown(theme.skeleton(3), unsafe_allow_html=True)
        prep = answer.prepare(question, history, cfg, filters)
        if prep["index_rebuilt"]:
            st.toast("Indeks diperbarui otomatis sebelum pencarian.", icon="🔄")
        gen = answer.stream_answer(prep, history, cfg)
        first = next(gen, "")
        ph.empty()

        def _chain():
            yield theme.safe_md(first)
            for tok in gen:
                yield theme.safe_md(tok)
        st.write_stream(_chain())
    answer.finalize(prep, sid, history)
    if len([m for m in history if m["role"] == "user"]) == 0:
        store.update_session(sid, title=question[:60])


# ------------------------------------------------------------------ page
def render() -> None:
    cfg = config.load_config()
    # parameter pencarian per sesi browser (slider) menimpa default config
    base = st.session_state.get("_cfg") or {}
    st.session_state["_cfg"] = {**cfg, **{k: base[k] for k in ("top_k", "threshold") if k in base}}
    sid = _session_id()

    st.title("Chat")
    sessions = store.list_sessions()
    ids = [s["id"] for s in sessions]
    labels = {s["id"]: ("📌 " if s["pinned"] else "") + s["title"] for s in sessions}
    c1, c2, c3, c4 = st.columns([3.2, 1.1, 1.1, 1.1], vertical_alignment="bottom")
    sel_key = f"sess_sel_{sid}"
    if st.session_state.get(sel_key) not in ids:
        st.session_state[sel_key] = sid
    chosen = c1.selectbox("Sesi", ids, format_func=lambda i: labels[i], key=sel_key)
    if chosen != sid:
        st.session_state["session_id"] = chosen
        st.session_state.pop("source", None)
        st.rerun()
    if c2.button("Sesi baru", icon=":material/add_comment:", width="stretch"):
        st.session_state["session_id"] = store.create_session()["id"]
        st.session_state.pop("source", None)
        st.rerun()
    sess = store.get_session(sid)
    if c3.button("Lepas pin" if sess["pinned"] else "Pin", icon=":material/keep_off:" if sess["pinned"] else ":material/keep:",
                 width="stretch"):
        store.update_session(sid, pinned=not sess["pinned"])
        theme.flash("Sesi dilepas dari pin" if sess["pinned"] else "Sesi disematkan di atas")
        st.rerun()
    if c4.button("Hapus", icon=":material/delete:", width="stretch", help="Hapus sesi ini beserta riwayatnya"):
        _confirm_delete_session(sid, sess["title"])

    filters = _filters()
    cfg = st.session_state["_cfg"]

    if store.stats()["documents"] == 0:
        theme.empty_state("💬", "Belum ada dokumen untuk ditanyai",
                          "Tambahkan dokumen terlebih dahulu. Asisten hanya menjawab berdasarkan isi knowledge base.")
        if st.button("➕ Tambah dokumen pertama", type="primary"):
            theme.go("capture")
        return

    if index.is_stale():
        st.caption("ℹ️ Indeks akan diperbarui otomatis saat Anda bertanya.")

    has_src = bool(st.session_state.get("source"))
    chat_col, src_col = st.columns([1.55, 1]) if has_src else (st.container(), None)

    messages = store.list_messages(sid)

    # Regenerate: hapus jawaban terakhir lalu jawab ulang
    regen = st.session_state.pop("regen", None)
    pending = st.session_state.pop("pending_q", None)
    if regen and messages and messages[-1]["id"] == regen:
        store.delete_message(regen)
        messages = messages[:-1]
        last_user = next((m for m in reversed(messages) if m["role"] == "user"), None)
        if last_user:
            st.session_state["_regen_q"] = last_user["content"]

    with chat_col:
        if not messages:
            st.markdown("<div class='kb-meta'>Contoh pertanyaan:</div>", unsafe_allow_html=True)
            ex = ["Berapa hari cuti tahunan karyawan tetap?", "Berapa batas nilai pengadaan langsung?",
                  "Apa yang harus dilakukan jika laptop hilang?"]
            cols = st.columns(3)
            for i, q in enumerate(ex):
                if cols[i].button(q, key=f"ex_{i}", width="stretch"):
                    st.session_state["pending_q"] = q
                    st.rerun()
        last_asst = max((i for i, m in enumerate(messages) if m["role"] == "assistant"), default=-1)
        for i, m in enumerate(messages):
            with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "📚"):
                if m["role"] == "user":
                    st.markdown(theme.safe_md(m["content"]))
                else:
                    prev_q = next((x["content"] for x in reversed(messages[:i]) if x["role"] == "user"), "")
                    _render_assistant(m, cfg, is_last=(i == last_asst and i == len(messages) - 1), question=prev_q)

        regen_q = st.session_state.pop("_regen_q", None)
        if regen_q:
            _answer(regen_q, sid, cfg, filters, messages[:-1] if messages and messages[-1]["role"] == "user" else messages)
            st.rerun()

    if src_col is not None:
        with src_col:
            _source_panel(cfg)

    q = st.chat_input("Tanyakan sesuatu tentang dokumen internal…") or pending
    q = (q or "").strip()[:1000]
    if q:
        history = store.list_messages(sid)
        store.add_message(sid, "user", q)
        with chat_col:
            with st.chat_message("user", avatar="🧑"):
                st.markdown(q)
            _answer(q, sid, cfg, filters, history)
        st.rerun()


@st.dialog("Hapus sesi?")
def _confirm_delete_session(sid: str, title: str) -> None:
    st.write(f"Sesi **{title}** dan seluruh pesannya akan dihapus. Knowledge log tetap tersimpan.")
    c1, c2 = st.columns(2)
    if c1.button("Batal", width="stretch"):
        st.rerun()
    if c2.button("Hapus sesi", type="primary", width="stretch"):
        store.delete_session(sid)
        st.session_state.pop("session_id", None)
        st.session_state.pop("source", None)
        theme.flash("Sesi dihapus", "🗑️")
        st.rerun()
