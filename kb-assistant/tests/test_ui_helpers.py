import json

import theme


def test_js_string_cannot_break_out_of_script():
    text = 'Isi </script><script>alert(1)</script> & "kutip"\nbaris'
    out = theme.js_string(text)
    assert "</script>" not in out and "<" not in out and ">" not in out
    assert json.loads(out) == text


def test_html_escaping_helpers():
    assert theme.esc("<b>x</b>") == "&lt;b&gt;x&lt;/b&gt;"
    assert theme.esc_block("a\n<i>") == "a<br>&lt;i&gt;"
    assert "kb-chip cat" in theme.chips("HR", ["cuti"]) and "#cuti" in theme.chips("HR", ["cuti"])


def test_safe_md_neutralizes_remote_images():
    out = theme.safe_md("Lihat ![logo](http://pelacak.example/p.gif) dan [tautan](http://a.b).")
    assert "![" not in out and "🖼️ [logo](http://pelacak.example/p.gif)" in out
    assert "[tautan](http://a.b)" in out
    assert theme.safe_md(None) == ""
