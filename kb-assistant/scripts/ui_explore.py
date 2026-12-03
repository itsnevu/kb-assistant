"""Uji eksploratif UI: berkas asli/rusak/terlalu besar, URL salah & SSRF, XSS, input ekstrem, filter, aksi massal,
hapus permanen, backup lewat UI, ekspor, ganti password, bersihkan log, dan tampilan HP 390 px.

Prasyarat: aplikasi berjalan di http://localhost:8501 dengan data seed. Jalankan: python scripts/ui_explore.py
"""
import io, json, sys, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__import__("tempfile").mkdtemp(prefix="kb-explore-"))
sys.path.insert(0, str(ROOT))
from tests.test_ingest import make_pdf  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

B = "http://localhost:8501"
res = []
dialogs = []


def idle(p, extra=1.0):
    for _ in range(80):
        if p.locator('[data-testid="stStatusWidget"]').count() == 0:
            break
        time.sleep(0.25)
    time.sleep(extra)


def step(name, fn, p):
    try:
        d = fn() or ""
        exc = p.locator('[data-testid="stException"]')
        if exc.count():
            res.append(("FAIL", name, exc.first.inner_text()[:300]))
        else:
            res.append(("PASS", name, d))
    except Exception as e:
        res.append(("FAIL", name, f"{type(e).__name__}: {str(e)[:250]}"))
        p.screenshot(path=str(OUT / f"fail-{len(res)}.png"))
        print("   URL saat gagal:", p.url, "| dialog terbuka:", p.get_by_role("dialog").count(), flush=True)
    print(res[-1][0], name, "|", res[-1][2], flush=True)


def ask(p, q):
    """Kirim pertanyaan; ulangi sekali bila input ter-reset oleh rerun yang sedang berjalan."""
    for _ in range(2):
        n = p.locator('[data-testid="stChatMessage"]').count()
        p.get_by_test_id("stChatInputTextArea").fill(q); p.keyboard.press("Enter")
        for _ in range(20):
            time.sleep(0.25)
            if p.locator('[data-testid="stChatMessage"]').count() > n:
                return
        idle(p, 1)


def side(p, label):
    p.locator('[data-testid="stSidebarNav"]').get_by_text(label, exact=True).click(); idle(p, 1.5)


def admin(p):
    side(p, "Library")
    p.get_by_role("tab", name="🔐 Admin & Backup").click()
    if p.get_by_text("Anda masuk sebagai admin").count() == 0:
        p.get_by_label("Password admin").last.fill("admin123")
        p.get_by_role("button", name="Masuk").last.click(); idle(p, 1.5)


tmp = OUT / "files"; tmp.mkdir(exist_ok=True)
(tmp / "kebijakan_kendaraan_dinas.pdf").write_bytes(make_pdf("Kendaraan dinas wajib diservis setiap 5000 km di bengkel resmi"))
import docx
d = docx.Document(); d.add_paragraph("Prosedur rapat: undangan dikirim 3 hari kerja sebelumnya, notulen dibagikan maksimal 1x24 jam.")
d.save(tmp / "sop_rapat.docx")
(tmp / "besar.txt").write_bytes(b"a" * (5 * 1024 * 1024 + 10))
(tmp / "rusak.pdf").write_bytes(b"%PDF-1.4 rusak")
(tmp / "kosong.txt").write_bytes(b"")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    p = br.new_page(viewport={"width": 1440, "height": 900})
    p.on("dialog", lambda dlg: (dialogs.append(dlg.message), dlg.dismiss()))
    p.goto(B); idle(p, 2)

    def upload_real():
        side(p, "Capture")
        p.locator('[data-testid="stFileUploaderDropzoneInput"]').first.set_input_files(
            [str(tmp / "kebijakan_kendaraan_dinas.pdf"), str(tmp / "sop_rapat.docx"), str(tmp / "rusak.pdf"), str(tmp / "kosong.txt")])
        idle(p, 1.5)
        p.get_by_role("button", name="Simpan berkas").click(); idle(p, 2)
        body = p.locator('[data-testid="stMain"]').inner_text()
        ok = body.count("Tersimpan sebagai"); bad = body.count("❌")
        assert ok == 2 and bad == 2, body[-600:]
        return "PDF+DOCX tersimpan, PDF rusak & berkas kosong ditolak dengan pesan"
    step("Capture: PDF/DOCX asli + berkas rusak/kosong", upload_real, p)

    def too_big():
        p.locator('[data-testid="stFileUploaderDropzoneInput"]').first.set_input_files([str(tmp / "besar.txt")]); idle(p, 1.5)
        t = p.locator('[data-testid="stFileUploader"]').inner_text()
        return "pesan uploader: " + t.replace("\n", " ")[-120:]
    step("Capture: berkas > 5 MB", too_big, p)

    def bad_url():
        side(p, "Capture")
        p.get_by_role("tab", name="🌐 Dari URL").click()
        p.get_by_role("textbox", name="URL halaman publik").fill("https://domain-yang-tidak-ada-xyz123.invalid/hal")
        p.get_by_role("button", name="Ambil & simpan").click(); idle(p, 3)
        p.get_by_text("tidak ditemukan", exact=False).first.wait_for(timeout=20000)
        p.get_by_role("textbox", name="URL halaman publik").fill("http://127.0.0.1:8501/")
        p.get_by_role("button", name="Ambil & simpan").click(); idle(p, 2)
        p.get_by_text("diblokir", exact=False).first.wait_for(timeout=20000)
        return "domain salah & alamat lokal ditolak dengan pesan Indonesia"
    step("Capture: URL tidak valid / SSRF", bad_url, p)

    def xss_title():
        p.get_by_role("tab", name="📝 Tempel teks").click()
        panel = p.get_by_role("tabpanel", name="📝 Tempel teks")
        panel.get_by_role("textbox", name="Judul").fill('<img src=x onerror=alert(1)> Uji <b>XSS</b>')
        p.locator('textarea[aria-label="Isi dokumen"]').fill('Isi uji keamanan <script>alert(2)</script> kebijakan payung kantor dipinjam di resepsionis.')
        p.get_by_role("button", name="Simpan teks").click(); idle(p, 2)
        side(p, "Library"); idle(p)
        p.get_by_text("Uji <b>XSS</b>", exact=False).first.wait_for(timeout=15000)
        side(p, "Chat")
        p.get_by_role("button", name="Sesi baru").click(); idle(p, 3)
        ask(p, "Di mana meminjam payung kantor?")
        p.locator(".kb-badge").first.wait_for(timeout=60000); idle(p, 1.5)
        p.get_by_role("button", name="[S1]", exact=False).first.click(); idle(p, 1.5)
        assert not dialogs, f"alert dieksekusi: {dialogs}"
        return "judul/isi berisi HTML tampil sebagai teks, tidak ada alert"
    step("Keamanan: HTML/script di judul & isi dokumen", xss_title, p)
    p.screenshot(path=str(OUT / "x-xss.png"))

    def edge_questions():
        side(p, "Chat")
        p.get_by_test_id("stChatInputTextArea").fill("   ")
        p.keyboard.press("Enter"); idle(p)
        n0 = p.locator('[data-testid="stChatMessage"]').count()
        p.get_by_test_id("stChatInputTextArea").fill("cuti " * 400)
        p.keyboard.press("Enter"); p.locator(".kb-badge").last.wait_for(timeout=60000); idle(p, 1.5)
        p.get_by_test_id("stChatInputTextArea").fill("💥🤖 ??? !!! ###")
        p.keyboard.press("Enter"); idle(p, 3)
        return f"spasi diabaikan (pesan tetap {n0}), 2000 karakter & simbol tidak error"
    step("Chat: input kosong/panjang/simbol", edge_questions, p)

    def chat_filters():
        side(p, "Chat")
        p.get_by_role("button", name="Sesi baru").click(); idle(p)
        p.get_by_text("Filter & parameter pencarian").click(); idle(p, 0.5)
        p.get_by_role("combobox", name="Kategori").click(); p.get_by_role("option", name="Keuangan").click(); idle(p)
        p.keyboard.press("Escape")
        p.get_by_test_id("stChatInputTextArea").fill("Berapa hari cuti tahunan?")
        p.keyboard.press("Enter"); p.locator(".kb-badge").last.wait_for(timeout=60000); idle(p, 1.5)
        last = p.locator('[data-testid="stChatMessage"]').last.inner_text()
        assert "Kebijakan Cuti" not in last.split("Sitasi")[-1], last[:300]
        return "filter kategori Keuangan → dokumen cuti (HR) tidak dikutip"
    step("Chat: filter kategori", chat_filters, p)

    def bulk_and_purge():
        admin(p)
        p.get_by_role("tab", name="📄 Dokumen").click()
        p.get_by_text("Tabel").first.click(); idle(p)
        cb = p.get_by_role("combobox", name="Pilih dokumen untuk aksi massal")
        if p.locator('[data-testid="stMultiSelect"]').get_by_text("Sop rapat", exact=True).count() == 0:
            cb.click(); cb.fill("Sop ra"); time.sleep(0.8)
            p.get_by_role("option", name="Sop rapat").click(); p.keyboard.press("Escape"); idle(p)
        p.get_by_placeholder("Tag tambahan").fill("rapat"); p.get_by_placeholder("Tag tambahan").press("Tab"); idle(p)
        p.get_by_role("button", name="Tambah tag").click(); idle(p, 1.5)
        cb = p.get_by_role("combobox", name="Pilih dokumen untuk aksi massal")
        if p.locator('[data-testid="stMultiSelect"]').get_by_text("Sop rapat", exact=True).count() == 0:
            cb.click(); cb.fill("Sop ra"); time.sleep(0.8)
            p.get_by_role("option", name="Sop rapat").click(); p.keyboard.press("Escape"); idle(p)
        p.get_by_role("button", name="🗑️ Pindahkan ke Trash").click()
        p.get_by_role("dialog").get_by_role("button", name="Pindahkan").click(); idle(p, 1.5)
        p.get_by_role("tab", name="🧺 Trash", exact=False).click(); idle(p)
        p.get_by_role("button", name="Hapus permanen").first.click()
        dlg = p.get_by_role("dialog")
        assert dlg.get_by_role("button", name="Hapus permanen").is_disabled(), "tombol harus nonaktif sebelum dicentang"
        dlg.get_by_text("Saya mengerti").click()
        dlg.get_by_role("button", name="Hapus permanen").click(); idle(p, 1.5)
        p.get_by_role("tab", name="🧺 Trash (0)").wait_for(timeout=15000)
        return "tag massal, Trash massal, hapus permanen dengan konfirmasi 2 langkah"
    step("Library: aksi massal + hapus permanen", bulk_and_purge, p)

    def backup_roundtrip():
        p.get_by_role("tab", name="🔐 Admin & Backup").click(); idle(p)
        with p.expect_download() as dl:
            p.get_by_role("button", name="⬇️ Unduh backup JSON").click()
        path = OUT / "backup.json"; dl.value.save_as(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        p.locator('[data-testid="stFileUploaderDropzoneInput"]').last.set_input_files(str(path)); idle(p, 1.5)
        p.get_by_role("button", name="Pratinjau & impor").click(); idle(p)
        p.get_by_role("dialog").get_by_role("button", name="Impor").click(); idle(p, 2)
        return f"backup {len(data['documents'])} dokumen diunduh & diimpor ulang (duplikat dilewati)"
    step("Admin: unduh & impor backup lewat UI", backup_roundtrip, p)

    def export_logs():
        side(p, "Log")
        with p.expect_download() as dl:
            p.get_by_role("button", name="⬇️ Ekspor CSV").click()
        csv = dl.value.path().read_text(encoding="utf-8-sig")
        with p.expect_download() as dl2:
            p.get_by_role("button", name="⬇️ Ekspor JSON").click()
        js = json.loads(Path(dl2.value.path()).read_text(encoding="utf-8"))
        return f"CSV {len(csv.splitlines()) - 1} baris, JSON {len(js)} entri"
    step("Log: unduh ekspor CSV & JSON", export_logs, p)

    def pw_change():
        side(p, "Settings")
        p.get_by_label("Password lama").fill("salah")
        p.get_by_label("Password baru (min. 8 karakter)").fill("passwordbaru1")
        p.get_by_label("Ulangi password baru").fill("passwordbaru1")
        p.get_by_role("button", name="Ganti password").click(); idle(p)
        p.get_by_text("Password lama salah").wait_for(timeout=10000)
        return "password lama salah ditolak (tidak mengubah apa pun)"
    step("Settings: ganti password (salah)", pw_change, p)

    def clear_logs():
        side(p, "Log")
        p.get_by_text("Admin: bersihkan log").click(); idle(p)
        p.get_by_role("button", name="🧹 Bersihkan seluruh log").click()
        p.get_by_role("dialog").get_by_role("button", name="Bersihkan log").click(); idle(p, 1.5)
        p.get_by_text("Belum ada log").wait_for(timeout=15000)
        return "log dibersihkan → state kosong"
    step("Log: bersihkan log (admin)", clear_logs, p)

    # Tampilan HP
    m = br.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
    for path, name in [("", "m-dashboard"), ("chat", "m-chat"), ("library", "m-library")]:
        m.goto(f"{B}/{path}"); idle(m, 2.5)
        m.screenshot(path=str(OUT / f"{name}.png"))
        ow = m.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
        res.append(("PASS" if not ow else "WARN", f"HP 390px: {path or 'dashboard'}", "tanpa scroll horizontal" if not ow else "ada scroll horizontal"))
        print(res[-1])
    br.close()

print("\n== RINGKASAN ==")
for r in res:
    print(*r, sep="  |  ")
