# Phase 6.3B · Hotfix Railway

## Penyebab dan perubahan

Log build Railway dari pengguna mengonfirmasi penolakan `RUN --mount=type=secret,id=pip_cert` pada baris 6 dan mount `type=bind` pada baris 11 di Dockerfile Render. Kesalahan terjadi sebelum startup. `backend/Dockerfile.railway` memakai `COPY` dan `RUN` biasa serta tidak memakai mount BuildKit atau heredoc. Python 3.12, manifest dependensi, user non-root, satu worker, dan `python -m scripts.run_backend` dipertahankan. Dockerfile dan konfigurasi Render tetap tersedia.

Atur `RAILWAY_DOCKERFILE_PATH=backend/Dockerfile.railway` pada layanan Railway yang sudah terhubung ke `phase-6.3b`. Pertahankan domain dan konfigurasi environment yang telah ada. Branch ini belum diuji sebagai deployment Railway. [Langkah dashboard](../../docs/phase6_3b_deployment_guide.md#railway--layanan-yang-sudah-terhubung)

## Verifikasi lokal

| Pemeriksaan | Hasil aktual |
|---|---|
| Validasi Dockerfile komit | Docker build check lulus tanpa peringatan. Build biasa mencapai pemasangan dependensi tetapi gagal memercayai sertifikat proxy PyPI dari Cloud workspace. |
| Build image lokal | Berhasil dengan salinan Dockerfile uji yang memasang CA workspace sementara hanya saat instalasi pip. Perubahan transport tersebut tidak ikut di-commit dan CA workspace tidak tersimpan pada image. Ukuran image lokal 380.289.097 byte. |
| Startup dan port | Non-root `piket`, satu worker, port dinamis `10000` dipakai walau `API_PORT` berbeda. CA sistem tersedia. |
| FastAPI dan PostgreSQL lokal sekali pakai | `/health` 200, `/ready` 200, `/openapi.json` 200, dan `/api/v1/me` tanpa token 401. Origin CORS yang diizinkan memberi 200 saat preflight, origin lain memberi 400. Endpoint fixture memberi 404. |
| GA Reguler dan Roan | Keduanya selesai di container dari fixture sintetis baca saja, memakai konfigurasi terpilih. Reguler 1,85 detik dengan peak RSS worker 107,9 MiB. Roan 4,08 detik dengan peak RSS worker 106,8 MiB. RSS proses API saat idle sekitar 132 MiB. Jadwal tidak diterbitkan. |
| Batas sumber daya | Perintah pengujian meminta 1 vCPU dan RAM 512 MiB. Cgroup Docker lokal melaporkan batas efektif 2 CPU dan 8 GiB, sehingga angka di atas bukan verifikasi terhadap batas layanan Railway. |
| Regresi | 119 tes Python lulus, termasuk seluruh 117 tes sebelumnya. 9 tes frontend, TypeScript, build produksi, dan satu skenario Playwright lokal lulus. |
| Artefak | Uji image menemukan semua 16 artefak yang dirujuk API riset, kedua konfigurasi GA, konfigurasi skenario, dan migrasi kanonik. Dataset lengkap dan fixture autentikasi berada di luar image. |

## Audit keamanan

- Konteks build Railway menggunakan allowlist berkas runtime. Image tidak mengambil file environment privat, private key, fixture autentikasi, notebook, atau data skenario lengkap. Uji isi image mengonfirmasi hanya konfigurasi skenario yang dibawa.
- Build produksi tidak mendeklarasikan `DATABASE_URL` sebagai build arg atau menaruh secret runtime sebagai `ENV`. Startup Railway menggunakan guard proyek Supabase dan Session Pooler port 5432 dengan `sslmode=verify-full`. Pemeriksaan TLS dari host Railway masih tertunda.
- Build dan startup tidak menjalankan migrasi, reset, impor seed, atau provisioning. Migrasi kanonik hanya disalin ke image sebagai berkas. Pengujian yang menyiapkan PostgreSQL memakai database lokal sekali pakai. Supabase hosted tidak diubah.
- Audit Git dan image lokal memeriksa file privat, token, kredensial, dan DSN. Kredensial yang dipakai layanan tetap berada di Railway Variables.

[Sumber Dockerfile Railway](https://docs.railway.com/builds/dockerfiles) · [Referensi environment Railway](https://docs.railway.com/variables/reference)
