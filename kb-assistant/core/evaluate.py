"""Evaluasi kualitas retrieval terhadap set uji berlabel (berbasis 12 dokumen contoh).

Metrik:
- Hit@1 / Hit@3 : dokumen yang benar muncul di peringkat 1 / 3 teratas.
- MRR           : Mean Reciprocal Rank dokumen yang benar.
- Akurasi ambang: pertanyaan dalam domain dinyatakan "ada di KB" DAN pertanyaan luar domain ditolak.
"""
from __future__ import annotations

import time

from core import retrieve, store

# (pertanyaan, judul dokumen yang benar). Variasi parafrasa, istilah sinonim, dan angka.
IN_DOMAIN = [
    ("Berapa hari cuti tahunan untuk karyawan tetap?", "Kebijakan Cuti Karyawan 2025"),
    ("Karyawan kontrak dapat jatah cuti berapa?", "Kebijakan Cuti Karyawan 2025"),
    ("Berapa lama cuti melahirkan?", "Kebijakan Cuti Karyawan 2025"),
    ("Sakit dua hari perlu surat dokter?", "Kebijakan Cuti Karyawan 2025"),
    ("Pembelian di bawah 10 juta perlu berapa penawaran?", "SOP Pengadaan Barang dan Jasa"),
    ("Dokumen apa saja untuk mendaftar sebagai vendor baru?", "SOP Pengadaan Barang dan Jasa"),
    ("Apa sanksi memecah nilai pengadaan?", "SOP Pengadaan Barang dan Jasa"),
    ("Bagaimana matriks penilaian risiko 5x5?", "Kebijakan Manajemen Risiko Perusahaan"),
    ("Siapa lini pertahanan ketiga?", "Kebijakan Manajemen Risiko Perusahaan"),
    ("Berapa panjang minimal kata sandi?", "Kebijakan Keamanan Data dan Pelindungan Data Pribadi"),
    ("Berapa lama data pelamar disimpan?", "Kebijakan Keamanan Data dan Pelindungan Data Pribadi"),
    ("Apa yang dibawa di hari pertama kerja?", "Panduan Onboarding Karyawan Baru"),
    ("Nilai minimal lulus masa percobaan?", "Panduan Onboarding Karyawan Baru"),
    ("Uang harian manajer untuk dinas luar negeri?", "Kebijakan Perjalanan Dinas dan Reimbursement"),
    ("Batas waktu mengajukan klaim reimburse?", "Kebijakan Perjalanan Dinas dan Reimbursement"),
    ("Berapa lama respons awal insiden P1?", "SOP Penanganan Insiden Keamanan Informasi"),
    ("Kemana melaporkan email phishing?", "SOP Penanganan Insiden Keamanan Informasi"),
    ("Hari apa wajib datang ke kantor?", "Kebijakan Kerja Hybrid dan Work From Home"),
    ("Berapa tunjangan internet untuk WFH?", "Kebijakan Kerja Hybrid dan Work From Home"),
    ("Bagaimana menghitung upah lembur per jam?", "Ketentuan Lembur dan Kompensasi"),
    ("Tanggal berapa gaji dibayarkan?", "Ketentuan Lembur dan Kompensasi"),
    ("Spesifikasi laptop untuk engineer?", "SOP Pengelolaan Aset TI dan Perangkat"),
    ("Laptop hilang harus lapor dalam berapa jam?", "SOP Pengelolaan Aset TI dan Perangkat"),
    ("Boleh menerima hadiah dari vendor?", "Kode Etik dan Kebijakan Anti-Gratifikasi"),
    ("Bagaimana cara melapor pelanggaran secara anonim?", "Kode Etik dan Kebijakan Anti-Gratifikasi"),
    ("Kapan lessons learned proyek harus dibuat?", "Panduan Manajemen Pengetahuan dan Dokumentasi Proyek"),
    ("Apa saja komunitas praktik yang ada?", "Panduan Manajemen Pengetahuan dan Dokumentasi Proyek"),
]

OUT_OF_DOMAIN = [
    "Berapa harga saham bitcoin hari ini?",
    "Resep rendang padang yang enak",
    "Siapa pemenang piala dunia 2022?",
    "Jadwal liga inggris malam ini",
    "Bagaimana cara memasak nasi goreng?",
    "Ibu kota negara Australia apa?",
    "Rekomendasi film horor terbaru",
    "Cara mengganti oli motor sendiri",
]


def _faq_sources(content: str) -> list[str]:
    for line in content.splitlines():
        if line.startswith("Dokumen rujukan:"):
            return [t.strip() for t in line.split(":", 1)[1].split(";") if t.strip()]
    return []


def _resolve(hit, faq_refs: dict) -> str:
    refs = faq_refs.get(hit.doc_id)
    return refs[0] if refs else hit.title


def run(threshold: float, top_k: int = 5) -> dict:
    t0 = time.perf_counter()
    docs = store.list_documents()
    titles = {d["title"] for d in docs}
    # Dokumen FAQ hasil "Simpan sebagai FAQ" merujuk dokumen sumbernya; hit pada FAQ itu dihitung sebagai hit dokumen sumber.
    faq_refs = {d["id"]: _faq_sources(d["content"]) for d in docs if d["category"] == "FAQ"}
    cases = [(q, t) for q, t in IN_DOMAIN if t in titles]
    rows, rr, h1, h3, accepted = [], 0.0, 0, 0, 0
    for q, target in cases:
        r = retrieve.search(q, top_k=top_k, threshold=threshold)
        ranked = list(dict.fromkeys(_resolve(h, faq_refs) for h in r["hits"]))
        rank = ranked.index(target) + 1 if target in ranked else None
        h1 += rank == 1
        h3 += rank is not None and rank <= 3
        rr += 1 / rank if rank else 0
        accepted += r["answerable"]
        rows.append({"Pertanyaan": q, "Dokumen benar": target, "Peringkat": rank or "-",
                     "Keyakinan": round(r["confidence"], 3), "Lolos ambang": "✅" if r["answerable"] else "❌"})
    rejected = 0
    neg_rows = []
    for q in OUT_OF_DOMAIN:
        r = retrieve.search(q, top_k=top_k, threshold=threshold)
        rejected += not r["answerable"]
        neg_rows.append({"Pertanyaan": q, "Keyakinan": round(r["confidence"], 3),
                         "Ditolak": "✅" if not r["answerable"] else "❌"})
    n, m = len(cases), len(OUT_OF_DOMAIN)
    return {
        "n_in": n, "n_out": m,
        "hit1": h1 / n if n else 0.0, "hit3": h3 / n if n else 0.0, "mrr": rr / n if n else 0.0,
        "recall_threshold": accepted / n if n else 0.0, "reject_rate": rejected / m,
        "accuracy": (accepted + rejected) / (n + m) if n else 0.0,
        "rows": rows, "neg_rows": neg_rows, "seconds": round(time.perf_counter() - t0, 3),
    }


def sweep(thresholds=(0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.25)) -> list[dict]:
    out = []
    for t in thresholds:
        r = run(t)
        out.append({"Ambang": t, "Dalam domain diterima": f"{r['recall_threshold']:.0%}",
                    "Luar domain ditolak": f"{r['reject_rate']:.0%}", "Akurasi": f"{r['accuracy']:.0%}"})
    return out
