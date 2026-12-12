# Laporan hosted Supabase Phase 6.1.1

**CONDITIONAL GO.** Backend dan kontrak frontend dapat digunakan untuk pengembangan lokal. Integrasi hosted terverifikasi untuk endpoint Auth, kunci publik JWKS, dan penolakan skema pada Data API. PostgreSQL hosted, login dan otorisasi dengan token hosted masih perlu dibuktikan.

| Bidang | Hasil |
| --- | --- |
| Repositori | PR #1 telah digabung. Branch phase-6.1.1 berasal dari origin/main pada 3bb3d01d215d1734f6226e1d48184dac75400e07, yang memuat commit Phase 6.1 23327b1. |
| Proyek dan Auth | Proyek lfgwrosendlnlqpznypr terjangkau. Auth health, settings, dan JWKS mengembalikan HTTP 200. Email provider aktif. Pengaturan publik melaporkan signup tersedia dan autoconfirm email tidak aktif. Pengaturan Auth tidak diubah. |
| JWT dan role | JWKS memuat satu kunci EC P-256 ES256 yang berhasil dibaca PyJWT. Issuer diharapkan berasal dari origin proyek dengan path /auth/v1 dan audience authenticated. Claim iss, aud, exp, dan sub token hosted, refresh, login pengurus/santri, serta pemetaan profil hosted belum diverifikasi. |
| PostgreSQL hosted | DNS Direct hanya mengembalikan IPv6. Koneksi TCP port 5432 gagal dengan ENETUNREACH dari workspace. Session Pooler port 5432 menjadi jalur berikutnya. Tanpa DSN privat, autentikasi, TLS PostgreSQL, nama database, peran, dan transaksi hosted belum terverifikasi. |
| Migrasi dan skema | Tidak ada migrasi yang diterapkan ke proyek hosted pada fase ini. Katalog dan jumlah tabel hosted belum diketahui. Pada PostgreSQL lokal yang dimigrasi, 23 tabel PiketOpt memiliki RLS aktif dan lima trigger aplikasi. Pengujian grants lokal menegaskan peran anon, authenticated, dan service_role tidak memiliki akses ke skema atau tabel aplikasi. |
| Data API | Permintaan publik dengan publishable key untuk skema piketopt ditolak dengan HTTP 406 PGRST106. Hasil ini tidak membuktikan keadaan tabel atau RLS hosted. |
| Data demo | Dry run lokal memberi 98 santri sintetis, 583 histori terkonfirmasi, dan nol jadwal operasional. Skenario b_with_history memakai semester 2026-GENAP, minggu 5. Jumlah impor hosted pada fase ini nol. Akun hosted belum dibuat atau ditautkan. |
| FastAPI | Uvicorn lokal dengan issuer proyek hosted dan PostgreSQL lokal mengembalikan 200 pada /health, /ready, /openapi.json, dan /docs. Permintaan /api/v1/me tanpa token menghasilkan 401. OpenAPI memuat 57 path. |
| GA | Suite lokal menjalankan ulang Reguler dan Roan dengan engine yang sama, menyimpan draf serta konvergensi, dan memverifikasi konsumsi beban Reguler yang dikonfirmasi. Kedua GA belum dijalankan terhadap PostgreSQL hosted. |
| Integritas dan otorisasi lokal | Regresi mencakup konkurensi slot terakhir, rollback, versi terbit immutable, penolakan draf atau pratinjau usang, duplikasi revisi dan eksekusi, kredit pelaksana aktual, isolasi semester, serta otorisasi horizontal dan vertikal. |
| Tes | Baseline terpisah 84 lulus. Suite akhir **95 lulus**, termasuk 11 item tambahan. Integrasi memakai PostgreSQL lokal nyata. Token/kunci Auth suite adalah data uji. Dua warning framework tercatat. [Laporan lengkap](../phase6_1_1/regression_test_report.txt) |

## Smoke test hosted

**0 dari 23 langkah dijalankan terhadap PostgreSQL hosted.** Probe HTTP publik ke Auth, JWKS, dan Data API adalah preflight terpisah.

| Langkah | Status dan alasan |
| --- | --- |
| 1–3. Login admin, login santri, resolusi identitas | Tertahan oleh ketiadaan akun demo hosted dan koneksi PostgreSQL untuk membaca profil. |
| 4–7. Komitmen, feasibility, draf Reguler, fitness dan konvergensi | Tertahan oleh koneksi, pemeriksaan database, persetujuan migrasi dan impor, serta sesi kedua peran. |
| 8–15. Publikasi Reguler, tampilan tugas, pengajuan dan keputusan izin, kandidat, preview, revisi, versi asli | Persyaratan sebelumnya belum terpenuhi. Publikasi perlu persetujuan demo operasional, dan tanggal tugas historis sudah berlalu. |
| 16–17. Eksekusi Reguler dan kredit pengganti | Tertahan sampai ada penugasan sah yang dapat dikonfirmasi pada waktunya. |
| 18–21. Pemakaian beban aktual, draf Roan, publikasi dan eksekusi Roan | Tertahan sampai ada beban Reguler aktual dan konteks Roan yang sesuai waktu serta persetujuan. |
| 22–23. Riwayat pribadi dan persistensi setelah restart | Tertahan oleh akun santri, koneksi hosted, dan ketiadaan data operasional yang sah. |

## Perubahan lokal dan langkah lanjut

Branch lokal menambahkan template lingkungan hosted, pemeriksaan katalog read-only, pembatasan target pada impor dan penautan profil, pemeriksaan login, tes, serta dokumentasi. Berkas .env, .env.local, .env.hosted, artefak Auth, dan kredensial lokal dicakup oleh ignore rules yang telah diperiksa. Gitleaks menandai dua kemunculan publishable key yang sama. Keduanya diverifikasi sebagai konfigurasi klien publik pada template dan handoff. Tidak ditemukan DSN berisi kata sandi, service-role key, token sesi, atau kredensial CLI dalam perubahan. Migrasi SQL, data historis, konfigurasi GA, dan hasil Phase 1–6.1 dipertahankan.

1. Simpan DATABASE_URL Session Pooler ber-TLS melalui .env.hosted privat atau pengelola secret.
2. Jalankan preflight dan tinjau skema, data, peran, serta ledger migrasi.
3. Konfirmasikan cakupan migrasi, impor sintetis, dan akun demo setelah target diperiksa. Untuk uji operasional penuh, setujui kalender demo terpisah dengan tanggal yang sah.

[Runbook](../../docs/hosted_supabase_runbook.md) · [Handoff frontend](../phase6_1_1/frontend_handoff.md)
