# Handoff frontend Phase 6.2

**CONDITIONAL GO untuk pengembangan lokal.** Gunakan FastAPI, PostgreSQL lokal, dan data sintetis. Migrasi PostgreSQL hosted, provisioning akun hosted, dan verifikasi autentikasi hosted nyata dijadwalkan untuk Phase 6.3.

## Menjalankan backend lokal

1. Siapkan PostgreSQL dengan Docker Compose sesuai panduan backend. Muat konfigurasi lokal dari `.env.example` melalui berkas `.env` privat. Pastikan `DATABASE_URL` proses API menunjuk PostgreSQL lokal, terutama bila runtime Cloud sudah memasok DSN hosted.
2. Mulai FastAPI dan periksa `GET /health`, `GET /ready`, serta `GET /openapi.json`. Gunakan OpenAPI sebagai kontrak antarmuka. Untuk alur yang bergantung tanggal, gunakan fixture tes PostgreSQL terisolasi.
3. Untuk login manual, gunakan Supabase Auth lokal atau akun demo yang disetujui dan tautkan UUID pengguna ke profil PostgreSQL lokal. Set `VITE_SUPABASE_URL` dan `VITE_SUPABASE_PUBLISHABLE_KEY` sesuai layanan Auth yang dipilih.

OpenAPI lokal memuat 57 path. Kedua origin dev menerima preflight CORS dan `GET /api/v1/me` tanpa token memberi HTTP 401. [Setup backend](../../backend/README.md) · [Hasil diagnosis](network_diagnostics.md)

## Referensi konfigurasi publik proyek hosted

```dotenv
VITE_API_BASE_URL=http://localhost:8000
VITE_SUPABASE_URL=https://lfgwrosendlnlqpznypr.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_P7OG-KyjM_BozyTxeWNb2Q_1ZkkFe5g
```

Untuk pengembangan lokal, gunakan origin `http://localhost:5173` atau `http://127.0.0.1:5173` sesuai `CORS_ORIGINS` di backend. Endpoint Auth dan JWKS proyek hosted dapat dijangkau, sedangkan login dan pemetaan akun demo hosted belum terverifikasi.

1. Login lewat Supabase JS `signInWithPassword` memakai akun yang disetujui.
2. Kirim access token ke FastAPI dengan header `Authorization: Bearer <access_token>`. Tambahkan `Content-Type: application/json` pada request JSON.
3. Panggil `GET /api/v1/me`. Gunakan `role` yang diberikan API untuk merutekan `ADMIN` ke dashboard pengurus dan `STUDENT` ke dashboard santri. Gunakan `student_id` yang dikembalikan API untuk konteks milik santri.
4. Untuk 401, periksa atau refresh sesi melalui SDK bila sesuai, lalu minta login ulang jika sesi tidak valid. Untuk 403, tampilkan penolakan akses atau informasi bahwa profil aktif belum tertaut. Terapkan otorisasi operasional melalui FastAPI. Gunakan Swagger dan kontrak API untuk endpoint operasional.

[Kontrak HTTP](../../docs/api_contract.md) · [Otorisasi](../../docs/auth_and_authorization.md) · [Status hosted](../phase6_1/hosted_supabase_report.md)
