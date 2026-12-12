# Phase 6.3B · Status konektivitas hosted

| Bukti | Status |
|---|---|
| Pemasangan database Supabase | Phase 6.3A melaporkan 72/72 SQL PASS, 23 tabel, 5 trigger noninternal, ledger dan seed sintetis tersedia. |
| Render Web Service dan URL HTTPS | Belum dibuat. Brief mensyaratkan persetujuan eksplisit sebelum publikasi dan akses Render belum tersedia. |
| DNS, TCP port 5432, TLS, autentikasi PostgreSQL, dan izin dari Render | Belum diuji. Jalankan preflight read-only dari host Render yang disetujui, bila fasilitas eksekusi tersedia, lalu klasifikasikan setiap kegagalan pada lapisan yang benar. |
| `/health`, `/ready`, OpenAPI, dan `/api/v1/me` pada URL hosted | Belum diuji. Hasil lokal dicatat terpisah di laporan pengujian. |
| Vercel dan CORS lintas origin hosted | Belum dibuat atau diuji. Origin nyata akan dimasukkan setelah publikasi disetujui. |

Konfigurasi Render membatasi startup produksi ke proyek dan Session Pooler yang dipilih dengan `sslmode=verify-full`. Bukti konektivitas TLS memerlukan koneksi nyata dari Render. Percobaan TCP lama dari Codex Cloud pada 5432 dan 6543 tidak diulang. Database hosted tidak dimigrasi, di-reset, atau diisi ulang.

[Diagnosis jaringan sebelumnya](../phase6_1_1/network_diagnostics.md) · [Urutan verifikasi staging](../../docs/phase6_3b_deployment_guide.md)
