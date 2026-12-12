# Phase 6.3B · Status konektivitas PostgreSQL hosted

| Bukti | Status |
|---|---|
| Pemasangan database Supabase | Phase 6.3A melaporkan 72/72 SQL PASS, 23 tabel, 5 trigger noninternal, ledger dan seed sintetis tersedia. |
| Backend Railway HTTPS | Pengguna mengonfirmasi deployment berhasil pada domain `optimasi-piket-production.up.railway.app`. |
| DNS, TCP port 5432, TLS, autentikasi PostgreSQL, dan izin dari Railway | Log startup Railway yang dilaporkan pengguna mengklasifikasikan kegagalan sebagai `tls_certificate_verification_failure`. Rantai atau hostname spesifik belum teridentifikasi. |
| HTTP hosted | Pengguna melaporkan `/health` OK, Swagger UI tersedia, dan `/api/v1/me` tanpa token memberi `AUTH_REQUIRED`. Pembacaan ulang HTTP publik `/ready` mengembalikan 503 `DATABASE_UNAVAILABLE`. |
| Vercel dan CORS lintas origin hosted | Belum dibuat atau diuji. Origin nyata akan dimasukkan setelah publikasi disetujui. |

## Temuan dan diagnostik

Handler `psycopg.Error` sebelumnya mengembalikan HTTP 503 lebih dulu untuk `OperationalError` dan `QueryCanceled`. Akibatnya, kedua kegagalan tidak mencapai perintah logging untuk error PostgreSQL lainnya. Koreksi menulis kategori, kelas exception, dan SQLSTATE yang valid sebelum mengirim respons publik generik. Klasifikasi memakai SQLSTATE jika tersedia dan tanda pesan libpq yang dikenal bila SQLSTATE tidak tersedia. Teks driver hanya diperiksa secara internal.

Mode `--probe` dan flag startup `PIKETOPT_DB_STARTUP_PROBE=1` menggunakan pembacaan profil dalam transaksi read-only. Probe tidak memberi tahu apakah database sudah menyelesaikan seluruh setup. Validasi SQL manual pengguna tetap menjadi bukti untuk setup yang sudah selesai. Guard deployment mempertahankan Session Pooler 5432 dan `sslmode=verify-full`. Timeout koneksi tetap lima detik hingga ada pengukuran dari Railway. Tidak ada percobaan TCP langsung ke Supabase dari Cloud atau perubahan pada data hosted.

## Hotfix CA Supabase

`SUPABASE_DB_CA_CERT` menerima bundle PEM opsional. Validator menolak input kosong, materi selain sertifikat CA yang valid, private key, serta sertifikat kedaluwarsa atau belum berlaku. File dibuat di direktori privat sementara dengan mode 0700 dan izin file 0600. DSN efektif yang sama digunakan aplikasi, probe startup, dan inspeksi PostgreSQL. Port 5432, proyek, hostname pooler, dan `sslmode=verify-full` tetap divalidasi. Hotfix tidak mengunduh atau mengganti CA secara otomatis. Operator mengambil CA resmi dari Dashboard Supabase.

Label baru membedakan kegagalan parsing CA, rantai trust, hostname, masa berlaku, dan TLS umum jika driver menyediakan petunjuk. Pesan `certificate verify failed` tanpa detail tetap memakai kategori umum. Pembacaan HTTP eksternal sebelum publikasi hotfix masih memberi `503 DATABASE_UNAVAILABLE` pada `/ready`. CA resmi belum dikonfigurasi oleh pemilik layanan dan hasil readiness setelah pemasangan belum tersedia.

[Pasang CA di Railway](../../docs/phase6_3b_deployment_guide.md#pasang-ca-resmi-supabase-di-railway) · [Cara mengambil log Railway](../../docs/phase6_3b_deployment_guide.md#diagnostik-postgresql-dari-runtime-railway)

## Verifikasi lokal hotfix

- 140 tes Python lulus, mencakup 119 regresi awal dan 21 tes diagnostik. TypeScript dan 9 tes frontend lulus.
- Uji PostgreSQL lokal menunjukkan transaksi probe read-only menolak operasi tulis. Pengujian memeriksa klasifikasi DNS/TCP/TLS, autentikasi, izin dan timeout, serta memastikan DSN, kata sandi, token, dan pesan exception mentah tidak muncul pada respons atau log.
- Smoke Uvicorn lokal mencatat satu baris startup saat tabel profil belum ada. `/health` tetap 200 dan `/ready` memberi 503. Setelah setup schema pada database lokal sekali pakai, `/ready` memberi 200. Hasil ini tidak menetapkan status database hosted.

### Verifikasi lokal hotfix CA

- 153 tes Python lulus, termasuk seluruh 140 tes sebelumnya. TypeScript, sembilan tes frontend, dan build produksi lulus.
- Fixture PostgreSQL 17 lokal ber-TLS menerima CA yang cocok dengan `verify-full` dan menolak CA lain serta hostname yang tidak cocok.
- Uji pada image Railway lokal mengonfirmasi proses non-root dapat membuat serta membaca file CA privat, dengan `verify-full` tetap aktif. Sertifikat pada uji ini dibuat khusus untuk fixture lokal.
- Pengujian memastikan probe startup dan `/ready` memakai DSN efektif yang sama serta log konfigurasi tidak memuat DSN, isi PEM, atau private key.
