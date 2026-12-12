# Phase 6.3B · Status Auth dan otorisasi

SQL final Phase 6.3A memverifikasi kedua akun demo memiliki profil aplikasi aktif. Phase 6.3B belum menjalankan login pada Supabase hosted karena deployment dan kredensial akun demo yang diinjeksi privat belum tersedia. Frontend produksi memakai Supabase JS dan backend memakai JWKS resmi serta role dari `piketopt.profiles`. Verifier menolak redirect dan membatasi tujuan token ke loopback atau origin HTTPS Render yang dikonfigurasi secara eksplisit.

| Pemeriksaan | Fixture lokal | Hosted |
|---|---|---|
| Login ADMIN dan STUDENT, kata sandi salah, refresh, serta profil `/api/v1/me` | Lulus dengan akun sintetis dan token bertanda tangan dari harness loopback. | Tertunda. |
| Tanda tangan, issuer, audience, dan expiry JWT | Pengujian regresi berjalan secara lokal. | Verifikasi token yang diterbitkan Supabase dan penolakan token invalid dari aplikasi hosted masih tertunda. |
| Dashboard, master data, dan input mingguan ADMIN | Lulus pada API fixture lokal. | Tertunda. |
| Dashboard STUDENT, komitmen pribadi, riwayat, dan beban kerja | Lulus pada API fixture lokal. | Tertunda. |
| STUDENT ke dashboard ADMIN, detail santri lain, dan permintaan mutasi administratif tanpa bidang wajib | Lokal masing-masing memberi 403, 404, dan 403. Permintaan mutasi memakai JSON kosong agar tidak dapat membuat data. | Tertunda. |
| Login, logout, refresh, dan CORS melalui browser hosted | Alur Playwright lokal lulus. | Tertunda hingga URL Vercel dan Render tersedia. |

Kredensial demo, access token, refresh token, dan data identitas akun tidak menjadi bagian dari laporan. [Panduan eksekusi verifikasi](../../docs/phase6_3b_deployment_guide.md)
