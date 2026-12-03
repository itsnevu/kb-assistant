"""KB Assistant — Knowledge Retrieval Assistant (entry, routing, layout global)."""
from __future__ import annotations

import os

import streamlit as st

import theme
from core import config, index, providers, store
from views import capture, chat, dashboard, health, library, logs, settings

st.set_page_config(page_title="KB Assistant", page_icon="📚", layout="wide", initial_sidebar_state="auto")

cfg = config.load_config()


@st.cache_resource(show_spinner="Menyiapkan dokumen contoh…")
def _autoseed() -> bool:
    """KB_AUTOSEED=1 (mis. di Streamlit Cloud / HF Spaces yang disk-nya kosong saat start): muat 12 dokumen contoh sekali."""
    marker = config.data_dir() / ".seeded"
    if os.environ.get("KB_AUTOSEED") != "1" or marker.exists():
        return False
    s = store.stats()
    if s["documents"] == 0 and s["trash"] == 0:
        from scripts import seed

        seed.load()
        index.refresh()
    marker.write_text(store.now(), encoding="utf-8")
    return True


_autoseed()
if "theme" not in st.session_state:
    # ?theme=light|dark mempertahankan pilihan tema saat halaman dimuat ulang
    qp = st.query_params.get("theme")
    st.session_state["theme"] = qp if qp in ("dark", "light") else cfg["theme"]
if st.session_state["theme"] != cfg["theme"]:
    if st.query_params.get("theme") != st.session_state["theme"]:  # tulis hanya bila berubah (hindari rerun berulang)
        st.query_params["theme"] = st.session_state["theme"]
elif "theme" in st.query_params:
    del st.query_params["theme"]
theme.inject_css(st.session_state["theme"])

pages = {
    "dashboard": st.Page(dashboard.render, title="Dashboard", icon=":material/space_dashboard:", default=True),
    "chat": st.Page(chat.render, title="Chat", icon=":material/forum:", url_path="chat"),
    "capture": st.Page(capture.render, title="Capture", icon=":material/add_circle:", url_path="capture"),
    "library": st.Page(library.render, title="Library", icon=":material/library_books:", url_path="library"),
    "logs": st.Page(logs.render, title="Log", icon=":material/receipt_long:", url_path="log"),
    "settings": st.Page(settings.render, title="Settings", icon=":material/tune:", url_path="settings"),
    "health": st.Page(health.render, title="Health", icon=":material/monitor_heart:", url_path="health"),
}
st.session_state["_pages"] = pages
nav = st.navigation(list(pages.values()), position="sidebar")

st.logo(str(config.ROOT / "assets" / f"logo-{st.session_state['theme']}.svg"), size="large")

with st.sidebar:
    st.caption("Knowledge Retrieval Assistant")
    s = store.stats()
    ist = index.stats()
    st.markdown(
        f'<div class="kb-side-stat"><span>Dokumen</span><b>{s["documents"]}</b></div>'
        f'<div class="kb-side-stat"><span>Chunk terindeks</span><b>{ist["chunks"]}</b></div>'
        f'<div class="kb-side-stat"><span>Kueri tercatat</span><b>{s["queries"]}</b></div>',
        unsafe_allow_html=True,
    )
    p = providers.get(cfg["provider"])
    if p.is_configured(cfg):
        st.markdown(f'<div class="kb-side-stat"><span><i class="kb-dot ok"></i>LLM: {theme.esc(p.name)}</span></div>'
                    f'<div class="kb-meta">{theme.esc(cfg["model"])}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="kb-side-stat"><span><i class="kb-dot warn"></i>Mode ekstraktif (tanpa API key)</span></div>',
                    unsafe_allow_html=True)
    if s["documents"] and ist["stale"]:
        st.markdown('<div class="kb-side-stat"><span><i class="kb-dot err"></i>Indeks perlu diperbarui</span></div>', unsafe_allow_html=True)
    light = st.toggle("Tema terang", value=st.session_state["theme"] == "light", key="theme_toggle",
                      help="Ganti tema untuk sesi ini. Tema default diatur di Settings.")
    want = "light" if light else "dark"
    if want != st.session_state["theme"]:
        st.session_state["theme"] = want
        st.rerun()
    if st.session_state.get("is_admin"):
        if st.button("Keluar admin", width="stretch"):
            st.session_state["is_admin"] = False
            st.rerun()

theme.show_flash()
nav.run()
