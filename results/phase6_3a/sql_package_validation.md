# Validasi lokal · Paket Supabase Phase 6.3A

Branch lokal `phase-6.3a` memakai base `4f8dcbc3cab7f2a9f5430ea931206f0491176d74` dari `origin/main`, hasil merge PR #3 yang memuat implementasi Phase 6.2 `589e80826185a92a5ac1ffc519d36ebc4a8346b3`. Seluruh implementasi dan artefak riset dari base tetap tersedia. Migrasi asli, importer, data, dan aplikasi frontend/backend tidak diubah oleh paket.

## Pengujian paket

Paket diuji pada PostgreSQL 16.2 yang dibuat ulang untuk pengujian, melalui Unix socket. `DATABASE_URL` dan `PIKETOPT_TEST_DSN` dilepas dari proses pengujian. Database referensi dibuat terpisah dengan `backend.app.db.migrate()` dan `scripts.import_demo_data.seed()`. Tiga UUID sintetis di tabel lokal `auth.users` dipakai untuk menguji referensi dan penolakan konflik. Fixture Auth berada di kode tes, di luar paket SQL dashboard.

| Pemeriksaan | Hasil |
| --- | --- |
| Ketujuh file | Dieksekusi dengan `psql -X -v ON_ERROR_STOP=1`. Semua pemeriksaan validasi pada pemasangan bersih lulus. |
| Definisi skema | Manifest katalog PiketOpt cocok dengan migrasi kanonik. Terverifikasi 23 tabel, 23 PK, 40 FK, 96 constraint total, 43 indeks, dua fungsi, dan lima trigger noninternal. |
| RLS dan grants | RLS aktif pada 23 tabel. `02` mendeteksi penonaktifan RLS dan grant tingkat kolom yang sengaja dimasukkan pada fixture. Query langsung sebagai `authenticated` ditolak. |
| Integritas data | Snapshot semua kolom dari semua 23 tabel sama dengan referensi Python setelah impor. JSONB dan waktu diuji sebagai nilai PostgreSQL. Membership dengan ID santri yang tidak valid ditolak. `04` memakai checksum isi tabel dan memeriksa total serta relasi. |
| Repetisi dan data yang sudah ada | `01` menolak pemasangan ulang. `03` dapat diulang dengan isi seed yang persis sama dan menolak seed parsial atau bentrok. Profil yang sama dapat ditautkan ulang. UUID kosong, Auth ID tak dikenal, ID santri tidak memenuhi syarat, dan konflik profil ditolak. |
| Rollback | Galat yang disuntik sebelum commit mengembalikan seluruh schema atau seluruh seed pada database uji masing-masing. |
| Ledger | `01` mencatat `202612120001_backend.sql` hanya setelah perbandingan skema dan grants lulus. Migrator Python dapat dijalankan sesudahnya tanpa mengulang DDL. Benturan versi di ledger CLI ditolak. Entri CLI untuk versi berbeda tetap utuh. |

## Isi sintetis yang diverifikasi

| Data | Jumlah |
| --- | ---: |
| Semester aktif `2026-GENAP` | 1 |
| Kompleks | 5 |
| Santri sintetis dan membership | 98 masing-masing |
| Komitmen disetujui | 98 |
| Slot reguler | 24 |
| Komitmen terbesar pada satu slot | 5 |
| Pekan input | 1, yakni pekan 5 |
| Ketersediaan pekan 5 | 2.352 |
| Baris kebutuhan reguler pekan 5 | 24 |
| Total kebutuhan petugas reguler pekan 5 | 46 |
| Katalog tugas dan baris tugas Roan pekan 5 | 44 masing-masing |
| Peserta Roan berstatus `TERSEDIA` | 98 |
| Total kapasitas Roan `AKTIF` | 98 |
| Penggabungan tugas Roan | 0 |
| Pelaksanaan historis sintetis terkonfirmasi | 583 |
| Jadwal, penugasan, izin, atau pelaksanaan operasional | 0 |

Distribusi kompleks adalah AB Atas 24, AB Bawah 17, DS Atas 26, DS Bawah 14, dan NI 17. Distribusi sejarah pekan 1–4 adalah 146, 146, 146, dan 145. Importer hanya mengambil riwayat sebelum pekan target yang telah dikonfirmasi. File validasi ini ditujukan untuk keadaan awal setelah setup. Perubahan operasional yang sah dapat mengubah hasil hitungan atau checksum dari patokan awal.

## Ketentuan hosted

Tidak ada percobaan ulang koneksi TCP hosted dan tidak ada SQL yang diterapkan ke proyek hosted selama Phase 6.3A. Hasil lokal membuktikan skema dan perilaku SQL pada PostgreSQL 16.2. Versi PostgreSQL lain dapat menghasilkan representasi katalog berbeda dan memerlukan pemeriksaan sebelum melanjutkan. Paparan Data API ditinjau melalui Dashboard. Pembuatan akun hosted, login nyata, JWKS, refresh token, dan konektivitas FastAPI dengan PostgreSQL hosted masih perlu diverifikasi. [Panduan Dashboard](../../docs/phase6_3a_manual_supabase_setup.md) · [Hasil pengujian](test_report.txt)
