# PiketOpt · Phase 1.1

**Optimasi Penjadwalan Piket Santri di Pondok Pesantren Mahasiswa Nurul Hikmah Tembalang Menggunakan Genetic Algorithm**

Phase 1.1 menyusun ulang dataset berdasarkan wawancara lanjutan. Komitmen semester, kebutuhan mingguan, jadwal terbit, dan pekerjaan yang benar-benar selesai disimpan secara terpisah. Identitas, tanggal, izin, dan keputusan pengurus dalam paket adalah sintetis. Aturan yang dikonfirmasi dan keputusan eksperimental dicatat di [aturan bisnis](docs/confirmed_business_rules.md) dan [asumsi](docs/assumptions.md).

Versi Phase 1 tetap tersedia di commit `f7cb3b486609a6eafabf1208458c3ce2381d2bd4`. Skema Phase 1.1 memakai direktori paket baru dan konfigurasi `versi_skema: "1.1"`. Gunakan generator dan validator sesuai versi datanya.

## Eksperimen

| Paket dalam `data/` | Cakupan |
|---|---|
| `a_cold_start` | Dua minggu referensi, komitmen disetujui, dan kondisi historis nol. |
| `b_with_history` | Empat minggu aktual, lalu satu minggu referensi dengan 46 posisi reguler sesuai keputusan sintetis. |
| `c_reguler_ringan` | Satu izin reguler dengan pengganti dari slot yang sama. |
| `c_reguler_buntu` | Tiga izin reguler. Dua posisi diganti, satu tetap kosong dan membutuhkan pengurus. **Sengaja tidak layak.** |
| `c_reguler_disetujui` | Kasus pembanding dengan satu pengganti lintas slot yang disetujui pengurus. |
| `c_roan_3`, `c_roan_10` | Izin pra-penugasan Roan. Katalog yang disetujui menampung masing-masing 95 dan 88 peserta. |
| `d_transisi_libur` | Dua minggu arsip, kemudian semester baru dan minggu libur dengan 88 santri hadir dan 8 posisi reguler. |

Kebutuhan normal default adalah dua petugas per slot, terpisah dari kapasitas lima komitmen. Reguler memilih dari komitmen efektif dan ketersediaan mingguan. Roan mempertimbangkan kategori sebelumnya, beban aktual, kompleks, serta preferensi Ndalem untuk santri dengan ketidakhadiran reguler tanpa izin. Jadwal referensi dibentuk dengan pencocokan dan urutan preferensi. Nilai optimal untuk tujuan Phase 2 belum dievaluasi.

## Menjalankan

Gunakan Python 3.11–3.13.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/generate_dataset.py
python scripts/validate_dataset.py
python -m unittest discover -s tests -v
python scripts/analyze_dataset.py
```

Generator membaca `data/config.json` dan `data/katalog_roan_template.csv` serta menyimpan konfigurasi lengkap di tiap paket. Gunakan `--scenario NAMA`, `--config PATH`, `--catalog PATH`, dan `--data-dir PATH` untuk eksperimen baru. Keputusan pengurus sintetis tercatat dalam konfigurasi atau tabel persetujuan.

Validator menerima direktori induk maupun satu paket. Jalankan `python scripts/validate_dataset.py --data-dir data/c_reguler_buntu` untuk meninjau kasus buntu. Eksekusi satu paket mengembalikan 0 bila layak, 2 bila tidak layak, atau 1 bila data rusak. Eksekusi semua paket berhasil jika hasil aktual cocok dengan harapan setiap paket. Penganalisis juga menerima `--data-dir` dan `--results-dir`.

[Ringkasan hasil dan jumlah baris](results/dataset_summary.md) · [Laporan gabungan](results/validation_report.json) · [Kamus data](docs/data_dictionary.md)

## Kontrak Phase 2

- **GA A, reguler mingguan.** Urutkan slot aktif berdasarkan `slot_id`, lalu posisi 1 hingga kebutuhan aktual. Nilai gen adalah bilangan dari ID santri, misalnya `S001 → 1`. Panjang **L_A** adalah total kebutuhan minggu terpilih, seperti 48, 46, atau 8 gen. Panjang tetap selama satu run.
- **GA B, Roan mingguan.** Urutkan peserta berstatus `TERSEDIA` berdasarkan `santri_id`. Beri kode integer 1 dan seterusnya pada ID tugas aktif minggu itu yang diurutkan secara leksikografis, termasuk paket gabungan. Simpan mapping bersama identitas semester dan minggu. Panjang **L_B** mengikuti jumlah peserta, seperti 98, 95, atau 88 gen. Beban reguler terkonfirmasi sebelum Roan masuk ke kondisi awal GA B.

```text
P_A = w1F + w2G + w3D
P_B = w1B + w2R + w3C + w4K
Fitness_A = P_A
Fitness_B = P_B
```

Kedua fitness menggunakan minimasi langsung. F membandingkan frekuensi dalam kelompok komitmen yang setara, G memberi penalti untuk tugas berulang atau berlebih, dan D menghitung posisi terbit yang berubah berdasarkan `assignment_id`. B mengukur ketimpangan beban aktual, R pengulangan kategori Roan, C biaya lintas kompleks, dan K preferensi Ndalem yang tidak terpenuhi untuk santri dengan ketidakhadiran tanpa izin. Definisi matematis lengkap dan bobot objektif merupakan pekerjaan Phase 2.
