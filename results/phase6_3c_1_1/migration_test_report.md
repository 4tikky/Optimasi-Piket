# Pengujian migrasi operasional

Checkpoint A–B diuji dari pohon Git staged di direktori terpisah, dengan DSN runtime hosted dikeluarkan. Suite Python menghasilkan 155 lulus dalam 111,56 detik. Terdapat satu peringatan deprekasi Starlette. Suite ini mencakup instalasi baru, upgrade data dengan permintaan tiga pekerja, komitmen APPROVED dan PENDING dari skema lama, transaksi gagal yang dibatalkan, CHECK tulis baru, RLS dan ACL bawaan terhadap tiga peran klient, serta kapasitas tujuh.

Verifikasi Phase 6.3A menggunakan batas migrasi kanonis untuk menguji kesetaraan installer SQL v2.0.2. Migrasi operasional diverifikasi tersendiri. Database hosted tidak dihubungi.

Paket akhir juga diuji secara lokal melalui Psycopg pada PostgreSQL 17.12. Preflight atas fixture versi lama menemukan satu baris R001 minggu 5 dengan tiga pekerja dan 98 komitmen APPROVED. Setelah upgrade, ledger memuat baseline dan ketiga migrasi forward. CHECK baru masih NOT VALID dan berlaku pada tulis baru. Semua tiga tabel baru memiliki RLS aktif dan daftar peran tak semestinya kosong. Trigger batas pekerja versi jadwal aktif. R001 historis tetap tiga dan 583 event pelaksanaan tetap ada. PostgreSQL 16.2 diperiksa melalui suite regresi lokal yang lengkap.
