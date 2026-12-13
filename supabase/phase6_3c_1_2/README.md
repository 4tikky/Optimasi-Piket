# Paket operator Phase 6.3C.1.2

## 01 · Preflight sekarang

Salin seluruh [01_preflight_sql_editor.sql](01_preflight_sql_editor.sql) ke Supabase SQL Editor proyek yang telah dipastikan. Jalankan sekali. Hasil yang diharapkan adalah `P6312 PIKETOPT_READ_ONLY_PREFLIGHT_COMPLETE` dengan JSON di bagian DETAIL. Akhiran ini disengaja agar Dashboard memperlihatkan hasil tanpa mengandalkan grid setelah ROLLBACK. Transaksi sudah READ ONLY sebelum query dan dibatalkan. Jika Dashboard memotong DETAIL atau melaporkan error lain, tahan keputusan dan gunakan [varian grid/Psycopg](../phase6_3c_1_1/preflight.sql) melalui runtime operator yang sah. Hindari membagikan payload mentah dengan ID internal. Kirim ringkasan jumlah, status dan kategori.

## 02 · Setelah perbaikan dan persetujuan

Jalankan migrasi yang disetujui dengan runner resmi `backend.app.db.migrate`. Runner mengambil advisory lock dan mencatat ledger dalam transaksi yang sama setelah setiap SQL berhasil. File SQL forward tersedia di [migrations](../migrations/). Jangan menempelkan file forward secara terpisah ke SQL Editor atau menulis ledger dengan tangan. Fencing, backup dan urutan rilis ada di [checklist operator](../../docs/phase6_3c_1_2_operator_checklist.md).

## 03 · Setelah migrasi yang disetujui

Baca [validate.sql](../phase6_3c_1_1/validate.sql), lalu ulangi inventaris 01 dan bandingkan terhadap sebelum migrasi. Gunakan kriteria pass dan stop di checklist. Pada fase ini hanya langkah 01 yang boleh dijalankan terhadap hosted.

Untuk rilis hotfix, verifikasi ledger sampai `202612130004_temporal_integrity.sql` dan ikuti handoff rilis.
