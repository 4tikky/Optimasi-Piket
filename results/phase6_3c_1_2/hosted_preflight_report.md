# Preflight Supabase Phase 6.3C.1.2

**Status BLOCKED sebelum koneksi.** Runtime memiliki DATABASE_URL dan project reference pada konfigurasi cocok, tetapi host tidak cocok pola Session Pooler yang diterima alat dan `sslmode` bukan `verify-full`. CA Supabase khusus juga tidak ditemukan sebagai variabel runtime. Validasi DSN menolak sebelum TCP atau pembukaan sesi PostgreSQL. Ketersediaan jaringan saat ini tidak dapat disimpulkan dari hasil ini. Mode TLS tetap dipertahankan.

Belum ada hasil inventaris hosted Phase 6.3C.1.2. Laporan validasi manual Phase 6.3A dan observasi UAT lama memberikan konteks; jumlah komitmen, draf dan jadwal sekarang belum diverifikasi. Tidak ada perintah SQL yang dikirim ke hosted.

## Pemeriksaan lokal

- PostgreSQL 16.2 mengembalikan `transaction_read_only=on` untuk SQL grid. Fixture sebelum upgrade memuat satu permintaan PENDING sintetis, satu versi Reguler di atas dua, dan 583 eksekusi historis. Inventaris mendeteksi ketiganya.
- Empat entri ledger muncul setelah upgrade. Inventaris menunjukkan 24 relasi pada baseline dan 27 setelah upgrade, termasuk tabel ledger. Permintaan PENDING, versi lama, jadwal dan hitungan eksekusi yang ditanam tetap terdokumentasi setelah upgrade.
- Varian Dashboard mengembalikan `P6312` dan JSON pada DETAIL di PostgreSQL lokal melalui Psycopg. Hasil tampilan di Supabase Dashboard masih menunggu percobaan operator.
- Paket menggunakan satu snapshot repeatable read dan tidak mengumpulkan identitas akun, isi catatan atau kredensial. ID rekaman internal tersedia untuk rekonsiliasi terbatas.

Jalankan hanya langkah 01 di paket Supabase. Catat server, read-only, ledger, kategori status dan jumlah. Simpan ID internal untuk Pengurus. Tahan tindakan jika ada kegagalan lain atau DETAIL yang terpotong.
