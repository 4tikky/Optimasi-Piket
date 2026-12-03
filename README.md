# PiketOpt · Dataset semester

**Optimasi Penjadwalan Piket Santri di Pondok Pesantren Mahasiswa Nurul Hikmah Tembalang Menggunakan Genetic Algorithm**

PiketOpt menyediakan dataset sintetis untuk jadwal reguler, Roan Akbar, dan penggantian petugas akibat izin. Jadwal reguler disusun kembali dari ketersediaan semester aktif. Riwayat, roster, dan ketersediaan semester sebelumnya dapat disimpan di paket eksperimen sebagai arsip.

## Studi kasus

- Reguler berlangsung Senin–Sabtu di Ndalem Ibu dan Ndalem Umi pada pukul 07.00 dan 16.00. Kapasitasnya dua petugas per slot, 24 slot dan 48 posisi per minggu. Pengajuan izin diterima maksimal pukul 16.00 WIB pada H-1.
- Roan Akbar berlangsung setiap Minggu. Seluruh 98 santri aktif pada semester terkait mendapat tepat satu pekerjaan dengan kapasitas 1–4 petugas per pekerjaan.
- Simulasi default membatasi reguler satu kali per santri per minggu. Pemerataan dievaluasi lintas empat minggu.

## Paket eksperimen

| Paket | Riwayat dan kondisi awal | Referensi empat minggu |
|---|---|---|
| `data/cold_start/` | Riwayat kosong dengan header. Seluruh frekuensi dan beban awal nol, pekerjaan Roan terakhir null. | Minggu 1–4, dengan rotasi mulai dievaluasi pada minggu kedua. |
| `data/with_history/` | Empat minggu arsip. Frekuensi, beban, dan kategori sebelumnya memengaruhi penyusunan referensi bila kebijakan riwayat mengizinkan. Santri baru mulai dari nol dan null. | Minggu 5–8, dibangun dari ketersediaan semester aktif. |
| `data/dynamic_rescheduling/` | Empat minggu arsip seperti paket B. Baseline reguler diperlakukan sebagai jadwal yang telah diterbitkan. | Minggu 5–8. Izin ringan, sedang, dan berat diuji secara terpisah terhadap baseline yang sama dengan perubahan ketersediaan bertanggal. |

Tiap paket memiliki konfigurasi sendiri dan dapat dijalankan secara independen. `jadwal_referensi.csv` menyimpan baseline reguler. `jadwal_roan_referensi.csv` menyediakan penugasan Roan pembanding untuk menilai pemerataan beban dan rotasi dalam periode optimasi. `kondisi_awal.csv` menyimpan kondisi yang dipakai saat membangun kedua baseline. `keanggotaan_semester.csv` menetapkan populasi tiap semester. `perubahan_ketersediaan.csv` menimpa nilai pola mingguan pada satu tanggal dan shift untuk pengujian tiap skenario izin.

## Instalasi dan eksekusi

Gunakan Python 3.11–3.13, jalankan dari akar proyek.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/generate_dataset.py
python scripts/validate_dataset.py
python -m unittest discover -s tests -v
python scripts/analyze_dataset.py
```

Di Windows PowerShell, aktifkan lingkungan virtual dengan `.venv\Scripts\Activate.ps1`.

Ubah template `data/config.json` untuk eksperimen baru. Properti `gunakan_riwayat_lintas_semester` dapat diatur ke `false` agar kondisi awal memakai riwayat semester aktif saja. Arsip tetap tersedia dan divalidasi. Untuk percobaan yang menggunakan empat minggu riwayat pada semester yang sama, gunakan ID semester yang sama dan atur `jumlah_santri_baru` menjadi 0. Untuk semester baru, tetapkan ID aktif, ID arsip, tanggal awal periode, dan distribusi yang sesuai. Generator saat ini membentuk satu jendela arsip empat minggu dan satu periode optimasi per eksperimen. Simpan eksperimen lama di folder keluaran tersendiri ketika berganti semester.

Generator menerima `--config PATH`, `--data-dir PATH` sebagai folder induk untuk subfolder skenario, dan `--scenario` dengan nama subfolder. Validator dan penganalisis menerima folder induk maupun satu folder skenario. Contoh eksperimen terpisah berikut membuat paket ulang dan menghasilkan laporan serta grafik di lokasi tersendiri.

```bash
python scripts/generate_dataset.py --scenario with_history --config config-eksperimen.json --data-dir eksperimen/data
python scripts/validate_dataset.py --data-dir eksperimen/data/with_history --report eksperimen/results/validation_report.json
python scripts/analyze_dataset.py --data-dir eksperimen/data/with_history --results-dir eksperimen/results
```

Validator menggunakan matching untuk menguji kapasitas, ketersediaan, kelayakan kelompok, dan batas petugas. Dalam paket C, perubahan ketersediaan dan izin diterapkan pada minggu terkait. Jika penggantian langsung dapat memenuhi semua posisi kosong, perubahan mencapai batas minimum. Jika perlu menyusun ulang minggu tersebut, aliran berbiaya minimum mencari jadwal penuh yang mempertahankan pasangan petugas dan slot terbanyak. Laporan menyimpan pasangan yang dilepas dan ditambahkan sehingga jadwal perbaikan dapat direkonstruksi dari baseline.

## Kontrak untuk Phase 2

Pemetaan integer menggunakan bagian angka pada ID, misalnya `S001 → 1` dan `T001 → 1`. Gunakan roster semester aktif untuk himpunan nilai kandidat dan posisi santri. ID arsip tetap dapat dipetakan dan dirujuk dalam data historis.

- **Kromosom A**. Posisi gen diurutkan menurut minggu, slot `R001`–`R024`, lalu posisi 1–2. Nilai gen adalah kode santri. Panjang default 192 gen.
- **Kromosom B**. Posisi gen diurutkan menurut minggu lalu ID santri aktif. Nilai gen adalah kode pekerjaan. Panjang default 392 gen.
- **F** mengukur ketimpangan frekuensi reguler. Tambahkan frekuensi penugasan pada periode optimasi ke frekuensi awal per santri, termasuk frekuensi nol.
- **B** mengukur ketimpangan akumulasi beban. Jumlahkan bobot awal dan kedua jenis piket pada periode optimasi. Bobot reguler 3, sedangkan bobot Roan berasal dari katalog.
- **R** mengukur pengulangan kategori Roan dalam jendela yang dikonfigurasi. Jendela dapat melihat minggu sebelumnya dalam periode optimasi dan dari riwayat yang dipilih. Pada Cold Start, tidak ada kategori sebelumnya pada minggu pertama.
- **D** menghitung banyaknya pasangan `(semester_id, minggu, slot_id, santri_id)` yang hilang dari jadwal yang sudah diterbitkan. Pertukaran urutan posisi dalam slot yang sama tidak dihitung. Pada A dan B, D bernilai nol karena belum ada jadwal terbit yang diubah.

```text
P = w1F + w2B + w3R + w4D
Fitness = P
```

Fitness diminimalkan secara langsung dengan hard constraints sebagai syarat kelayakan. Bobot objektif dan ukuran ketimpangan akhir ditetapkan pada Phase 2.

## Luaran

- [Perbandingan tiga skenario](results/dataset_summary.md) dan [laporan validasi gabungan](results/validation_report.json).
- [Kamus data](docs/data_dictionary.md) dan [asumsi simulasi](docs/assumptions.md).
