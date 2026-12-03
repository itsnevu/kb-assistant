"""Uji UI end-to-end dengan Playwright (opsional: pip install playwright && playwright install chromium).

Prasyarat: aplikasi berjalan di BASE (default http://localhost:8501) dengan data seed.
Hasil: ringkasan PASS/FAIL per langkah + tangkapan layar di docs/screenshots/.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = os.environ.get("KB_BASE", "http://localhost:8501")
SHOTS = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
results: list[tuple[str, bool, str]] = []


def wait_idle(page: Page, extra: float = 0.8) -> None:
    page.wait_for_selector('[data-testid="stApp"]', timeout=30000)
    for _ in range(80):
        if page.locator('[data-testid="stStatusWidget"]').count() == 0:
            break
        time.sleep(0.25)
    time.sleep(extra)


def no_exception(page: Page) -> str:
    exc = page.locator('[data-testid="stException"]')
    return exc.first.inner_text()[:300] if exc.count() else ""


def step(name: str, page: Page, fn, shot: str | None = None) -> None:
    try:
        detail = fn() or ""
        err = no_exception(page)
        ok = not err
        results.append((name, ok, err or detail))
    except Exception as e:  # noqa: BLE001
        results.append((name, False, f"{type(e).__name__}: {e}"[:300]))
    if shot:
        page.screenshot(path=str(SHOTS / f"{shot}.png"), full_page=False)
    print(f"  … {name}: {'ok' if results[-1][1] else 'GAGAL'}", flush=True)


def goto(page: Page, path: str) -> None:
    page.goto(f"{BASE}/{path}")
    wait_idle(page, 1.5)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        step("Dashboard tampil", page, lambda: (goto(page, ""), page.get_by_text("Distribusi kategori").wait_for())[1], "01-dashboard")

        def chat_flow():
            goto(page, "chat")
            page.get_by_test_id("stChatInputTextArea").fill("Berapa hari cuti tahunan karyawan tetap?")
            page.keyboard.press("Enter")
            page.locator(".kb-badge").first.wait_for(timeout=60000)
            wait_idle(page, 1.5)
            return "jawaban + badge keyakinan muncul"
        step("Chat: tanya & jawab bersitasi", page, chat_flow, "02-chat")

        def cite():
            page.get_by_role("button", name="[S1]", exact=False).first.click()
            wait_idle(page)
            page.get_by_text("Potongan yang dikutip").wait_for(timeout=15000)
            return "panel sumber terbuka"
        step("Chat: klik chip sitasi → panel sumber", page, cite, "03-source-panel")

        def feedback():
            page.locator('[data-testid="stFeedback"] button').first.click()
            wait_idle(page)
            return "feedback diklik"
        step("Chat: feedback 👍", page, feedback)

        def not_found():
            page.get_by_test_id("stChatInputTextArea").fill("Berapa harga saham bitcoin hari ini?")
            page.keyboard.press("Enter")
            page.get_by_text("belum ada di knowledge base", exact=False).last.wait_for(timeout=60000)
            wait_idle(page)
            return "pesan tidak ditemukan + saran"
        step("Chat: pertanyaan di luar KB", page, not_found, "04-not-found")

        def regen_pin_session():
            page.get_by_role("button", name="Ulangi").click()
            wait_idle(page, 2)
            page.locator(".kb-badge").last.wait_for()
            page.get_by_role("button", name="Pin", exact=True).click()
            wait_idle(page)
            page.get_by_role("button", name="Lepas pin").wait_for()
            page.get_by_role("button", name="Sesi baru").click()
            wait_idle(page)
            page.get_by_text("Contoh pertanyaan").wait_for()
            page.get_by_role("button", name="Berapa batas nilai pengadaan langsung?").click()
            page.locator(".kb-badge").first.wait_for(timeout=60000)
            wait_idle(page, 1.5)
            fu = page.get_by_role("button", name="Bagaimana", exact=False).first
            label = fu.inner_text()
            fu.click()
            wait_idle(page, 2)
            assert page.locator(".kb-badge").count() >= 2, "jawaban lanjutan tidak muncul"
            return f"ulangi (regenerate), pin, sesi baru, contoh & lanjutan: '{label[:50]}…'"
        step("Chat: ulangi (regenerate), pin, sesi baru, pertanyaan lanjutan", page, regen_pin_session, "04b-followup")

        def capture():
            goto(page, "capture")
            page.get_by_role("tab", name="📝 Tempel teks").click()
            page.get_by_role("tabpanel", name="📝 Tempel teks").get_by_role("textbox", name="Judul").fill("FAQ Parkir Kantor")
            page.locator('textarea[aria-label="Isi dokumen"]').fill("Parkir motor karyawan gratis di basement B1. Parkir mobil Rp5.000 per hari, "
                                                  "kartu langganan Rp150.000 per bulan diajukan ke bagian umum ekstensi 1200.")
            page.get_by_role("button", name="Simpan teks").click()
            wait_idle(page, 2)
            return "teks tersimpan"
        step("Capture: tempel teks", page, capture, "05-capture")

        def dup():
            page.get_by_role("tab", name="📝 Tempel teks").click()
            page.locator('textarea[aria-label="Isi dokumen"]').fill("Parkir motor karyawan gratis di basement B1. Parkir mobil Rp5.000 per hari, "
                                                  "kartu langganan Rp150.000 per bulan diajukan ke bagian umum ekstensi 1200.")
            page.get_by_role("button", name="Simpan teks").click()
            page.get_by_text("Duplikat", exact=False).first.wait_for(timeout=15000)
            return "pesan duplikat"
        step("Capture: dedupe SHA-256", page, dup)

        def upload():
            goto(page, "capture")
            tmp = SHOTS.parent / "_upload_tmp"
            tmp.mkdir(exist_ok=True)
            (tmp / "kebijakan_kantin.txt").write_text("Kantin buka pukul 07.00-15.00. Subsidi makan Rp35.000 per hari kerja.", encoding="utf-8")
            (tmp / "daftar_ekstensi.csv").write_text("unit,ekstensi\nHelpdesk HC,1102\nService Desk IT,1500\n", encoding="utf-8")
            page.locator('[data-testid="stFileUploaderDropzoneInput"]').first.set_input_files([str(tmp / "kebijakan_kantin.txt"), str(tmp / "daftar_ekstensi.csv")])
            wait_idle(page, 1.5)
            page.get_by_role("button", name="Simpan berkas").click()
            page.get_by_text("Tersimpan sebagai", exact=False).first.wait_for(timeout=30000)
            n = page.get_by_text("Tersimpan sebagai", exact=False).count()
            for f in tmp.iterdir():
                f.unlink()
            tmp.rmdir()
            assert n == 2, f"{n} berkas tersimpan"
            return "2 berkas (txt+csv) tersimpan, judul otomatis"
        step("Capture: unggah multi-berkas", page, upload, "05b-upload")

        step("Library: kartu dokumen", page, lambda: (goto(page, "library"), page.get_by_text("FAQ Parkir Kantor").first.wait_for())[1], "06-library")

        def lib_admin():
            page.get_by_role("tab", name="🔐 Admin & Backup").click()
            page.get_by_label("Password admin").last.fill("admin123")
            page.get_by_role("button", name="Masuk").last.click()
            wait_idle(page, 1.5)
            page.get_by_text("Unduh backup JSON").wait_for(timeout=15000)
            return "login admin OK"
        step("Library: login admin + backup", page, lib_admin, "07-admin")

        def edit_version_trash():
            page.get_by_role("tab", name="📄 Dokumen").click()
            page.get_by_role("button", name="Buka dokumen").first.click()
            wait_idle(page)
            page.get_by_role("tab", name="Edit").click()
            area = page.locator('textarea[aria-label="Isi"]')
            area.fill(area.input_value() + "\nRevisi QA: ketentuan tambahan.")
            page.get_by_role("button", name="Simpan sebagai versi baru").click()
            wait_idle(page, 1.5)
            page.get_by_role("tab", name="Riwayat versi (1)").wait_for(timeout=15000)
            page.get_by_role("tab", name="Edit").click()
            page.get_by_role("button", name="🗑️ Pindahkan ke Trash").click()
            page.get_by_role("dialog").get_by_role("button", name="Pindahkan").click()
            wait_idle(page, 1.5)
            page.get_by_role("tab", name="🧺 Trash (1)").click()
            page.get_by_role("button", name="Pulihkan", exact=True).first.click()
            wait_idle(page, 1.5)
            page.get_by_role("tab", name="🧺 Trash (0)").wait_for(timeout=15000)
            return "edit → versi 2, dialog konfirmasi → Trash → pulihkan"
        step("Library: edit berversi, Trash, restore", page, edit_version_trash, "07b-trash")

        def lib_index():
            page.get_by_role("tab", name="🧠 Indeks").click()
            page.get_by_role("button", name="🔄 Reindex inkremental").click()
            wait_idle(page)
            return "reindex"
        step("Library: reindex", page, lib_index, "08-index")

        def side(label: str) -> None:
            page.locator('[data-testid="stSidebarNav"]').get_by_text(label, exact=True).click()
            wait_idle(page, 1.5)

        def review():
            tab = page.get_by_role("tab", name="🔁 Tinjauan (3)")
            tab.click()
            wait_idle(page)
            page.get_by_role("button", name="Masih valid").first.click()
            wait_idle(page, 1.5)
            page.get_by_role("tab", name="🔁 Tinjauan (2)").wait_for(timeout=15000)
            return "3 dokumen lama terdeteksi → 'Masih valid' → tersisa 2"
        step("Library: tinjauan dokumen usang (KM maintenance)", page, review, "08b-review")

        def faq():
            side("Chat")
            page.get_by_role("button", name="Sesi baru").click()
            wait_idle(page)
            page.get_by_test_id("stChatInputTextArea").fill("Berapa tunjangan internet untuk WFH?")
            page.keyboard.press("Enter")
            page.locator(".kb-badge").first.wait_for(timeout=60000)
            wait_idle(page, 1.5)
            page.get_by_role("button", name="Jadikan FAQ").first.click()
            wait_idle(page, 1.5)
            side("Library")
            page.get_by_text("FAQ: Berapa tunjangan internet untuk WFH?").first.wait_for(timeout=15000)
            return "jawaban → dokumen kategori FAQ di Library"
        step("Chat: simpan jawaban sebagai FAQ", page, faq, "06b-faq")

        def gap_close():
            side("Log")
            page.get_by_role("tab", name="🕳️ Analisis tak terjawab").click()
            wait_idle(page)
            page.get_by_text("Kelola celah").first.click()
            page.get_by_label("Pemilik / PIC").first.fill("Divisi Keuangan")
            page.get_by_role("button", name="Simpan").first.click()
            wait_idle(page, 1.5)
            page.get_by_text("Divisi Keuangan", exact=False).first.wait_for(timeout=15000)
            page.get_by_role("button", name="Tambah dokumen").first.click()
            wait_idle(page, 1.5)
            page.get_by_text("Celah pengetahuan:", exact=False).wait_for(timeout=15000)
            page.get_by_role("tab", name="📝 Tempel teks").click()
            page.locator('textarea[aria-label="Isi dokumen"]').fill(
                "Kebijakan investasi karyawan: karyawan dilarang memperdagangkan aset kripto seperti bitcoin memakai perangkat kantor.")
            page.get_by_role("button", name="Simpan teks").click()
            wait_idle(page, 2)
            side("Log")
            page.get_by_role("tab", name="🕳️ Analisis tak terjawab").click()
            wait_idle(page)
            done = page.locator('[data-testid="stMetric"]').filter(has_text="Selesai").inner_text()
            assert done.strip().endswith("1"), done
            return "PIC ditugaskan → tambah dokumen dari celah → status Selesai"
        step("Log: tugaskan & tutup celah pengetahuan", page, gap_close, "10b-gap-closed")

        def evaluation():
            side("Health")
            page.get_by_role("button", name="▶️ Jalankan evaluasi").click()
            page.get_by_text("Sapuan ambang keyakinan", exact=False).wait_for(timeout=30000)
            wait_idle(page)
            hit1 = page.locator('[data-testid="stMetric"]').filter(has_text="Hit@1").inner_text().split()[-1]
            page.get_by_text("Evaluasi kualitas retrieval").scroll_into_view_if_needed()
            page.mouse.wheel(0, 380)
            wait_idle(page, 0.5)
            return f"Hit@1 {hit1}"
        step("Health: evaluasi retrieval", page, evaluation, "12b-evaluation")

        step("Log tampil + ekspor", page, lambda: (goto(page, "log"), page.get_by_text("Ekspor CSV").wait_for())[1], "09-log")
        step("Log: analisis tak terjawab", page,
             lambda: (page.get_by_role("tab", name="🕳️ Analisis tak terjawab").click(), wait_idle(page),
                      page.locator('[data-testid="stMetric"]').filter(has_text="Celah terbuka").wait_for())[2], "10-gap")
        step("Settings tampil", page, lambda: (goto(page, "settings"), page.get_by_text("Test koneksi").wait_for())[1], "11-settings")

        def test_conn():
            page.get_by_role("button", name="🔌 Test koneksi").click()
            wait_idle(page, 1)
            page.get_by_text("API key", exact=False).first.wait_for()
            return "test koneksi memberi pesan nyata"
        step("Settings: test koneksi tanpa key", page, test_conn)
        step("Health tampil", page, lambda: (goto(page, "health"), page.locator('[data-testid="stAlert"]').first.wait_for())[1], "12-health")

        def light():
            goto(page, "")
            page.locator('[data-testid="stSidebar"] label:has-text("Tema terang")').click()
            wait_idle(page, 2)
            assert page.get_by_role("switch", name="Tema terang").is_checked(), "toggle tidak berubah"
            bg = page.evaluate("getComputedStyle(document.querySelector('.stApp')).backgroundColor")
            assert bg == "rgb(248, 250, 252)", bg
            return f"latar {bg}"
        step("Tema terang", page, light, "13-dashboard-light")
        step("Chat tema terang", page, lambda: (page.locator('[data-testid="stSidebarNav"]').get_by_text("Chat", exact=True).click(),
                                                 page.locator(".kb-badge").first.wait_for(), wait_idle(page))[2], "14-chat-light")
        def nav(label: str) -> None:
            page.locator('[data-testid="stSidebarNav"]').get_by_text(label, exact=True).click()
            wait_idle(page, 1.5)

        def log_light():
            nav("Log")
            page.locator(".kb-table").first.wait_for()
            bg = page.evaluate("getComputedStyle(document.querySelector('.stApp')).backgroundColor")
            assert bg == "rgb(248, 250, 252)", bg
            page.reload()
            page.locator(".kb-table").first.wait_for(timeout=30000)
            wait_idle(page, 1.5)
            bg2 = page.evaluate("getComputedStyle(document.querySelector('.stApp')).backgroundColor")
            assert bg2 == "rgb(248, 250, 252)", f"setelah reload: {bg2}"
            return f"tema bertahan setelah navigasi & reload ({page.url.split('/')[-1]})"
        step("Log tema terang (persisten)", page, log_light, "15-log-light")

        def lib_table():
            nav("Library")
            page.get_by_text("Tabel").first.click()
            wait_idle(page)
            page.locator(".kb-table").first.wait_for()
            return "tabel + aksi massal"
        step("Library tabel tema terang", page, lib_table, "16-library-light")
        browser.close()

    w = max(len(r[0]) for r in results)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(w)}  {detail}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} langkah lulus")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
