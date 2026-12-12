# Phase 6.3B · Finalisasi deployment hosted

**GO untuk deployment dasar PiketOpt.** Frontend React berjalan pada Vercel Hobby, backend FastAPI dan engine GA Python berjalan pada Railway Free, dan Supabase menyediakan PostgreSQL serta Auth. Pengguna mengonfirmasi frontend produksi memakai branch `phase-6.3b`. Bukti login kedua peran dan pemeriksaan publik dicatat terpisah. [Frontend](https://piketopt.vercel.app/) · [Backend](https://optimasi-piket-production.up.railway.app) · [Auth](authentication_report.md) · [HTTP dan CORS](hosted_connectivity_report.md)

## Kendala yang terselesaikan

1. Render Free meminta verifikasi kartu pada akun pengguna. Railway Free dipakai sebagai backend aktif, sementara konfigurasi Render disimpan sebagai alternatif.
2. Pengguna menyelesaikan pemasangan Railway GitHub App dan izin akses repositori.
3. Validator Railway menolak Dockerfile awal karena mount BuildKit `secret` dan `bind`. Dockerfile khusus Railway memakai instruksi `COPY` dan `RUN` konvensional.
4. Validasi `DATABASE_URL` mencegah startup hingga kata sandi URI di-percent-encode dengan benar dan `sslmode=verify-full` diatur eksplisit.
5. Probe PostgreSQL yang tersanitasi mengidentifikasi kegagalan verifikasi TLS. Dukungan CA resmi Supabase melalui variabel runtime mengatasi kegagalan konektivitas yang diamati. Pemeriksaan deploy kini mencakup `/ready`.
6. Deployment branch Vercel memperbaiki konfigurasi branch produksi. Pengguna kemudian mengonfirmasi login hosted dan routing kedua peran.

Konfigurasi mendukung satu worker, `PORT` dinamis, user non-root, dan artefak riset yang dikurasi. Konfigurasi GA, notebook, dataset historis, dan ledger Phase 6.3A dipertahankan. Waktu eksekusi dan RAM probe lokal pada hotfix Railway merupakan baseline, sedangkan konsumsi sumber daya hosted dan alur yang menulis data menunggu Phase 6.3C. [Laporan hotfix Railway](railway_compatibility_report.md) · [Handoff deployment](../../docs/phase6_3b_deployment_handoff.md) · [Handoff integrasi](../../docs/phase6_3c_integration_handoff.md)
