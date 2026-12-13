# Pengujian migrasi operasional

Checkpoint A–B diuji dari pohon Git staged di direktori terpisah, dengan DSN runtime hosted dikeluarkan. Suite Python menghasilkan 155 lulus dalam 111,56 detik. Terdapat satu peringatan deprekasi Starlette. Suite ini mencakup instalasi baru, upgrade data dengan permintaan tiga pekerja, komitmen APPROVED dan PENDING dari skema lama, transaksi gagal yang dibatalkan, CHECK tulis baru, RLS dan ACL bawaan terhadap tiga peran klient, serta kapasitas tujuh.

Verifikasi Phase 6.3A menggunakan batas migrasi kanonis untuk menguji kesetaraan installer SQL v2.0.2. Migrasi operasional diverifikasi tersendiri. Database hosted tidak dihubungi.
