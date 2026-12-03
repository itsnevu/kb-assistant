from __future__ import annotations

import streamlit as st

import theme
from core import auth, config, providers


def render() -> None:
    st.title("Settings")
    st.caption("Provider LLM, parameter retrieval, dan tema. Disimpan ke config lokal (data/config.json).")
    cfg = config.load_config()
    admin = auth.is_admin()
    if not admin:
        st.info("Anda bisa mencoba koneksi provider. Untuk **menyimpan** pengaturan, masuk sebagai admin di bawah.")

    with st.container(border=True):
        st.subheader("Provider LLM")
        keys = list(providers.PROVIDERS)
        pk = st.selectbox("Provider", keys, index=keys.index(cfg["provider"]) if cfg["provider"] in keys else 0,
                          format_func=lambda k: providers.PROVIDERS[k].name, key="s_provider")
        p = providers.PROVIDERS[pk]
        models = list(p.models)
        if cfg["model"] not in models and cfg["provider"] == pk and cfg["model"]:
            models.insert(0, cfg["model"])
        model = st.selectbox("Model", models or [""], index=models.index(cfg["model"]) if cfg["model"] in models else 0,
                             accept_new_options=True, key=f"s_model_{pk}", help="Pilih dari daftar atau ketik nama model lain.")
        base_url = cfg["custom_base_url"]
        if pk == "custom":
            base_url = st.text_input("Base URL (OpenAI-compatible, tanpa /chat/completions)", cfg["custom_base_url"],
                                     placeholder="https://api.contoh.com/v1", key="s_base")
        env_key = p.env_key and __import__("os").environ.get(p.env_key)
        if pk == "ollama":
            st.caption(f"Ollama tidak memerlukan API key. Server: `{p.resolved_base(cfg)}` (ubah lewat env OLLAMA_BASE_URL).")
            new_key = ""
        elif env_key:
            st.success(f"API key dibaca dari environment `{p.env_key}` (prioritas di atas config lokal).")
            new_key = ""
        else:
            saved = bool((cfg.get("api_keys") or {}).get(pk))
            new_key = st.text_input("API key", type="password", key=f"s_key_{pk}",
                                    placeholder="•••••• (tersimpan)" if saved else "tempel API key",
                                    help=f"Dapatkan gratis di {p.signup}. Kosongkan untuk mempertahankan key tersimpan." if p.signup else None)
            if p.signup:
                st.caption(f"Belum punya key? Daftar gratis: {p.signup}")
        tc1, tc2 = st.columns([1, 3])
        # Base URL bebas = server bisa diarahkan ke alamat internal (SSRF) → khusus admin.
        locked = pk == "custom" and not admin
        if locked:
            tc2.caption("🔒 Provider Custom memakai Base URL bebas, jadi hanya admin yang boleh mengujinya.")
        if tc1.button("🔌 Test koneksi", width="stretch", disabled=locked):
            trial = {**cfg, "custom_base_url": base_url, "api_keys": {**cfg["api_keys"], **({pk: new_key} if new_key else {})}}
            with st.spinner(f"Menghubungi {p.name}…"):
                r = providers.test_connection(pk, model, trial)
            (tc2.success if r["ok"] else tc2.error)(f"{'✅' if r['ok'] else '❌'} {r['message']} · {r['latency_ms']} ms")

    with st.container(border=True):
        st.subheader("Retrieval & jawaban")
        c1, c2, c3 = st.columns(3)
        temp = c1.slider("Temperature", 0.0, 1.0, float(cfg["temperature"]), 0.05, key="s_temp",
                         help="Rendah = jawaban lebih konsisten dan faktual.")
        top_k = c2.slider("Top-k potongan", 1, 15, int(cfg["top_k"]), key="s_topk")
        thr = c3.slider("Ambang keyakinan", 0.0, 0.6, float(cfg["threshold"]), 0.01, key="s_thr",
                        help="Skor hybrid minimal agar pertanyaan dianggap ada di knowledge base. Default 0,14.")
        rv = st.slider("Periode tinjauan dokumen (bulan)", 1, 36, int(cfg["review_months"]), key="s_review",
                       help="Dokumen yang tidak diperbarui/ditinjau selama periode ini ditandai 'Perlu ditinjau'.")
        th = st.radio("Tema default", ["dark", "light"], index=0 if cfg["theme"] == "dark" else 1, horizontal=True,
                      format_func=lambda x: "Gelap" if x == "dark" else "Terang", key="s_theme")

    if not auth.login_form("login_settings"):
        return
    if st.button("💾 Simpan pengaturan", type="primary"):
        keys_new = dict(cfg["api_keys"])
        if new_key:
            keys_new[pk] = new_key.strip()
        config.update_config(provider=pk, model=model or "", temperature=temp, top_k=top_k, threshold=thr, theme=th, review_months=rv,
                             custom_base_url=(base_url or "").strip(), api_keys=keys_new)
        st.session_state["theme"] = th
        st.session_state.pop("_cfg", None)
        theme.flash("Pengaturan disimpan ke config lokal")
        st.rerun()
    if cfg["api_keys"]:
        with st.expander("Hapus API key tersimpan"):
            for k in list(cfg["api_keys"]):
                if st.button(f"Hapus key {providers.PROVIDERS.get(k, providers.PROVIDERS['custom']).name}", key=f"rmk_{k}"):
                    ks = dict(cfg["api_keys"])
                    ks.pop(k, None)
                    config.update_config(api_keys=ks)
                    theme.flash("API key dihapus", "🗑️")
                    st.rerun()

    with st.container(border=True):
        st.subheader("Ganti password admin")
        with st.form("pw_form", clear_on_submit=True, border=False):
            old = st.text_input("Password lama", type="password")
            new = st.text_input("Password baru (min. 8 karakter)", type="password")
            new2 = st.text_input("Ulangi password baru", type="password")
            if st.form_submit_button("Ganti password"):
                if new != new2:
                    st.error("Konfirmasi password tidak cocok.")
                else:
                    ok, msg = auth.change_password(old, new)
                    (st.success if ok else st.error)(msg)
