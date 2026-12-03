"""Isi knowledge base dengan 12 dokumen contoh internal PT Nusantara Digital Solusi (fiktif).

Jalankan: python scripts/seed.py   (aman diulang — dokumen duplikat dilewati)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import index, store  # noqa: E402

DOCS = [
    {
        "title": "Kebijakan Cuti Karyawan 2025",
        "category": "HR", "tags": ["cuti", "kebijakan", "karyawan"], "owner": "Divisi Human Capital",
        "source": "HC-POL-001 rev.4",
        "content": """Kebijakan Cuti Karyawan PT Nusantara Digital Solusi (berlaku 1 Januari 2025)

1. Cuti Tahunan
Setiap karyawan tetap berhak atas 14 hari kerja cuti tahunan setelah masa kerja 12 bulan berturut-turut. Karyawan kontrak (PKWT) berhak atas 12 hari kerja cuti tahunan yang dihitung proporsional per bulan masa kontrak (1 hari per bulan).
Sisa cuti tahunan dapat dibawa ke tahun berikutnya paling banyak 5 hari dan harus digunakan sebelum 31 Maret. Sisa yang melewati tanggal tersebut hangus dan tidak dapat diuangkan, kecuali saat karyawan mengundurkan diri.

2. Prosedur Pengajuan
Cuti diajukan melalui aplikasi HRIS paling lambat 7 hari kerja sebelum tanggal mulai cuti. Cuti lebih dari 5 hari kerja berturut-turut wajib diajukan 14 hari kerja sebelumnya. Atasan langsung wajib memberi keputusan dalam 2 hari kerja; bila tidak ada respons, pengajuan otomatis dieskalasi ke kepala divisi.

3. Cuti Khusus (tidak memotong cuti tahunan)
- Menikah: 3 hari kerja
- Menikahkan anak: 2 hari kerja
- Istri melahirkan atau keguguran: 3 hari kerja
- Anggota keluarga inti meninggal dunia: 2 hari kerja
- Anggota keluarga serumah meninggal dunia: 1 hari kerja
- Cuti melahirkan: 3 bulan (1,5 bulan sebelum dan 1,5 bulan sesudah melahirkan)

4. Cuti Sakit
Sakit 1 hari cukup dengan pemberitahuan ke atasan sebelum pukul 09.00. Sakit 2 hari atau lebih wajib melampirkan surat keterangan dokter yang diunggah ke HRIS maksimal 3 hari kerja setelah masuk kembali.

5. Cuti Tanpa Gaji
Karyawan dengan masa kerja minimal 2 tahun dapat mengajukan cuti tanpa gaji maksimal 3 bulan dengan persetujuan Direktur Human Capital. Selama cuti tanpa gaji, iuran BPJS Kesehatan tetap dibayarkan perusahaan.

Kontak: hc-helpdesk@nusantaradigital.co.id, ekstensi 1102.""",
    },
    {
        "title": "SOP Pengadaan Barang dan Jasa",
        "category": "Pengadaan", "tags": ["sop", "pengadaan", "vendor", "keuangan"], "owner": "Divisi Procurement",
        "source": "PRC-SOP-003 rev.2",
        "content": """SOP Pengadaan Barang dan Jasa

Tujuan: memastikan pengadaan dilakukan transparan, efisien, dan dapat diaudit.

1. Batas Nilai dan Metode Pengadaan
- Sampai Rp10.000.000: pembelian langsung, cukup 1 penawaran, disetujui manajer unit.
- Rp10.000.001 sampai Rp100.000.000: minimal 3 penawaran pembanding (RFQ), disetujui kepala divisi dan manajer keuangan.
- Rp100.000.001 sampai Rp1.000.000.000: tender terbatas minimal 3 vendor terdaftar, disetujui Direktur Keuangan.
- Di atas Rp1.000.000.000: tender terbuka, wajib disetujui Direksi dan direviu Komite Audit.

2. Alur Pengadaan
a. Pemohon membuat Purchase Request (PR) di sistem ERP lengkap dengan spesifikasi, jumlah, dan kode anggaran.
b. Tim Procurement memverifikasi ketersediaan anggaran dalam 2 hari kerja.
c. Procurement mengirim RFQ ke vendor; vendor diberi waktu 5 hari kerja untuk menawar.
d. Evaluasi penawaran dengan bobot: harga 50%, kualitas teknis 30%, waktu pengiriman 10%, layanan purna jual 10%.
e. Purchase Order (PO) diterbitkan setelah persetujuan sesuai batas nilai.
f. Penerimaan barang dicatat dengan Berita Acara Serah Terima (BAST) oleh pemohon dan gudang.
g. Pembayaran diproses Finance paling lambat 30 hari kalender setelah faktur dan BAST lengkap diterima.

3. Vendor
Vendor baru wajib terdaftar di Daftar Vendor Terseleksi (DVT) dengan dokumen: NIB, NPWP, akta pendirian, rekening perusahaan, dan pakta integritas. Evaluasi kinerja vendor dilakukan setiap 6 bulan; vendor dengan skor di bawah 60 dibekukan selama 1 tahun.

4. Larangan
Memecah pengadaan agar berada di bawah batas nilai (split order) dilarang dan dianggap pelanggaran berat. Pegawai yang memiliki hubungan keluarga dengan vendor wajib mendeklarasikan konflik kepentingan dan tidak boleh ikut evaluasi.""",
    },
    {
        "title": "Kebijakan Manajemen Risiko Perusahaan",
        "category": "Risiko", "tags": ["risiko", "kebijakan", "audit"], "owner": "Unit Manajemen Risiko",
        "source": "RSK-POL-001",
        "content": """Kebijakan Manajemen Risiko Perusahaan

Kerangka manajemen risiko mengacu pada ISO 31000:2018 dan diterapkan di seluruh unit kerja.

1. Penilaian Risiko
Setiap risiko dinilai dengan matriks 5x5: kemungkinan (1 = sangat jarang sampai 5 = hampir pasti) dikalikan dampak (1 = tidak signifikan sampai 5 = katastrofik). Skor 1-4 = Rendah, 5-9 = Sedang, 10-16 = Tinggi, 20-25 = Ekstrem.

2. Selera Risiko (Risk Appetite)
- Risiko dengan skor Ekstrem wajib dimitigasi dalam 30 hari dan dilaporkan ke Direksi dalam 1x24 jam sejak teridentifikasi.
- Risiko Tinggi wajib memiliki rencana mitigasi dalam 14 hari kerja dan dipantau bulanan.
- Risiko Sedang dipantau triwulanan oleh pemilik risiko.
- Risiko Rendah cukup diterima dan dicatat.
- Toleransi kerugian operasional maksimal 0,5% dari pendapatan tahunan.

3. Register Risiko
Setiap divisi memperbarui Register Risiko paling lambat tanggal 10 setiap awal triwulan. Register memuat: deskripsi risiko, penyebab, dampak, pemilik risiko, kontrol yang ada, skor inheren, skor residual, dan rencana mitigasi beserta tenggat waktu.

4. Tiga Lini Pertahanan
Lini pertama: unit bisnis sebagai pemilik risiko. Lini kedua: Unit Manajemen Risiko dan Kepatuhan yang menetapkan kerangka dan memantau. Lini ketiga: Audit Internal yang memberikan keyakinan independen kepada Komite Audit.

5. Key Risk Indicator (KRI)
Contoh KRI perusahaan: tingkat turnover karyawan di atas 15% per tahun, downtime sistem inti di atas 4 jam per bulan, dan piutang lewat jatuh tempo lebih dari 90 hari di atas 8% total piutang.""",
    },
    {
        "title": "Kebijakan Keamanan Data dan Pelindungan Data Pribadi",
        "category": "Keamanan Informasi", "tags": ["keamanan", "data pribadi", "pdp", "password"], "owner": "Tim Keamanan Informasi",
        "source": "ISM-POL-002",
        "content": """Kebijakan Keamanan Data dan Pelindungan Data Pribadi

Kebijakan ini sejalan dengan UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP).

1. Klasifikasi Data
- Publik: boleh dibagikan bebas (materi pemasaran).
- Internal: hanya untuk karyawan (SOP, memo).
- Rahasia: akses terbatas sesuai kebutuhan (kontrak, data keuangan).
- Sangat Rahasia: data pribadi spesifik (kesehatan, biometrik, data keuangan pribadi) dan kunci kriptografi; wajib terenkripsi saat disimpan dan dikirim.

2. Kata Sandi dan Autentikasi
Kata sandi minimal 12 karakter, kombinasi huruf besar, huruf kecil, angka, dan simbol. Kata sandi wajib diganti setiap 90 hari dan tidak boleh sama dengan 5 kata sandi terakhir. Akun terkunci otomatis setelah 5 kali gagal masuk. Multi-factor authentication (MFA) wajib untuk email, VPN, dan seluruh aplikasi yang memproses data Rahasia ke atas.

3. Penanganan Data Pribadi
Data pribadi hanya dikumpulkan sesuai tujuan yang disetujui subjek data. Masa retensi data pelamar yang tidak diterima adalah 1 tahun, setelah itu dihapus. Permintaan akses atau penghapusan dari subjek data dipenuhi paling lambat 3x24 jam sesuai UU PDP.

4. Pelaporan Insiden
Setiap dugaan kebocoran data wajib dilaporkan ke security@nusantaradigital.co.id dalam 1 jam sejak diketahui. Bila terjadi kegagalan pelindungan data pribadi, perusahaan memberi tahu subjek data dan lembaga terkait paling lambat 3x24 jam.

5. Perangkat dan Media
Laptop wajib menggunakan enkripsi disk penuh (BitLocker/FileVault). Penggunaan flashdisk pribadi untuk data Rahasia dilarang. Layar wajib terkunci otomatis setelah 5 menit tidak aktif. Data dilarang diunggah ke layanan AI publik atau penyimpanan cloud pribadi tanpa persetujuan Tim Keamanan Informasi.""",
    },
    {
        "title": "Panduan Onboarding Karyawan Baru",
        "category": "HR", "tags": ["onboarding", "karyawan baru", "orientasi"], "owner": "Divisi Human Capital",
        "source": "HC-GDL-004",
        "content": """Panduan Onboarding Karyawan Baru

Program onboarding berlangsung 90 hari dan dibagi menjadi tiga fase.

Hari Pertama
- Datang pukul 08.30 ke resepsionis lantai 3, bawa KTP asli, NPWP, buku rekening BCA, dan pas foto 3x4 dua lembar.
- Menerima laptop, kartu akses, dan akun email dari tim IT (proses sekitar 2 jam).
- Mengikuti sesi orientasi perusahaan pukul 10.00-12.00: visi misi, struktur organisasi, dan kode etik.
- Makan siang bersama buddy (rekan pendamping) yang ditunjuk atasan.

Minggu Pertama
- Menyelesaikan 4 modul e-learning wajib: Kode Etik, Keamanan Informasi, Anti-Korupsi, dan K3. Batas waktu 5 hari kerja, nilai kelulusan minimal 80.
- Menandatangani perjanjian kerahasiaan (NDA) dan pakta integritas.
- Mendaftarkan BPJS Kesehatan keluarga melalui HRIS.

Fase 30-60-90 Hari
- Hari ke-30: rapat check-in dengan atasan dan HR Business Partner, menyepakati sasaran kinerja (KPI) masa percobaan.
- Hari ke-60: evaluasi tengah masa percobaan.
- Hari ke-90: evaluasi akhir masa percobaan; nilai minimal 3 dari skala 5 untuk diangkat sebagai karyawan tetap.

Fasilitas Karyawan Baru
Tunjangan transportasi Rp750.000 per bulan, asuransi kesehatan rawat inap kelas 1 sejak hari pertama, dan subsidi makan siang Rp35.000 per hari kerja.

Kontak onboarding: onboarding@nusantaradigital.co.id.""",
    },
    {
        "title": "Kebijakan Perjalanan Dinas dan Reimbursement",
        "category": "Keuangan", "tags": ["perjalanan dinas", "reimburse", "biaya"], "owner": "Divisi Finance",
        "source": "FIN-POL-007",
        "content": """Kebijakan Perjalanan Dinas dan Reimbursement

1. Persetujuan
Perjalanan dinas dalam negeri disetujui atasan langsung minimal 5 hari kerja sebelum keberangkatan. Perjalanan luar negeri disetujui direktur terkait minimal 14 hari kerja sebelumnya.

2. Uang Harian (per hari)
- Staf: Rp350.000 (dalam negeri), USD 50 (luar negeri)
- Manajer: Rp500.000 (dalam negeri), USD 75 (luar negeri)
- Direktur: Rp750.000 (dalam negeri), USD 100 (luar negeri)

3. Batas Akomodasi per Malam
- Staf: Rp800.000; Manajer: Rp1.200.000; Direktur: Rp2.000.000.
Untuk Jakarta, Surabaya, dan Bali batas dinaikkan 20%.

4. Transportasi
Tiket pesawat kelas ekonomi untuk semua level kecuali Direktur (boleh kelas bisnis untuk penerbangan di atas 4 jam). Taksi daring diperbolehkan; sewa mobil memerlukan persetujuan khusus.

5. Pengajuan Reimbursement
Klaim diajukan melalui modul Expense di ERP paling lambat 14 hari kalender setelah kembali, dengan bukti asli atau struk digital. Klaim yang terlambat lebih dari 30 hari tidak diproses. Finance membayar klaim yang lengkap dalam 7 hari kerja melalui transfer ke rekening payroll.

6. Uang Muka
Uang muka perjalanan dinas maksimal 80% dari estimasi biaya dan wajib dipertanggungjawabkan dalam 7 hari kerja setelah kembali.""",
    },
    {
        "title": "SOP Penanganan Insiden Keamanan Informasi",
        "category": "Keamanan Informasi", "tags": ["insiden", "keamanan", "sop"], "owner": "Tim Keamanan Informasi",
        "source": "ISM-SOP-005",
        "content": """SOP Penanganan Insiden Keamanan Informasi

1. Tingkat Keparahan
- P1 Kritis: kebocoran data pribadi, ransomware, atau sistem inti mati. Respons awal maksimal 15 menit, target pemulihan 4 jam.
- P2 Tinggi: akun pengguna disusupi atau malware terisolasi. Respons 1 jam, pemulihan 24 jam.
- P3 Sedang: phishing terdeteksi tanpa korban. Respons 4 jam, pemulihan 3 hari kerja.
- P4 Rendah: pelanggaran kebijakan minor. Respons 1 hari kerja.

2. Langkah Penanganan
a. Identifikasi: pelapor menghubungi Service Desk di ekstensi 1500 atau security@nusantaradigital.co.id.
b. Kontainmen: isolasi perangkat dari jaringan, nonaktifkan akun terdampak, jangan matikan perangkat agar bukti forensik terjaga.
c. Eradikasi: hapus penyebab (malware, akun penyusup), tambal celah.
d. Pemulihan: pulihkan dari backup terverifikasi; backup harian disimpan 30 hari, backup bulanan disimpan 12 bulan.
e. Pelajaran: laporan pasca-insiden (post-incident review) wajib dibuat dalam 5 hari kerja untuk P1 dan P2.

3. Komunikasi
Hanya Corporate Communication yang boleh memberikan pernyataan ke media. Insiden P1 dilaporkan ke Direksi dalam 1 jam. Insiden yang melibatkan data pribadi mengikuti kewajiban notifikasi 3x24 jam sesuai UU PDP.

4. Phishing
Email mencurigakan diteruskan sebagai lampiran ke phishing@nusantaradigital.co.id. Simulasi phishing dilakukan setiap triwulan; karyawan yang mengklik tautan simulasi 2 kali berturut-turut wajib mengikuti pelatihan ulang.""",
    },
    {
        "title": "Kebijakan Kerja Hybrid dan Work From Home",
        "category": "HR", "tags": ["wfh", "hybrid", "kebijakan"], "owner": "Divisi Human Capital",
        "source": "HC-POL-009",
        "content": """Kebijakan Kerja Hybrid dan Work From Home (WFH)

1. Pola Kerja
Karyawan dengan peran yang memungkinkan bekerja hybrid: minimal 3 hari di kantor (Selasa, Rabu, Kamis adalah hari wajib kantor) dan maksimal 2 hari WFH per minggu. Karyawan masa percobaan wajib bekerja di kantor penuh selama 90 hari pertama.

2. Jam Kerja
Jam inti (core hours) pukul 10.00-15.00 WIB, karyawan wajib dapat dihubungi. Total jam kerja 40 jam per minggu. Kehadiran WFH dicatat melalui check-in aplikasi HRIS sebelum pukul 09.30.

3. Tunjangan WFH
Tunjangan internet dan listrik Rp300.000 per bulan bagi karyawan hybrid, dibayarkan bersama gaji. Perusahaan menyediakan monitor tambahan atas permintaan melalui formulir IT.

4. Keamanan
Wajib menggunakan VPN perusahaan saat mengakses sistem internal. Dilarang bekerja dengan data Rahasia di tempat umum (kafe, coworking) tanpa privacy screen. Wi-Fi publik tanpa VPN dilarang.

5. Kerja dari Luar Kota
WFH dari luar kota (work from anywhere) maksimal 10 hari kerja per tahun, diajukan 7 hari sebelumnya dan disetujui atasan. Bekerja dari luar negeri tidak diperbolehkan tanpa persetujuan Direktur Human Capital karena implikasi pajak dan keamanan data.""",
    },
    {
        "title": "Ketentuan Lembur dan Kompensasi",
        "category": "HR", "tags": ["lembur", "gaji", "kompensasi"], "owner": "Divisi Human Capital",
        "source": "HC-POL-011",
        "content": """Ketentuan Lembur dan Kompensasi

Mengacu pada PP No. 35 Tahun 2021.

1. Ketentuan Umum
Lembur hanya sah bila ada Surat Perintah Lembur (SPL) yang disetujui atasan sebelum lembur dimulai. Lembur maksimal 4 jam per hari dan 18 jam per minggu. Karyawan level manajer ke atas tidak berhak upah lembur dan menerima tunjangan jabatan sebagai gantinya.

2. Perhitungan Upah Lembur
Upah per jam = 1/173 x upah bulanan (gaji pokok + tunjangan tetap).
Hari kerja: jam pertama 1,5 x upah per jam; jam kedua dan seterusnya 2 x upah per jam.
Hari libur/istirahat (pola 5 hari kerja): 8 jam pertama 2 x, jam ke-9 3 x, jam ke-10 dan ke-11 4 x upah per jam.

3. Fasilitas
Lembur lebih dari 3 jam mendapat makan malam senilai Rp50.000. Lembur yang berakhir di atas pukul 21.00 mendapat penggantian taksi daring hingga Rp150.000.

4. Pembayaran
Rekap lembur ditutup tanggal 20 setiap bulan dan dibayarkan bersama gaji tanggal 25. Lembur setelah tanggal 20 dibayarkan bulan berikutnya.

5. Gaji
Gaji dibayarkan setiap tanggal 25; bila jatuh pada hari libur, dibayarkan hari kerja sebelumnya. Slip gaji tersedia di HRIS. Penyesuaian gaji tahunan berbasis kinerja diumumkan setiap April.""",
    },
    {
        "title": "SOP Pengelolaan Aset TI dan Perangkat",
        "category": "TI", "tags": ["laptop", "aset", "sop", "it"], "owner": "Divisi Teknologi Informasi",
        "source": "IT-SOP-002",
        "content": """SOP Pengelolaan Aset TI dan Perangkat

1. Standar Perangkat
- Staf: laptop 14 inci, RAM 16 GB, SSD 512 GB.
- Engineer/Data: laptop RAM 32 GB, SSD 1 TB.
Siklus penggantian laptop adalah 4 tahun sejak tanggal serah terima.

2. Permintaan Perangkat
Permintaan perangkat baru atau tambahan diajukan melalui portal IT Service Desk dengan persetujuan atasan. Target pemenuhan 5 hari kerja untuk barang tersedia di stok, 21 hari kerja bila harus dibeli (mengikuti SOP Pengadaan).

3. Kerusakan dan Kehilangan
Kerusakan dilaporkan ke Service Desk (ekstensi 1500) maksimal 1x24 jam. Laptop pengganti sementara disediakan dalam 1 hari kerja. Kehilangan perangkat wajib dilaporkan dalam 1 jam agar perangkat dapat dikunci dan dihapus dari jarak jauh, disertai surat laporan kehilangan dari kepolisian dalam 3 hari kerja. Kehilangan akibat kelalaian dikenakan ganti rugi 30% dari nilai buku perangkat.

4. Perangkat Lunak
Hanya perangkat lunak dari katalog resmi yang boleh dipasang. Permintaan perangkat lunak di luar katalog dievaluasi Tim Keamanan Informasi maksimal 5 hari kerja.

5. Pengembalian
Saat resign, seluruh aset dikembalikan paling lambat hari kerja terakhir. Data di perangkat dihapus aman (secure wipe) sebelum perangkat digunakan ulang.""",
    },
    {
        "title": "Kode Etik dan Kebijakan Anti-Gratifikasi",
        "category": "Kepatuhan", "tags": ["etika", "gratifikasi", "kepatuhan"], "owner": "Unit Kepatuhan",
        "source": "CMP-POL-001",
        "content": """Kode Etik dan Kebijakan Anti-Gratifikasi

1. Prinsip
Karyawan wajib bertindak jujur, menghindari konflik kepentingan, menjaga kerahasiaan, dan memperlakukan semua pihak secara adil.

2. Gratifikasi
Karyawan dilarang menerima hadiah, uang, voucher, atau fasilitas dari vendor, pelanggan, atau calon mitra yang berkaitan dengan jabatannya. Hadiah bernilai di bawah Rp500.000 dalam rangka acara adat atau hari raya, yang tidak terkait keputusan bisnis, boleh diterima namun tetap dilaporkan. Hadiah bernilai Rp500.000 atau lebih wajib ditolak; bila tidak dapat ditolak, wajib dilaporkan ke Unit Kepatuhan dalam 7 hari kerja dan diserahkan ke perusahaan.

3. Konflik Kepentingan
Setiap karyawan mengisi Deklarasi Konflik Kepentingan setiap tahun pada bulan Januari. Hubungan keluarga dengan vendor, pelanggan, atau sesama karyawan dalam satu garis pelaporan wajib dideklarasikan.

4. Whistleblowing
Pelanggaran dapat dilaporkan secara anonim melalui whistleblowing.nusantaradigital.co.id atau hotline 0800-1-234-567. Identitas pelapor dirahasiakan dan pelapor dilindungi dari tindakan pembalasan. Laporan ditindaklanjuti Komite Etik maksimal 30 hari kerja.

5. Sanksi
Sanksi bertingkat: teguran lisan, Surat Peringatan 1, 2, dan 3 (masing-masing berlaku 6 bulan), hingga pemutusan hubungan kerja untuk pelanggaran berat seperti suap, penggelapan, atau pemalsuan dokumen.""",
    },
    {
        "title": "Panduan Manajemen Pengetahuan dan Dokumentasi Proyek",
        "category": "Manajemen Pengetahuan", "tags": ["knowledge management", "dokumentasi", "proyek"], "owner": "PMO",
        "source": "PMO-GDL-003",
        "content": """Panduan Manajemen Pengetahuan dan Dokumentasi Proyek

1. Tujuan
Memastikan pengetahuan proyek (keputusan, pelajaran, templat) terdokumentasi dan dapat ditemukan kembali sehingga kesalahan yang sama tidak terulang.

2. Dokumen Wajib per Proyek
- Project Charter (sebelum kick-off)
- Log Keputusan (diperbarui setiap rapat steering)
- Laporan status mingguan setiap Jumat pukul 16.00
- Lessons Learned, dibuat maksimal 10 hari kerja setelah proyek ditutup

3. Lessons Learned
Sesi lessons learned dihadiri minimal 70% anggota tim inti dan difasilitasi oleh PMO. Format: apa yang berjalan baik, apa yang perlu diperbaiki, dan rekomendasi konkret. Hasilnya diunggah ke repositori pengetahuan dengan tag proyek, klien, dan teknologi.

4. Repositori Pengetahuan
Semua dokumen disimpan di repositori pengetahuan internal dengan penamaan [KodeProyek]_[JenisDokumen]_[YYYYMMDD]. Pemilik dokumen wajib meninjau ulang dokumen setiap 12 bulan; dokumen yang tidak ditinjau lebih dari 24 bulan diarsipkan.

5. Komunitas Praktik
Perusahaan memiliki 4 komunitas praktik (CoP): Data & AI, Cloud, Product Design, dan Project Management. Setiap CoP mengadakan sesi berbagi pengetahuan minimal 1 kali per bulan. Kontribusi pengetahuan (artikel, templat, sesi berbagi) dihitung 10% dalam penilaian kinerja tahunan.""",
    },
]


# Tanggal terakhir diperbarui untuk dokumen contoh yang sengaja "lama" agar fitur Tinjauan bisa didemokan.
LAST_UPDATED = {
    "SOP Pengadaan Barang dan Jasa": "2024-03-18T09:00:00+00:00",
    "Kebijakan Manajemen Risiko Perusahaan": "2024-08-05T09:00:00+00:00",
    "SOP Pengelolaan Aset TI dan Perangkat": "2025-01-20T09:00:00+00:00",
}


def load(docs=None) -> int:
    """Tambahkan dokumen contoh (lewati duplikat). Mengembalikan jumlah yang ditambahkan."""
    added = 0
    for d in docs or DOCS:
        try:
            new = store.add_document(**d)
            added += 1
        except store.DuplicateError:
            continue
        if d["title"] in LAST_UPDATED:
            store.set_timestamps(new["id"], LAST_UPDATED[d["title"]])
    return added


def main() -> None:
    added = load()
    skipped = len(DOCS) - added
    res = index.refresh()
    print(f"Seed selesai: {added} dokumen ditambahkan, {skipped} dilewati (duplikat).")
    print(f"Indeks: {res['documents']} dokumen, {res['chunks']} chunk, {res['seconds']} detik.")


if __name__ == "__main__":
    main()
