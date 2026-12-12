# Diagnosis konektivitas Supabase Phase 6.1.1

Basis kode PiketOpt adalah commit `e9ed26b` pada branch `phase-6.1.1`. Percobaan menggunakan konfigurasi runtime. Host sesuai format shared pooler Supabase, akhiran nama pengguna sesuai referensi proyek, dan origin Auth menunjuk proyek yang sama. Karakter khusus pada URI dinormalisasi di memori. Laporan ini tidak memuat DSN, kredensial, atau alamat IP.

**CONDITIONAL GO.** Phase 6.2 dapat memakai backend dan PostgreSQL lokal. Migrasi PostgreSQL hosted, provisioning akun hosted, dan verifikasi autentikasi hosted nyata dilanjutkan pada Phase 6.3.

## Hasil aktual

| Pemeriksaan | Hasil |
| --- | --- |
| Session Pooler, TCP 5432 | Dua alamat IPv4 hasil DNS sama-sama menolak koneksi dengan `ECONNREFUSED` (errno 111). |
| Transaction Pooler, TCP 6543 pada host yang sama | Kedua alamat IPv4 sama-sama menolak koneksi dengan `ECONNREFUSED`. |
| PostgreSQL, TLS, dan skema pada 6543 | Percobaan SQL tidak dijalankan karena prasyarat TCP gagal. Parameter yang sudah disiapkan adalah `sslmode=verify-full` dan `prepare_threshold=None`. TLS, autentikasi, serta katalog dan ledger hosted belum terverifikasi. |
| Kontrol jaringan | JWKS Supabase Auth melalui HTTPS menghasilkan HTTP 200. Status publik Supabase melaporkan **All Systems Operational** saat diperiksa. Cloud Environment melaporkan kebijakan jaringan `unrestricted` dan tidak menyediakan diagnostik jaringan tambahan. |

Penolakan terjadi sebelum TLS dan autentikasi PostgreSQL. Supabase menjelaskan bahwa IP ban Fail2ban dapat menyebabkan gejala serupa. Network Restrictions database juga berlaku untuk kedua port pooler, sementara Auth melalui HTTPS dapat tetap merespons. Hasil dari workspace ini belum membedakan pembatasan jalur TCP, allowlist database, IP ban sementara, atau penolakan spesifik endpoint. Pemilik proyek dapat membaca **Database Settings → Network Restrictions** dan **Banned IPs**, lalu mencocokkannya dengan IP egress workspace jika diketahui. Daftar tersebut tidak diakses atau diubah. [Network Restrictions](https://supabase.com/docs/guides/platform/network-restrictions) · [Panduan ECONNREFUSED dan Fail2ban](https://supabase.com/kb/troubleshooting/error-connection-refused-when-trying-to-connect-to-supabase-database-hwG0Dr) · [Status Supabase](https://status.supabase.com/)

## Kompatibilitas Transaction Pooler

| Bagian | Penilaian berdasarkan kode dan dokumentasi |
| --- | --- |
| Driver dan prepared statement | SDK backend memakai psycopg 3.3.10, libpq 18.7. Pemanggilan `psycopg.connect` aplikasi memakai default `prepare_threshold=5`. Shared pooler Supabase dalam mode transaksi tidak mendukung prepared statement, sehingga jalur aplikasi ke 6543 memerlukan `prepare_threshold=None` dan verifikasi berulang sebelum dinyatakan kompatibel. |
| Transaksi dan pengaturan sesi | `Database.transaction()` menyimpan seluruh unit kerja dalam satu konteks koneksi/transaksi. `SET LOCAL search_path` dan `SET LOCAL statement_timeout` berlaku per transaksi. Bentuk ini sesuai dengan model pooling transaksi secara konsep, tanpa bukti integrasi pada pooler hosted ini. |
| Locking | Operasi memakai `FOR UPDATE`/`FOR SHARE` dan `pg_advisory_xact_lock` dalam transaksi yang sama. Lock berakhir ketika transaksi selesai; jalur tulis dan konkurensi harus diuji terpisah pada lingkungan uji sebelum 6543 dipakai untuk operasional. |
| Migrasi | Migrator memakai advisory lock tingkat transaksi, DDL, dan ledger `piketopt_meta.migrations`. Validasi DSN hosted yang ada membatasi port ke 5432. Pertahankan Direct atau Session Pooler terverifikasi untuk migrasi dan periksa ledger sebelum persetujuan penerapan. |

Tidak ada perubahan konfigurasi pooler, kredensial, migrasi, data hosted, atau riwayat Git. [Supabase Connecting to Postgres](https://supabase.com/docs/guides/database/connecting-to-postgres)

## Jalur lokal untuk Phase 6.2

Dengan DSN hosted dikeluarkan dari proses tes, suite PostgreSQL lokal terisolasi lulus **95 tes**. Pemeriksaan tambahan pada database sementara mengonfirmasi HTTP 200 untuk `/health`, `/ready`, dan `/openapi.json` (57 path), HTTP 401 untuk `/api/v1/me` tanpa token, dan preflight CORS HTTP 200 dari kedua origin dev.

1. Gunakan template lokal `.env.example` dan pastikan `DATABASE_URL` proses FastAPI menunjuk PostgreSQL lokal. Runtime Cloud menyediakan DSN hosted secara bawaan; gunakan konfigurasi lokal eksplisit sebelum memulai API. Compose memakai service `db`; proses FastAPI di host menggunakan loopback. Bila memakai database lokal yang sudah disiapkan, cek `GET /ready`.
2. Jalankan backend dari root repositori sesuai README. Gunakan `VITE_API_BASE_URL=http://localhost:8000` untuk dev dan `/openapi.json` untuk kontrak. Origin dev yang diperiksa adalah `http://localhost:5173` dan `http://127.0.0.1:5173`.
3. Pertahankan login Supabase dan kontrol role lewat Bearer token serta `GET /api/v1/me`. Untuk login manual, gunakan akun Auth lokal/demo yang sesuai dan tautkan UUID ke profil PostgreSQL lokal. Fixture pengujian menyuntikkan identitas dalam mode test saja.
4. Pakai seed sintetis dan PostgreSQL lokal untuk alur antarmuka. Dataset historis tidak cocok untuk publikasi tugas lewat jam server sekarang. Gunakan fixture uji untuk workflow yang bergantung tanggal. Phase 6.2 dapat disiapkan secara lokal, dengan verifikasi login dan data hosted tetap tertunda.

[Setup lokal FastAPI](../../backend/README.md) · [Kontrak API](../../docs/api_contract.md) · [Handoff frontend](frontend_handoff.md)
