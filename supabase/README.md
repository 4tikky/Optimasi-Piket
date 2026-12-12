# Migrasi PostgreSQL dan Supabase

`migrations/202612120001_backend.sql` membuat schema privat `piketopt` dan mengaktifkan RLS. Data API tidak perlu memasukkan schema ini ke daftar schema yang diekspos. Gunakan satu pelacak migrasi per database. Pada PostgreSQL lokal, jalankan `python -m backend.app.db` untuk menerapkan file SQL secara transaksional dan mencatat versi di `piketopt_meta.migrations`. Pada proyek Supabase yang telah disetujui, gunakan Supabase CLI dan pertahankan riwayat migrasi yang dikelola CLI.

`seed.sql` sengaja tidak menulis data. Jalankan `python -m scripts.import_demo_data` hanya pada database demo. Impor dan tautan profil merupakan langkah terpisah agar database baru tidak berisi akun atau hak akses bawaan. Lihat [panduan backend](../backend/README.md) dan [skema](../docs/database_schema.md).

## Proyek hosted terpilih

Sebelum menerapkan migrasi pada `lfgwrosendlnlqpznypr`, jalankan pemeriksaan katalog read-only dan cocokkan ledger migrasi. Mode `--hosted-project` pada impor sintetis memerlukan skema yang telah dimigrasi secara terpisah. Untuk menautkan profil demo yang sudah dibuat lewat dashboard, gunakan `--hosted-project` dengan `--link-existing`. [Urutan dan persetujuan operasi](../docs/hosted_supabase_runbook.md)
