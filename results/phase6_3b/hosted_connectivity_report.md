# Phase 6.3B · Status konektivitas PostgreSQL hosted

| Bukti | Status |
|---|---|
| Pemasangan database Supabase | Phase 6.3A melaporkan 72/72 SQL PASS, 23 tabel, 5 trigger noninternal, ledger dan seed sintetis tersedia. |
| Backend Railway HTTPS | Pengguna mengonfirmasi deployment berhasil pada domain `optimasi-piket-production.up.railway.app`. |
| DNS, TCP port 5432, TLS, autentikasi PostgreSQL, dan izin dari Railway | Penyebab spesifik belum terkonfirmasi. Jalankan probe read-only dari runtime Railway atau aktifkan satu kali saat startup. |
| HTTP hosted | Pengguna melaporkan `/health` OK, Swagger UI tersedia, dan `/api/v1/me` tanpa token memberi `AUTH_REQUIRED`. Pembacaan ulang HTTP publik `/ready` mengembalikan 503 `DATABASE_UNAVAILABLE`. |
| Vercel dan CORS lintas origin hosted | Belum dibuat atau diuji. Origin nyata akan dimasukkan setelah publikasi disetujui. |

## Temuan dan diagnostik

Handler `psycopg.Error` sebelumnya mengembalikan HTTP 503 lebih dulu untuk `OperationalError` dan `QueryCanceled`. Akibatnya, kedua kegagalan tidak mencapai perintah logging untuk error PostgreSQL lainnya. Koreksi menulis kategori, kelas exception, dan SQLSTATE yang valid sebelum mengirim respons publik generik. Klasifikasi memakai SQLSTATE jika tersedia dan tanda pesan libpq yang dikenal bila SQLSTATE tidak tersedia. Teks driver hanya diperiksa secara internal.

Mode `--probe` dan flag startup `PIKETOPT_DB_STARTUP_PROBE=1` menggunakan pembacaan profil dalam transaksi read-only. Probe tidak memberi tahu apakah database sudah menyelesaikan seluruh setup. Validasi SQL manual pengguna tetap menjadi bukti untuk setup yang sudah selesai. Guard deployment mempertahankan Session Pooler 5432 dan `sslmode=verify-full`. Timeout koneksi tetap lima detik hingga ada pengukuran dari Railway. Tidak ada percobaan TCP langsung ke Supabase dari Cloud atau perubahan pada data hosted.

[Diagnosis jaringan sebelumnya](../phase6_1_1/network_diagnostics.md) · [Cara mengambil log Railway](../../docs/phase6_3b_deployment_guide.md#diagnostik-postgresql-dari-runtime-railway)

## Verifikasi lokal hotfix

- 140 tes Python lulus, mencakup 119 regresi awal dan 21 tes diagnostik. TypeScript dan 9 tes frontend lulus.
- Uji PostgreSQL lokal menunjukkan transaksi probe read-only menolak operasi tulis. Pengujian memeriksa klasifikasi DNS/TCP/TLS, autentikasi, izin dan timeout, serta memastikan DSN, kata sandi, token, dan pesan exception mentah tidak muncul pada respons atau log.
- Smoke Uvicorn lokal mencatat satu baris startup saat tabel profil belum ada. `/health` tetap 200 dan `/ready` memberi 503. Setelah setup schema pada database lokal sekali pakai, `/ready` memberi 200. Hasil ini tidak menetapkan status database hosted.
