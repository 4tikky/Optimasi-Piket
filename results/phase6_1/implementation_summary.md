# Implementasi Phase 6.1

Backend PiketOpt mencakup autentikasi JWT, data induk, komitmen, input minggu, optimasi Reguler dan Roan, publikasi, izin, revisi, konfirmasi aktual, dashboard, dan arsip akademik. Baseline repositori yang ditinjau adalah commit Phase 5 `03d6a3c`. Modul domain `src/piketopt`, konfigurasi terpilih, dataset, notebook, dan hasil eksperimen terdahulu dipertahankan.

| Area | Implementasi |
| --- | --- |
| API | `backend/app` berisi factory FastAPI, autentikasi terpusat, model input, rute operasi, dan analitik. Swagger serta OpenAPI tersedia secara publik. |
| PostgreSQL | `supabase/migrations` membuat 23 tabel privat dan RLS. Versi, posisi, eksekusi, dan audit mengandalkan trigger serta constraint untuk integritas. |
| Integrasi domain | `backend/app/workflow.py` membangun ulang layanan Phase 5 dari database. `backend/app/optimizer.py` menjalankan konfigurasi Phase 4 dalam proses berbatas waktu dan menyimpan metrik serta draf. |
| Seed | `scripts/import_demo_data.py` memvalidasi serta mengimpor skenario B ke database demo. `scripts/create_demo_users.py` menautkan autentikasi ke akun sintetis. |
| Pengoperasian lokal | `compose.yaml`, `backend/Dockerfile`, `.env.example`, `scripts/run_backend.py` dan `scripts/validate_database.py`. |
| Verifikasi | `backend/tests/test_persisted_api.py` serta 78 pengujian existing. Laporan smoke dan validasi PostgreSQL menyertakan hasil yang diamati. |

Pemisahan auth diterapkan dari profil PostgreSQL. Riwayat lintas semester tersimpan tetapi ledger operasional dibatasi ke semester yang sedang dihitung. Persetujuan dan preview berbasis versi, konfirmasi pelaksanaan terminal bersifat idempoten, dan Roan memakai hasil Reguler yang telah terkonfirmasi. Dashboard riset membaca arsip eksperimen yang sudah ada dan melabelinya sebagai sintetis.

Kontrak HTTP dan pemisahan peran siap dipakai untuk pengembangan antarmuka Phase 6.2. Validasi dengan JWKS dan access token dari Supabase nyata masih diperlukan sebelum pemakaian operasional. Eksekusi optimasi sinkron adalah pilihan MVP dengan batas proses, reservasi dan hasil yang tersimpan, serta pemulihan reservasi kedaluwarsa pada pengajuan berikutnya. Tidak ada perubahan frontend atau deployment.

- Arsitektur dan alur domain. [Arsitektur backend](../../docs/phase6_1_backend_architecture.md)
- ERD, integritas, dan migrasi. [Skema PostgreSQL](../../docs/database_schema.md)
- Kontrak endpoint dan desain peran. [API](../../docs/api_contract.md) · [Autentikasi](../../docs/auth_and_authorization.md)
- Bukti pengujian. [Pengujian](test_report.txt) · [Smoke API](api_smoke_test_report.md) · [Validasi database](database_validation_report.md)
- Reproduksi lokal dan persiapan Supabase. [Panduan backend](../../backend/README.md) · [Persiapan deployment](../../docs/deployment_preparation.md)
