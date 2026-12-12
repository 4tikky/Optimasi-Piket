# Handoff frontend Phase 6.2

## Konfigurasi publik

```dotenv
VITE_API_BASE_URL=http://localhost:8000
VITE_SUPABASE_URL=https://lfgwrosendlnlqpznypr.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_P7OG-KyjM_BozyTxeWNb2Q_1ZkkFe5g
```

Gunakan origin dev `http://localhost:5173` atau `http://127.0.0.1:5173`, sesuai `CORS_ORIGINS` di backend. Base URL API di atas adalah rencana localhost untuk pengembangan. Hosted Auth dan JWKS dapat dijangkau. Akun demo hosted belum tersedia untuk verifikasi, jadi belum ada identitas demo login yang tervalidasi.

1. Login lewat Supabase JS `signInWithPassword` memakai akun yang disetujui.
2. Kirim access token ke FastAPI dengan header `Authorization: Bearer <access_token>`. Tambahkan `Content-Type: application/json` pada request JSON.
3. Panggil `GET /api/v1/me`. Gunakan `role` yang diberikan API untuk merutekan `ADMIN` ke dashboard pengurus dan `STUDENT` ke dashboard santri. Gunakan `student_id` yang dikembalikan API untuk konteks milik santri.
4. Untuk 401, periksa atau refresh sesi melalui SDK bila sesuai, lalu minta login ulang jika sesi tidak valid. Untuk 403, tampilkan penolakan akses atau informasi bahwa profil aktif belum tertaut. Terapkan otorisasi operasional melalui FastAPI. Gunakan Swagger dan kontrak API untuk endpoint operasional.

[Kontrak HTTP](../../docs/api_contract.md) · [Otorisasi](../../docs/auth_and_authorization.md) · [Status hosted](../phase6_1/hosted_supabase_report.md)
