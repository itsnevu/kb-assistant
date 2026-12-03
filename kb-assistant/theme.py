"""Design system: token warna (slate + aksen indigo), Inter, radius 10px, grid 8px, komponen HTML kecil."""
from __future__ import annotations

import html

import streamlit as st

TOKENS = {
    "dark": {
        "bg": "#0b1220", "surface": "#111a2e", "surface2": "#17223a", "border": "#25324d", "text": "#e5e9f0",
        "muted": "#9aa7bd", "accent": "#818cf8", "accent_strong": "#6366f1", "accent_soft": "rgba(129,140,248,.14)",
        "on_accent": "#ffffff", "ok": "#34d399", "ok_soft": "rgba(52,211,153,.14)", "warn": "#fbbf24",
        "warn_soft": "rgba(251,191,36,.14)", "err": "#f87171", "err_soft": "rgba(248,113,113,.14)",
        "mark": "rgba(129,140,248,.30)", "shadow": "0 8px 24px rgba(0,0,0,.35)", "input": "#0f1830",
    },
    "light": {
        "bg": "#f8fafc", "surface": "#ffffff", "surface2": "#f1f5f9", "border": "#e2e8f0", "text": "#0f172a",
        "muted": "#475569", "accent": "#4f46e5", "accent_strong": "#4338ca", "accent_soft": "rgba(79,70,229,.09)",
        "on_accent": "#ffffff", "ok": "#047857", "ok_soft": "rgba(4,120,87,.10)", "warn": "#b45309",
        "warn_soft": "rgba(180,83,9,.10)", "err": "#b91c1c", "err_soft": "rgba(185,28,28,.09)",
        "mark": "rgba(79,70,229,.18)", "shadow": "0 8px 24px rgba(15,23,42,.08)", "input": "#ffffff",
    },
}


def current_theme() -> str:
    return st.session_state.get("theme", "dark")


def inject_css(theme: str) -> None:
    t = TOKENS[theme]
    v = "\n".join(f"  --{k.replace('_', '-')}: {val};" for k, val in t.items())
    st.markdown(
        f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root {{
{v}
  --radius: 10px;
}}
html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif !important;
}}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{ background: var(--bg) !important; color: var(--text); }}
[data-testid="stHeader"] {{ border-bottom: 1px solid var(--border); }}
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"], [data-testid="stToolbarActions"] {{ display: none !important; }}
[data-testid="stSidebarHeader"] img, [data-testid="stSidebarLogo"], [data-testid="stHeaderLogo"] {{ height: 40px !important; width: auto !important; max-width: 230px !important; }}
[data-testid="stSidebarNav"] span[data-testid="stIconMaterial"] {{ color: var(--muted) !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span[data-testid="stIconMaterial"] {{ color: var(--accent) !important; }}
.block-container {{ max-width: 1100px; padding-top: 3.5rem; padding-bottom: 4rem; }}
p, li, label, span, h1, h2, h3, h4, h5, .stMarkdown, [data-testid="stWidgetLabel"] p {{ color: var(--text); }}
h1 {{ font-size: 1.6rem !important; font-weight: 700 !important; letter-spacing: -.01em; }}
h2 {{ font-size: 1.25rem !important; font-weight: 600 !important; }}
h3 {{ font-size: 1.05rem !important; font-weight: 600 !important; }}
[data-testid="stCaptionContainer"], .stCaption, small {{ color: var(--muted) !important; }}
a {{ color: var(--accent) !important; }}

/* Sidebar 280px */
section[data-testid="stSidebar"] {{ background: var(--surface) !important; border-right: 1px solid var(--border); }}
@media (min-width: 768px) {{
  section[data-testid="stSidebar"][data-collapsed="false"] {{ width: 280px !important; min-width: 280px !important; }}
}}
@media (max-width: 767px) {{
  .block-container {{ padding-left: 16px !important; padding-right: 16px !important; padding-top: 3rem; }}
  h1 {{ font-size: 1.35rem !important; }}
  [data-testid="stMetric"] {{ padding: 12px; }}
}}
section[data-testid="stSidebar"] * {{ color: var(--text); }}
[data-testid="stSidebarNav"] a {{ border-radius: var(--radius); min-height: 40px; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: var(--accent-soft) !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: var(--accent) !important; font-weight: 600; }}

/* Input */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, [data-baseweb="base-input"],
.stTextInput input, .stTextArea textarea, .stNumberInput input, .stDateInput input {{
  background: var(--input) !important; color: var(--text) !important; border-color: var(--border) !important; border-radius: var(--radius) !important;
}}
[data-baseweb="select"] div, [data-baseweb="input"] > div, [data-testid="stDateInput"] div[data-baseweb="input"] {{
  background-color: var(--input) !important; color: var(--text) !important;
}}
.stSelectbox div, .stMultiSelect div, [data-testid="stChatInput"] div {{ background-color: transparent; }}
.stSelectbox [data-baseweb="select"] > div, .stMultiSelect [data-baseweb="select"] > div, [data-testid="stChatInput"] > div {{
  background-color: var(--input) !important; border: 1px solid var(--border) !important; border-radius: var(--radius) !important;
}}
[data-testid="stRadioOption"]:has(input:not(:checked)) > div > div:first-child {{ background-color: var(--border) !important; }}
.stSelectbox [data-baseweb="select"] *, .stMultiSelect [data-baseweb="select"] input, [data-baseweb="select"] [title] {{ color: var(--text) !important; }}
/* Streamlit >= 1.6x: widget berbasis react-aria (combobox, date) */
[data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], [data-testid="stNumberInputContainer"], [data-testid="stTextAreaRootElement"] {{
  background-color: var(--input) !important; border: 1px solid var(--border) !important; border-radius: var(--radius) !important;
}}
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stDateInputField"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within,
[data-testid="stSelectbox"] [role="group"]:focus-within {{ border-color: var(--accent) !important; }}
[data-testid="stDateInputField"] [role="group"], [data-testid="stDateInputField"] input {{ border: none !important; }}
[data-testid="stDateInputField"] button {{ background: transparent !important; color: var(--muted) !important; }}
[data-testid="stTextInputField"]::placeholder, textarea::placeholder {{ color: var(--muted) !important; opacity: .8; }}
[data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"], [data-testid="stDateInput"] [role="group"] {{
  background-color: var(--input) !important; border: 1px solid var(--border) !important; border-radius: var(--radius) !important;
}}
[data-testid="stSelectbox"] input, [data-testid="stMultiSelect"] input, [data-testid="stDateInput"] input,
[data-testid="stDateInput"] [role="group"] * {{ color: var(--text) !important; }}
[data-testid="stSelectbox"] button svg, [data-testid="stMultiSelect"] button svg {{ color: var(--muted) !important; fill: var(--muted) !important; }}
[role="listbox"], [role="dialog"] [role="grid"] {{ background-color: var(--surface) !important; border: 1px solid var(--border); border-radius: var(--radius); }}
[role="listbox"] [role="option"] {{ color: var(--text) !important; }}
[role="listbox"] [role="option"][data-focused="true"], [role="listbox"] [role="option"]:hover {{ background-color: var(--accent-soft) !important; }}
[data-baseweb="select"] svg, [data-testid="stDateInput"] svg {{ color: var(--muted) !important; fill: var(--muted) !important; }}
[data-baseweb="calendar"], [data-baseweb="calendar"] div, [data-baseweb="datepicker"] {{ background: var(--surface) !important; color: var(--text) !important; }}
[data-baseweb="popover"] ul, [data-baseweb="menu"] {{ background: var(--surface) !important; }}
[data-baseweb="popover"] li {{ color: var(--text) !important; }}
[data-baseweb="tag"] {{ background: var(--accent-soft) !important; }}
[data-baseweb="tag"] span {{ color: var(--accent) !important; }}
[data-testid="stFileUploaderDropzone"] {{ background: var(--surface2) !important; border: 1px dashed var(--border) !important; border-radius: var(--radius); }}
[data-testid="stChatInput"], [data-testid="stChatInput"] textarea {{ background: var(--input) !important; color: var(--text) !important; }}
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {{ background: var(--bg) !important; }}

/* Tombol: target klik >= 40px, fokus terlihat */
.stButton button, .stDownloadButton button, .stFormSubmitButton button, [data-testid="stPageLink"] a, .stLinkButton a {{
  min-height: 40px; border-radius: var(--radius) !important; border: 1px solid var(--border) !important;
  background: var(--surface2) !important; color: var(--text) !important; font-weight: 500; transition: border-color .15s, background .15s;
}}
.stButton button:hover, .stDownloadButton button:hover, .stFormSubmitButton button:hover {{ border-color: var(--accent) !important; }}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"], .stDownloadButton button[kind="primary"] {{
  background: var(--accent-strong) !important; border-color: var(--accent-strong) !important; color: var(--on-accent) !important;
}}
.stButton button[kind="primary"] p, .stFormSubmitButton button[kind="primaryFormSubmit"] p {{ color: var(--on-accent) !important; }}
.stButton button[kind="tertiary"] {{ background: transparent !important; border: none !important; color: var(--accent) !important; }}
*:focus-visible {{ outline: 2px solid var(--accent) !important; outline-offset: 2px !important; }}

/* Kontainer, tab, expander, metric */
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"] details, [data-testid="stForm"] {{
  border: 1px solid var(--border) !important; border-radius: var(--radius) !important; background: var(--surface);
}}
[data-testid="stExpander"] summary {{ color: var(--text) !important; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 8px; border-bottom: 1px solid var(--border); }}
.stTabs [data-baseweb="tab"] {{ min-height: 40px; color: var(--muted); }}
.stTabs [aria-selected="true"] {{ color: var(--accent) !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: var(--accent) !important; }}
[data-testid="stMetric"] {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; }}
[data-testid="stMetricValue"] {{ font-weight: 700; color: var(--text); }}
[data-testid="stMetricLabel"] p {{ color: var(--muted) !important; }}
[data-testid="stChatMessage"] {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; }}
[role="dialog"] {{ background: var(--surface) !important; border-radius: var(--radius) !important; box-shadow: var(--shadow); }}
[data-testid="stAlert"] {{ border-radius: var(--radius); }}
[data-testid="stToast"] {{ background: var(--surface) !important; border: 1px solid var(--border); box-shadow: var(--shadow); }}
code {{ color: var(--accent) !important; background: var(--accent-soft) !important; }}
blockquote {{ border-left: 3px solid var(--accent) !important; color: var(--text); background: var(--surface2); border-radius: 0 var(--radius) var(--radius) 0; padding: 8px 16px !important; }}
hr {{ border-color: var(--border) !important; }}

/* Komponen kustom */
.kb-chip {{ display:inline-flex; align-items:center; gap:4px; padding:2px 10px; border-radius:999px; font-size:.78rem; font-weight:500;
  border:1px solid var(--border); background: var(--surface2); color: var(--muted); margin: 0 6px 6px 0; line-height:1.6; }}
.kb-chip.warn {{ background: var(--warn-soft); color: var(--warn); border-color: transparent; }}
.kb-chip.ok {{ background: var(--ok-soft); color: var(--ok); border-color: transparent; }}
.kb-chip.err {{ background: var(--err-soft); color: var(--err); border-color: transparent; }}
.kb-chip.cat {{ background: var(--accent-soft); color: var(--accent); border-color: transparent; }}
.kb-badge {{ display:inline-flex; align-items:center; gap:6px; padding:2px 10px; border-radius:999px; font-size:.78rem; font-weight:600; }}
.kb-badge.high {{ background: var(--ok-soft); color: var(--ok); }}
.kb-badge.mid {{ background: var(--accent-soft); color: var(--accent); }}
.kb-badge.low {{ background: var(--warn-soft); color: var(--warn); }}
.kb-badge.none {{ background: var(--err-soft); color: var(--err); }}
.kb-meta {{ color: var(--muted); font-size: .8rem; }}
.kb-card-title {{ font-weight: 600; font-size: 1rem; margin-bottom: 4px; color: var(--text); }}
.kb-preview {{ color: var(--muted); font-size: .86rem; line-height: 1.5; }}
.kb-empty {{ text-align:center; padding: 48px 24px; border: 1px dashed var(--border); border-radius: var(--radius); background: var(--surface); }}
.kb-empty .icon {{ font-size: 2.2rem; }}
.kb-empty h3 {{ margin: 8px 0 !important; }}
.kb-empty p {{ color: var(--muted) !important; max-width: 560px; margin: 0 auto 8px; }}
.kb-doc {{ white-space: pre-wrap; font-size: .88rem; line-height: 1.6; background: var(--surface2); border:1px solid var(--border);
  border-radius: var(--radius); padding: 16px; max-height: 460px; overflow-y: auto; color: var(--text); }}
.kb-doc mark, .kb-snippet mark {{ background: var(--mark); color: var(--text); border-radius: 4px; padding: 0 2px; }}
.kb-snippet {{ border-left: 3px solid var(--accent); background: var(--accent-soft); padding: 8px 16px; border-radius: 0 var(--radius) var(--radius) 0;
  font-size: .88rem; white-space: pre-wrap; color: var(--text); }}
.kb-skel {{ height: 14px; border-radius: 6px; margin: 8px 0; background: linear-gradient(90deg, var(--surface2) 25%, var(--border) 50%, var(--surface2) 75%);
  background-size: 200% 100%; animation: kbshimmer 1.2s infinite; }}
@keyframes kbshimmer {{ 0% {{ background-position: 200% 0; }} 100% {{ background-position: -200% 0; }} }}
.kb-side-stat {{ display:flex; justify-content:space-between; font-size:.82rem; padding: 4px 0; color: var(--muted); }}
.kb-side-stat b {{ color: var(--text); }}
.kb-dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }}
.kb-dot.ok {{ background: var(--ok); }} .kb-dot.warn {{ background: var(--warn); }} .kb-dot.err {{ background: var(--err); }}
.kb-table-wrap {{ overflow:auto; border:1px solid var(--border); border-radius: var(--radius); background: var(--surface); }}
.kb-table {{ width:100%; border-collapse: collapse; font-size:.85rem; }}
.kb-table th {{ position: sticky; top: 0; background: var(--surface2); color: var(--muted); font-weight:600; text-align:left; padding:8px 12px; border-bottom:1px solid var(--border); white-space:nowrap; }}
.kb-table td {{ padding:8px 12px; border-bottom:1px solid var(--border); color: var(--text); vertical-align: top; }}
.kb-table tr:hover td {{ background: var(--accent-soft); }}
.kb-bar {{ display:inline-block; width:64px; height:6px; border-radius:3px; background: var(--surface2); margin-right:8px; vertical-align:middle; overflow:hidden; }}
.kb-bar span {{ display:block; height:100%; background: var(--accent); }}
[data-testid="stMetricDelta"] {{ background: var(--surface2) !important; color: var(--muted) !important; }}
[data-testid="stMetricDelta"] svg {{ fill: var(--muted) !important; }}
[data-testid="stTooltipIcon"] svg, [data-testid="stTooltipHoverTarget"] svg {{ stroke: var(--muted) !important; color: var(--muted) !important; }}
.kb-brand {{ font-weight:700; font-size:1.05rem; color: var(--text); }}
.kb-brand span {{ color: var(--accent); }}
</style>""",
        unsafe_allow_html=True,
    )


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def safe_md(s: str) -> str:
    """Netralkan gambar Markdown (![..](url)) agar isi dokumen/LLM tidak memuat gambar dari server luar (pelacakan)."""
    import re

    return re.sub(r"!\[([^\]]*)\]\(([^)]*)\)", r"🖼️ [\1](\2)", s or "")


def js_string(s: str) -> str:
    """Literal string JavaScript yang aman disisipkan di dalam <script> (tidak bisa menutup tag script)."""
    import json

    return json.dumps(s).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def esc_block(s) -> str:
    """Escape untuk blok HTML multi-baris: newline -> <br> agar Markdown tidak memecah blok."""
    return esc(s).replace("\n", "<br>")


def chip(text: str, kind: str = "") -> str:
    return f'<span class="kb-chip {kind}">{esc(text)}</span>'


def chips(category: str, tags: list[str]) -> str:
    return chip(category, "cat") + "".join(chip("#" + t) for t in tags)


def badge(label: str, level: str, value: float | None = None) -> str:
    extra = f" · {value:.2f}" if value is not None else ""
    return f'<span class="kb-badge {level}" role="status" aria-label="Keyakinan {esc(label)}">● Keyakinan {esc(label)}{extra}</span>'


def empty_state(icon: str, title: str, body: str) -> None:
    st.markdown(f'<div class="kb-empty"><div class="icon" aria-hidden="true">{icon}</div><h3>{esc(title)}</h3><p>{esc(body)}</p></div>',
                unsafe_allow_html=True)


def skeleton(lines: int = 3) -> str:
    widths = [92, 78, 85, 60, 70]
    return "".join(f'<div class="kb-skel" style="width:{widths[i % len(widths)]}%"></div>' for i in range(lines))


def go(page: str) -> None:
    """Pindah halaman berdasarkan nama ('capture', 'library', ...)."""
    st.switch_page(st.session_state["_pages"][page])


def flash(msg: str, icon: str = "✅") -> None:
    """Toast yang bertahan melewati st.rerun()."""
    st.session_state.setdefault("_flash", []).append((msg, icon))


def show_flash() -> None:
    for msg, icon in st.session_state.pop("_flash", []):
        st.toast(msg, icon=icon)


# ------------------------------------------------------------------ grafik & tabel yang mengikuti tema
def bar_chart(df, label_col: str, value_cols: list[str], colors: list[str] | None = None, horizontal: bool = False,
              height: int = 260) -> None:
    """Bar chart Altair dengan warna token (tidak bergantung tema bawaan Streamlit)."""
    import altair as alt

    t = TOKENS[current_theme()]
    colors = colors or [t["accent_strong"]]
    long = df.melt(id_vars=[label_col], value_vars=value_cols, var_name="Seri", value_name="Nilai")
    lab = alt.X(f"{label_col}:N", sort=None, title=None) if not horizontal else alt.Y(f"{label_col}:N", sort="-x", title=None)
    val = alt.Y("Nilai:Q", title=None, stack=True) if not horizontal else alt.X("Nilai:Q", title=None)
    enc = {"x": lab, "y": val} if not horizontal else {"y": lab, "x": val}
    chart = (
        alt.Chart(long).mark_bar(cornerRadius=4)
        .encode(**enc, color=alt.Color("Seri:N", scale=alt.Scale(domain=value_cols, range=colors),
                                       legend=alt.Legend(orient="bottom", title=None) if len(value_cols) > 1 else None),
                tooltip=[label_col, "Seri", "Nilai"])
        .properties(height=height, background="transparent")
        .configure_view(stroke=None)
        .configure_axis(labelColor=t["muted"], domainColor=t["border"], gridColor=t["border"], tickColor=t["border"],
                        labelFont="Inter", labelFontSize=12, labelLimit=150)
        .configure_legend(labelColor=t["text"], labelFont="Inter")
    )
    st.altair_chart(chart, width="stretch", theme=None)


def html_table(df, max_height: int = 420, bars: dict | None = None) -> None:
    """Tabel HTML read-only yang mengikuti token tema. bars: {kolom: maks} → tampil sebagai bar progres."""
    bars = bars or {}
    head = "".join(f"<th scope='col'>{esc(c)}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in bars and v is not None and v == v:
                pct = max(0.0, min(1.0, float(v) / bars[c])) * 100
                cells.append(f"<td><div class='kb-bar'><span style='width:{pct:.0f}%'></span></div>{float(v):.2f}</td>")
            else:
                cells.append(f"<td>{esc('' if v is None or v != v else v)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(f"<div class='kb-table-wrap' style='max-height:{max_height}px' tabindex='0'><table class='kb-table'><thead><tr>{head}</tr></thead>"
                f"<tbody>{''.join(rows)}</tbody></table></div>", unsafe_allow_html=True)
