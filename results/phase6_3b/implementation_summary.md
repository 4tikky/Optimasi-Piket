# Phase 6.3B · Persiapan deployment

**CONDITIONAL GO untuk deployment staging setelah persetujuan.** Branch lokal `phase-6.3b` berasal dari `main` pada `f18912d6fe880785b16e91252212540a81049225`, merge PR #4 yang memuat setup database final `987749b`. Paket SQL dan artefak fase sebelumnya dipertahankan.

- Render disiapkan sebagai Web Service Docker Free dengan context root, Dockerfile produksi terpisah, startup satu worker, dan health check `/health`. Dockerfile menyertakan modul Python domain, konfigurasi GA Reguler dan Roan, konfigurasi dataset runtime, serta 16 artefak riset yang digunakan endpoint. Image produksi berjalan sebagai non-root. Dockerfile dan prosedur Compose lokal tetap tersedia.
- Startup Render memakai `PORT` platform, produksi, dan konfigurasi Auth proyek yang disetujui. Validasi DSN memerlukan Session Pooler port 5432 dengan TLS `verify-full`. Build maupun startup API tidak menjalankan schema migration atau seed.
- Vercel disiapkan dengan root `frontend`, preset Vite, `npm ci`, `npm run build`, dan output `dist`. Rewrite melayani rute login, pengurus, dan santri. Build produksi menggunakan root URL `/`. Proxy dan prefix preview tetap tersedia dalam mode pengembangan.
- Pemeriksaan Auth mencakup endpoint health, readiness, OpenAPI, login/refresh kedua peran, API yang diizinkan, serta penolakan akses lintas peran dan permintaan mutasi administratif dengan payload kosong. Skrip dapat diarahkan ke origin HTTPS Render yang disetujui.
- Render/Vercel belum dipublikasikan. Belum ada URL deployment, bukti TLS database dari Render, atau login Supabase hosted. Menunggu persetujuan publikasi, akses proyek platform, branch yang telah dipublikasikan melalui review, dan pengaturan secret secara privat.

## Hotfix Railway

Railway menjadi target backend untuk layanan yang sudah terhubung ke `phase-6.3b`. Log pengguna mengonfirmasi validator menolak mount BuildKit `secret` dan `bind` sebelum startup. Atur `RAILWAY_DOCKERFILE_PATH=backend/Dockerfile.railway` dan pertahankan domain yang sudah dibuat. Dockerfile Railway menggunakan konteks berkas runtime terbatas, image Python 3.12, dan proses non-root. Startup tetap memakai satu worker pada `PORT` dan menolak konfigurasi Railway yang tidak sesuai dengan proyek Supabase serta Session Pooler TLS yang disetujui. Render tetap tersedia sebagai konfigurasi alternatif.

Bukti hotfix di bawah berasal dari build dan pengujian lokal. Domain Railway belum dinyatakan siap melayani aplikasi. [Laporan kompatibilitas Railway](railway_compatibility_report.md) · [Langkah dashboard Railway](../../docs/phase6_3b_deployment_guide.md#railway--layanan-yang-sudah-terhubung)

## Estimasi sumber daya optimasi

Satu probe lokal per algoritme memakai input sintetis `b_with_history` pekan 5, konfigurasi terpilih yang ada, proses anak `spawn`, dan batas 90 detik. Operasi dijalankan pada engine lokal tanpa mengubah database atau menerbitkan jadwal.

| Algoritme | Wall time lokal | CPU worker lokal | Peak RSS worker |
|---|---:|---:|---:|
| Reguler | 1,40 detik | 1,29 detik | 92,5 MiB |
| Roan | 2,96 detik | 2,87 detik | 93,1 MiB |

Angka untuk satu worker lokal memberi dasar untuk mencoba workload dengan ukuran ini di staging. CPU, latensi pooler, cold start, waktu proxy, dan total RAM layanan selama optimasi perlu diukur pada Render. Pengukuran optimasi dengan batas 0,1 CPU/512 MiB berhenti sebelum mulai karena penyimpanan Docker lokal habis saat membuat container. Smoke HTTP/CORS yang terpisah berhasil di container lokal dengan batas tersebut.

[Panduan deployment](../../docs/phase6_3b_deployment_guide.md) · [Konektivitas hosted](hosted_connectivity_report.md) · [Status Auth](authentication_report.md) · [Hasil pengujian](test_report.txt)
