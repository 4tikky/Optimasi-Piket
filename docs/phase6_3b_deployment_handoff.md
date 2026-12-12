# Handoff deployment PiketOpt · Phase 6.3B

Instalasi manual Supabase untuk proyek `lfgwrosendlnlqpznypr` berstatus **GO**. Validasi SQL yang dilaporkan pengguna lulus 72/72. Skema privat, ledger aplikasi, dataset sintetis, dan dua profil demo tertaut sudah tersedia. Konfigurasi Render dan Vercel telah disiapkan di branch lokal `phase-6.3b`. Deployment publik, verifikasi FastAPI hosted, dan sesi browser hosted menunggu akses serta persetujuan eksplisit. [Panduan deployment](phase6_3b_deployment_guide.md) [Laporan final Phase 6.3A](../results/phase6_3a/sql_package_validation.md)

## Persiapan staging setelah mendapat persetujuan

1. Gunakan Render Web Service setelah deployment staging disetujui. Verifikasi bahwa host itu dapat menjangkau Supabase Session Pooler port 5432. Riwayat `ECONNREFUSED` dari Codex Cloud adalah hasil dari lingkungan sebelumnya. Verifikasi konektivitas dari host staging yang dipilih. [Diagnosis jaringan](../results/phase6_1_1/network_diagnostics.md)
2. Injeksi `DATABASE_URL` melalui pengelola secret pada platform staging. Gunakan URI Session Pooler untuk proyek ini dengan `sslmode=verify-full` serta `sslrootcert=system` pada libpq yang mendukungnya, atau jalur CA tepercaya yang disetujui. Gunakan peran server dengan akses yang diperlukan ke skema privat. Pertahankan skema `piketopt` dan `piketopt_meta` di luar **Data API → Exposed schemas**.
3. Pertahankan ledger `piketopt_meta.migrations`. Saat memeriksa kesiapan database, gunakan preflight read-only dan cocokkan entri `202612120001_backend.sql`. Gunakan skema, dataset, dan akun yang telah disetujui. Hindari menjalankan ulang installer, seed, provisioning, atau `supabase db push` terhadap proyek ini.
4. Siapkan konfigurasi berikut. Isi origin frontend saat URL staging telah dipilih.

```dotenv
APP_ENV=production
DATABASE_URL=<masukkan melalui pengelola secret>
SUPABASE_URL=https://lfgwrosendlnlqpznypr.supabase.co
SUPABASE_AUDIENCE=authenticated
CORS_ORIGINS=<origin HTTPS frontend yang disetujui>
OPTIMIZATION_TIMEOUT_SECONDS=90
```

Jika host memisahkan proses aplikasi dari reverse proxy, konfigurasi `API_HOST` dan `API_PORT` sesuai platform. Gunakan origin CORS eksplisit tanpa wildcard atau garis miring di akhir. Bila DDL atau akses role database berbeda dari yang tervalidasi, hentikan handoff untuk peninjauan pemilik proyek.

## Bukti yang harus dikumpulkan

| Fase | Pemeriksaan dan hasil yang diharapkan |
| --- | --- |
| 6.3B · Database dan FastAPI | Preflight read-only dari host staging berhasil dengan TLS `verify-full`. `/health` dan `/ready` memberi 200. Ledger konsisten dan skema privat. |
| 6.3B · Supabase Auth dan API | Login nyata kedua akun demo dan refresh berhasil. JWT tervalidasi melalui JWKS proyek. `/api/v1/me` mencocokkan peran ADMIN dan STUDENT dengan profil yang sudah ditautkan. Token kosong atau tidak valid mendapat 401. STUDENT mendapat 403 saat mengakses dashboard ADMIN. Dashboard masing-masing peran memberi 200. |
| 6.3C · Browser dan rilis | Frontend hosted memakai origin API yang disetujui. Verifikasi CORS, persistensi sesi, refresh, logout, akses sesuai peran, dan penolakan akses lintas peran melalui browser. Tinjau log staging dan hasil pengujian sebelum memutuskan rilis. |

Jalankan `python -m scripts.inspect_hosted_supabase` dari host yang disetujui untuk preflight database. Setelah staging siap, pemilik pengujian dapat memakai origin HTTPS `*.onrender.com` yang disetujui dan menjalankan `python -m scripts.verify_hosted_auth` dengan `PIKETOPT_API_URL`, publishable key, dan kredensial kedua akun demo yang diinjeksi secara privat. Simpan hanya hasil pemeriksaan yang telah disanitasi. [Prosedur verifikasi hosted](hosted_supabase_runbook.md)
