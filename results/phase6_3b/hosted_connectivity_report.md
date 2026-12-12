# Phase 6.3B · Konektivitas hosted

## Status produksi

Pengguna mengonfirmasi deployment Railway aktif, CA Supabase resmi sudah dipasang, dan frontend Vercel produksi memakai branch `phase-6.3b`. Guard runtime mempertahankan Supabase Session Pooler port 5432 dan `sslmode=verify-full`. HTTP readiness menguji akses backend ke tabel profil. Rantai sertifikat dari koneksi internal Railway tidak diinspeksi secara terpisah saat finalisasi. [Backend Railway](https://optimasi-piket-production.up.railway.app) · [Frontend Vercel](https://piketopt.vercel.app/)

## Pemeriksaan HTTP independen

| Request | Hasil |
| --- | --- |
| Railway `GET /health` | 200, `status=ok` |
| Railway `GET /ready` | 200, `status=ready` |
| Railway `GET /docs` dan `GET /openapi.json` | Keduanya 200. Respons memuat markup Swagger dan OpenAPI 3.1.0. |
| Railway `GET /api/v1/me` tanpa token | 401 `AUTH_REQUIRED` |
| Vercel `GET /`, `/masuk`, `/pengurus`, `/santri`, `/pengurus/reguler`, dan `/santri/riwayat` | Enam rute memberi 200 dan memuat entrypoint SPA. Tes ini memeriksa routing HTTP tanpa membuka data dashboard. |
| `OPTIONS /api/v1/me` dari origin produksi | 200, `Access-Control-Allow-Origin` cocok dan header `Authorization` diizinkan. |
| `OPTIONS /api/v1/me` dari origin pembanding di luar allowlist | 400 tanpa `Access-Control-Allow-Origin`. |
| `GET /api/v1/me` tanpa token dengan kedua origin | Keduanya 401. Header `Access-Control-Allow-Origin` diberikan hanya kepada origin produksi. |

Semua pemeriksaan finalisasi bersifat read-only dan tidak membawa kredensial. Tidak ada migrasi, seed, atau mutasi hosted. [Bukti login pengguna](authentication_report.md)

## Temuan dan diagnostik

Handler `psycopg.Error` sebelumnya mengembalikan HTTP 503 lebih dulu untuk `OperationalError` dan `QueryCanceled`. Akibatnya, kedua kegagalan tidak mencapai perintah logging untuk error PostgreSQL lainnya. Koreksi menulis kategori, kelas exception, dan SQLSTATE yang valid sebelum mengirim respons publik generik. Klasifikasi memakai SQLSTATE jika tersedia dan tanda pesan libpq yang dikenal bila SQLSTATE tidak tersedia. Teks driver hanya diperiksa secara internal.

Mode `--probe` dan flag startup `PIKETOPT_DB_STARTUP_PROBE=1` menggunakan pembacaan profil dalam transaksi read-only. Probe tidak memberi tahu apakah database sudah menyelesaikan seluruh setup. Validasi SQL manual pengguna tetap menjadi bukti untuk setup yang sudah selesai. Guard deployment mempertahankan Session Pooler 5432 dan `sslmode=verify-full`. Timeout koneksi tetap lima detik hingga ada pengukuran dari Railway. Tidak ada percobaan TCP langsung ke Supabase dari Cloud atau perubahan pada data hosted.

## Hotfix CA Supabase

`SUPABASE_DB_CA_CERT` menerima bundle PEM opsional. Validator menolak input kosong, materi selain sertifikat CA yang valid, private key, serta sertifikat kedaluwarsa atau belum berlaku. File dibuat di direktori privat sementara dengan mode 0700 dan izin file 0600. DSN efektif yang sama digunakan aplikasi, probe startup, dan inspeksi PostgreSQL. Port 5432, proyek, hostname pooler, dan `sslmode=verify-full` tetap divalidasi. Hotfix tidak mengunduh atau mengganti CA secara otomatis. Operator mengambil CA resmi dari Dashboard Supabase.

Label baru membedakan kegagalan parsing CA, rantai trust, hostname, masa berlaku, dan TLS umum jika driver menyediakan petunjuk. Pesan `certificate verify failed` tanpa detail tetap memakai kategori umum. Sebelum hotfix, `/ready` masih memberi 503. Setelah CA resmi dipasang, pengguna melaporkan readiness pulih dan pemeriksaan HTTP independen mengembalikan 200.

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
