# PiketOpt

**Optimasi Penjadwalan Piket Santri di Pondok Pesantren Mahasiswa Nurul Hikmah Tembalang Menggunakan Genetic Algorithm**

Phase 1.1 menyusun ulang dataset berdasarkan wawancara lanjutan. Komitmen semester, kebutuhan mingguan, jadwal terbit, dan pekerjaan yang benar-benar selesai disimpan secara terpisah. Identitas, tanggal, izin, dan keputusan pengurus dalam paket adalah sintetis. Aturan yang dikonfirmasi dan keputusan eksperimental dicatat di [aturan bisnis](docs/confirmed_business_rules.md) dan [asumsi](docs/assumptions.md).

Versi Phase 1 tetap tersedia di commit `f7cb3b486609a6eafabf1208458c3ce2381d2bd4`. Skema Phase 1.1 memakai direktori paket baru dan konfigurasi `versi_skema: "1.1"`. Gunakan generator dan validator sesuai versi datanya.

## Roadmap

| Fase | Status dan cakupan |
|---|---|
| Phase 1–5 | Selesai. Dataset sintetis, formulasi, engine GA, eksperimen, evaluasi, dan penjadwalan ulang tetap tersedia. |
| Phase 6.1 | Selesai. FastAPI, persistensi PostgreSQL, serta autentikasi dan otorisasi backend tersedia untuk pengujian lokal. |
| Phase 6.1.1 | **CONDITIONAL GO.** Preflight Auth/JWKS dan 95 tes lokal lulus. Shared Session Pooler 5432 dan Transaction Pooler 6543 mengembalikan `ECONNREFUSED` dari Codex Cloud. Konfigurasi Session Pooler dipertahankan. |
| Phase 6.2 | Selesai. Frontend terintegrasi dengan FastAPI dan PostgreSQL lokal menggunakan fixture sintetis. |
| Phase 6.3A | **GO untuk setup database manual.** Skema, seed sintetis, dan dua profil demo terpasang di Supabase hosted. Validasi SQL yang dilaporkan pengguna lulus 72/72. |
| Phase 6.3B | **GO untuk deployment dasar.** Frontend Vercel dan backend Railway aktif. Pemeriksaan kesiapan database dan login kedua peran sudah tercatat. |
| Phase 6.3C | Siap untuk pengujian integrasi hosted read-only. Verifikasi data dasbor pengurus, sesi browser, otorisasi per peran, dan alur operasional terisolasi masih terbuka. |

[Diagnosis jaringan dan batas kompatibilitas pooler](results/phase6_1_1/network_diagnostics.md) · [Handoff frontend lokal](results/phase6_1_1/frontend_handoff.md) · [Laporan final Phase 6.3A](results/phase6_3a/sql_package_validation.md) · [Handoff deployment](docs/phase6_3b_deployment_handoff.md) · [Rencana pengujian Phase 6.3C](docs/phase6_3c_integration_handoff.md)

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

Kebutuhan normal default adalah dua petugas per slot, terpisah dari kapasitas lima komitmen. Reguler memilih dari komitmen efektif dan ketersediaan mingguan. Roan mempertimbangkan kategori sebelumnya, beban aktual, kompleks, serta preferensi Ndalem untuk santri dengan ketidakhadiran reguler tanpa izin. Jadwal referensi dibentuk dengan pencocokan dan urutan preferensi. Baseline Phase 2 menguji klaim optimalitas pada konteks yang memenuhi asumsi eksaknya.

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

## Mesin Phase 2 dan 3

Jalankan dari akar repo. Dataset Phase 1.1 yang sudah tersedia dapat langsung dipakai.

```bash
python -m pip install -r requirements.txt
python scripts/run_regular_ga.py
python scripts/run_roan_ga.py
python scripts/run_integrated_ga.py
python scripts/run_multiweek_demo.py
python -m pytest
```

Default memakai skenario `b_with_history`, minggu 5 semester aktif, populasi 50, 100 generasi, dan seed GA 42. Gunakan `--scenario`, `--semester`, `--week`, `--seed` dan `--output` untuk mengubah konteks. Untuk integrasi dan multiweek, seed pelaksanaan dikendalikan oleh `--execution-seed`. Profil `--execution-profile` menerima `all_complete`, `leave_and_miss`, atau `mixed`.

Untuk konfirmasi aktual yang disiapkan sendiri, CSV harus berisi `assignment_id`, `santri_terjadwal`, `status_pelaksanaan`, dan `santri_pelaksana`. Berikan lewat `--confirmations` pada integrasi dengan parameter GA yang sesuai publikasi. Untuk run Roan tersendiri, berikan juga `--regular-schedule`. Posisi yang belum memiliki konfirmasi berstatus menunggu. `--no-roan-completion` mengekspor hasil Roan sebagai proyeksi tanpa menambahkan beban aktual.

- **GA A** menggunakan posisi pekerja per slot aktif dan kode integer santri dari roster. Panjangnya mengikuti kebutuhan mingguan.
- **GA B** menggunakan satu posisi per peserta tersedia dan kode integer paket mingguan. Panjangnya mengikuti jumlah peserta aktif.

```text
P_A = 0.8 F_norm + 0.2 G_norm + w_E E_norm
P_B = w_B B_norm + w_R R_norm + w_C C_norm + w_K K_norm
Fitness_A = P_A
Fitness_B = P_B
```

Bobot E hanya aktif jika penugasan berulang dimungkinkan. R dan K pada Roan dinonaktifkan ketika penyebutnya nol, lalu bobot aktif dinormalisasi. Pencocokan lebih dahulu memeriksa batas keras. Pembanding reguler eksak berlaku pada slot independen. Pembanding Hungarian berlaku pada formulasi Roan satu minggu dengan kapasitas tetap. Tahap ini berhenti pada eksperimen diagnostik.

- [Formulasi](docs/mathematical_formulation.md) · [Representasi](docs/chromosome_representation.md) · [Fitness](docs/fitness_design.md) · [Operator](docs/genetic_operators.md)
- [Integrasi dan ledger](docs/integrated_architecture.md) · [Protokol eksperimen](docs/experiment_protocol.md) · [Notebook demo](notebooks/integrated_ga_demo.ipynb)
- [Ringkasan hasil](results/phase2_3/implementation_summary.md) · [Laporan tes](results/phase2_3/test_report.txt)


## Eksperimen Phase 4

```bash
python scripts/run_phase4.py --mode quick
python scripts/run_phase4.py --mode standard
python scripts/plot_phase4.py
```

Mode standard memakai lima seed development dan sepuluh seed held-out. Perintah yang sama melanjutkan run melalui checkpoint. Gunakan `--output` untuk percobaan dengan konfigurasi lain dan `--results-dir` pada skrip grafik bila keluaran dipindah.

- [Ringkasan hasil Phase 4](results/phase4/standard/phase4_summary.md) · [Temuan dan interpretasi akademik](docs/experimental_findings.md)
- [Desain](docs/phase4_experiment_design.md) · [Operator](docs/genetic_operator_comparison.md) · [Tuning](docs/parameter_tuning.md) · [Metrik](docs/evaluation_metrics.md)


## Penjadwalan ulang Phase 5

Jalankan `python scripts/run_phase5.py --output results/phase5-v2`, lalu `python scripts/plot_phase5.py --results-dir results/phase5-v2`. Artefak yang sudah dijalankan ada di `results/phase5/`. Gunakan folder keluaran baru agar hasil sebelumnya tidak tertimpa.

- [Hasil Phase 5](results/phase5/phase5_summary.md) · [Alur izin](docs/leave_management_workflow.md) · [Formula gangguan](docs/schedule_disruption.md)
- [Penjadwalan ulang](docs/phase5_dynamic_rescheduling.md) · [Desain eksperimen](docs/rescheduling_experiment_design.md) · [Kontrak layanan Phase 6](docs/application_service_contract.md)
