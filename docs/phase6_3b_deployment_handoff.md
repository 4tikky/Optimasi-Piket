# Handoff deployment PiketOpt · Phase 6.3B

Deployment dasar berstatus **GO**. Frontend React berjalan di Vercel Hobby, API FastAPI dan engine GA Python berjalan di Railway Free, dan database serta autentikasi memakai proyek Supabase `lfgwrosendlnlqpznypr`. Pengguna mengonfirmasi branch produksi Vercel adalah `phase-6.3b`. Render tetap tersedia sebagai alternatif. [Frontend](https://piketopt.vercel.app/) · [API](https://optimasi-piket-production.up.railway.app) · [Panduan deployment](phase6_3b_deployment_guide.md)

## Konfigurasi runtime Railway

| Variabel | Pengaturan |
| --- | --- |
| `RAILWAY_DOCKERFILE_PATH` | `backend/Dockerfile.railway` |
| `PORT` / `API_HOST` | Port dari Railway dan bind `0.0.0.0` |
| `APP_ENV` / `OPTIMIZATION_TIMEOUT_SECONDS` | `production` / `90` |
| `DATABASE_URL` | Secret Railway. Session Pooler proyek yang sama, port 5432, `sslmode=verify-full`. |
| `SUPABASE_DB_CA_CERT` | PEM CA resmi database dari Dashboard Supabase, dipasang sebagai variabel multiline Railway. |
| `SUPABASE_URL` / `SUPABASE_AUDIENCE` | Origin proyek Supabase / `authenticated` |
| `CORS_ORIGINS` | `https://piketopt.vercel.app` |
| `PIKETOPT_DB_STARTUP_PROBE` | Nonaktif setelah troubleshooting. Hapus dari Variables. Aktifkan sementara hanya untuk diagnosis. |

Health check platform memakai `/health`. Gunakan `/ready` untuk memastikan backend dapat membaca PostgreSQL. Pertahankan skema privat, ledger `piketopt_meta.migrations`, dataset historis, dan profil yang sudah terhubung. Operasi startup tetap tanpa migrasi atau seed.

**Tindak lanjut keamanan.** Jika rotasi setelah troubleshooting belum selesai, pemilik layanan wajib merotasi kredensial database yang dipakai saat penyiapan dan kata sandi kedua akun demo. Cabut sesi atau token yang sempat dibagikan. Perbarui secret layanan dan periksa kembali readiness serta login dalam jendela pemeliharaan yang disetujui. Status rotasi dan penghapusan flag diagnostik belum diperiksa di dashboard.

## Serah terima ke Phase 6.3C

Pengguna mengonfirmasi login ADMIN dan STUDENT pada frontend produksi. Shell dan navigasi pengurus tampil, sementara data operasional pada tangkapan layar masih memuat. Uji data dashboard, sesi browser, otorisasi, GA hosted, dan perubahan operasional dipisahkan dalam rencana berikut. [Bukti Auth](../results/phase6_3b/authentication_report.md) · [Rencana Phase 6.3C](phase6_3c_integration_handoff.md)
