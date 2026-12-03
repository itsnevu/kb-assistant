"""Gerbang password admin. Hash SHA-256 disimpan di config lokal."""
from __future__ import annotations

import hmac
import time
import uuid

from core import config

_attempts: dict[str, list[float]] = {}
MAX_ATTEMPTS = 5          # per pengunjung (sesi browser) per jendela
GLOBAL_MAX = 20           # rem brute-force lintas semua pengunjung per jendela
WINDOW_S = 300
_GLOBAL = "__global__"


def _recent(key: str, now: float) -> list[float]:
    return [t for t in _attempts.get(key, []) if now - t < WINDOW_S]


def verify(password: str, cfg: dict | None = None, client: str = "local") -> tuple[bool, str]:
    cfg = cfg or config.load_config()
    now = time.time()
    mine, everyone = _recent(client, now), _recent(_GLOBAL, now)
    if len(mine) >= MAX_ATTEMPTS or len(everyone) >= GLOBAL_MAX:
        first = (mine if len(mine) >= MAX_ATTEMPTS else everyone)[0]
        return False, f"Terlalu banyak percobaan gagal. Coba lagi dalam {int(WINDOW_S - (now - first))} detik."
    ok = hmac.compare_digest(config.hash_password(password or ""), cfg.get("admin_hash", ""))
    if ok:
        _attempts.pop(client, None)
        return True, "Masuk sebagai admin."
    _attempts[client] = mine + [now]
    _attempts[_GLOBAL] = everyone + [now]
    return False, f"Password salah ({MAX_ATTEMPTS - len(mine) - 1} percobaan tersisa)."


def change_password(old: str, new: str) -> tuple[bool, str]:
    cfg = config.load_config()
    if not hmac.compare_digest(config.hash_password(old or ""), cfg["admin_hash"]):
        return False, "Password lama salah."
    if len(new or "") < 8:
        return False, "Password baru minimal 8 karakter."
    config.update_config(admin_hash=config.hash_password(new))
    return True, "Password admin diperbarui."


# --- helper Streamlit (diimpor lazily agar core tetap bisa dipakai tanpa Streamlit)
def is_admin() -> bool:
    import streamlit as st
    return bool(st.session_state.get("is_admin"))


def login_form(key: str = "login") -> bool:
    """Tampilkan form login bila belum admin. Return True jika sudah admin."""
    import streamlit as st
    if is_admin():
        return True
    with st.form(key, border=True):
        st.markdown("**🔒 Area admin** — masukkan password admin untuk mengelola dokumen, backup, dan log.")
        pw = st.text_input("Password admin", type="password", key=f"{key}_pw")
        if st.form_submit_button("Masuk", type="primary"):
            # Batas per sesi browser (bukan per form): semua form login berbagi satu penghitung.
            client = st.session_state.setdefault("_client_id", uuid.uuid4().hex)
            ok, msg = verify(pw, client=client)
            if ok:
                st.session_state["is_admin"] = True
                st.toast(msg, icon="✅")
                st.rerun()
            else:
                st.error(msg)
    if uses_default_password():
        st.caption("Akun demo: password `admin123`. ⚠️ Ganti di Settings sebelum aplikasi dipakai publik.")
    return False


def uses_default_password(cfg: dict | None = None) -> bool:
    cfg = cfg or config.load_config()
    return hmac.compare_digest(cfg.get("admin_hash", ""), config.hash_password(config.DEFAULT_ADMIN_PASSWORD))
