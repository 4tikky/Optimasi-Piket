# Phase 6.3B · Deployment PiketOpt ke Railway, Render, dan Vercel

Setup database manual pada proyek Supabase `lfgwrosendlnlqpznypr` lulus 72 dari 72 pemeriksaan SQL menurut validasi pengguna. Tahap ini menyiapkan publikasi FastAPI dan frontend untuk demo akademik. Publikasi layanan membutuhkan persetujuan eksplisit pemilik. Branch deployment yang disiapkan adalah `phase-6.3b`.

[Handoff verifikasi](phase6_3b_deployment_handoff.md) · [Laporan setup database](../results/phase6_3a/sql_package_validation.md)

## Railway · Layanan yang sudah terhubung

Log build pengguna menunjukkan validator Railway menolak `RUN --mount=type=secret` dan `RUN --mount=type=bind` pada Dockerfile Render sebelum aplikasi mulai. Untuk Railway, gunakan `backend/Dockerfile.railway` yang memakai `COPY` dan `RUN` biasa. Lanjutkan dengan layanan, proyek, dan domain Railway yang sudah ada. [Dockerfile Railway](https://docs.railway.com/builds/dockerfiles)

1. Buka layanan yang terhubung ke repositori `4tikky/Optimasi-Piket`. Di **Settings → Source**, pastikan branch `phase-6.3b` dan root directory adalah root repositori.
2. Pertahankan builder **Dockerfile**. Di **Variables**, ubah `RAILWAY_DOCKERFILE_PATH` menjadi `backend/Dockerfile.railway`. Pertahankan nilai environment lain, termasuk `APP_ENV=production`, konfigurasi Supabase, dan DSN privat Session Pooler port 5432 dengan `sslmode=verify-full`. CA harus berasal dari trust store sistem atau file CA tepercaya yang sudah disetujui. Jangan menjadikan DSN sebagai build argument.
3. Pertahankan target **1 vCPU / 512 MB** dan health check `/health`. Biarkan **Start Command** memakai `CMD` image, yaitu `python -m scripts.run_backend`. Aplikasi mendengarkan pada `0.0.0.0:${PORT}` dengan satu worker. Pakai `PORT` dari Railway. Jika `PORT` sudah diatur eksplisit, cocokkan target port domain dan health check dengan nilai yang sama.
4. Pertahankan domain `https://optimasi-piket-production.up.railway.app` pada layanan yang sama. Jika auto-deploy GitHub aktif, push ke branch terhubung dapat memicu build dengan variabel layanan saat itu. Setelah perubahan Dockerfile path disimpan, pastikan deployment memilih commit hotfix.
5. Pada domain tersebut, periksa `/health` → 200, `/ready` → 200, `/openapi.json` → 200, dan `/api/v1/me` tanpa token → 401. `/ready` membaca PostgreSQL. Jika hasilnya berbeda, tinjau jaringan, TLS, autentikasi, dan izin database dari host Railway. Build dan startup tidak memasang ulang skema, mengimpor seed, atau membuat akun.
6. Jika frontend Vercel memakai layanan Railway, arahkan `VITE_API_BASE_URL` ke domain Railway tersebut. Pertahankan `CORS_ORIGINS` pada origin Vercel yang disetujui. Verifikasi CORS dan login kedua akun demo setelah endpoint sehat. [Pemeriksaan Auth dan CORS](#vercel-vite)

## Render Web Service

1. Setelah publikasi dan branch disetujui, publikasikan branch tersebut ke GitHub melalui proses review. Di Render pilih **New → Web Service**, hubungkan GitHub, dan pilih `4tikky/Optimasi-Piket` serta branch `phase-6.3b`. Gunakan repositori root. Jika nama layanan usulan `piketopt-api` sudah dipakai, pilih nama yang disetujui dan pakai alamat yang benar-benar diterbitkan oleh dashboard.
2. Pilih runtime **Docker**, instance **Free**, context `.`, Dockerfile `./backend/Dockerfile.render`, dan nonaktifkan auto-deploy untuk demo. Konfigurasi ekuivalen ada di [render.yaml](../render.yaml). Gunakan satu cara pembuatan layanan, lewat Web Service manual atau Blueprint. Periksa tinjauan sumber daya sebelum menyimpan Blueprint.
3. Docker membangun dari Python 3.12 dan memasang `backend/requirements.txt`. Biarkan **Docker Command** kosong agar image menjalankan `python -m scripts.run_backend`. Entrypoint mengikat `0.0.0.0`, memakai `PORT` dari Render, dan menjalankan satu worker. Atur **Health Check Path** ke `/health`.
4. Masukkan nilai berikut di **Environment**. Injeksi DSN secara privat. Ambil **Session Pooler** port 5432 pada proyek yang sama. Sertakan `sslmode=verify-full` serta `sslrootcert=system` atau jalur CA tepercaya yang tersedia di container. Percent-encode kata sandi URI secara privat. Render mengisi `PORT`. Pengaturan origin dapat dikosongkan sampai URL frontend disetujui.

   | Variabel | Nilai |
   |---|---|
   | `APP_ENV` | `production` |
   | `DATABASE_URL` | DSN Session Pooler dari pengelola secret |
   | `SUPABASE_URL` | `https://lfgwrosendlnlqpznypr.supabase.co` |
   | `SUPABASE_AUDIENCE` | `authenticated` |
   | `CORS_ORIGINS` | Origin HTTPS Vercel yang disetujui, dipisahkan koma jika lebih dari satu |
   | `OPTIMIZATION_TIMEOUT_SECONDS` | `90` |
   | `API_HOST` | `0.0.0.0` |

5. Setelah mendapat persetujuan, deploy dan periksa log untuk build, binding port, serta hasil health check. Salin alamat HTTPS nyata dari Render. Catat hanya status dan pesan operasional yang telah disanitasi.
6. Dari lingkungan eksekusi layanan Render, jalankan `python -m scripts.inspect_hosted_supabase` untuk preflight read-only, bila fasilitas eksekusi tersedia pada paket yang dipilih. Cocokkan proyek, database, role, TLS, 23 tabel, RLS/grants, dan entri `202612120001_backend.sql`. Jika paket Free tidak memberikan Shell, gunakan hasil `/ready` sebagai bukti akses FastAPI ke tabel profil dan catat preflight penuh sebagai tertunda hingga tersedia jalur eksekusi Render yang berwenang. Jangan membuat endpoint preflight publik atau menambahkan preflight ke startup.
7. Pada alamat HTTPS backend, verifikasi `GET /health` → 200, `GET /ready` → 200, `GET /openapi.json` → 200 dengan dokumen OpenAPI, serta `GET /api/v1/me` tanpa token → 401. Jika `/health` lulus dan `/ready` gagal, periksa kegagalan koneksi/izin database dari lingkungan Render sebelum meneruskan ke frontend. Kontrak API tetap menyertakan OpenAPI.

Gunakan ledger aplikasi `piketopt_meta.migrations` dan dua profil demo yang sudah ada. Hindari menjalankan migration installer, `supabase db push`, seed, setup akun, dan reset. Periksa kembali kedua skema privat berada di luar **Data API → Exposed schemas**.

## Vercel Vite

1. Setelah publikasi disetujui, di Vercel pilih **Add New → Project** dan impor repositori yang sama. Pilih akun/paket **Hobby** bila demo memenuhi penggunaan personal nonkomersial dan repositori tersedia pada akun tersebut. Pastikan memilih commit branch yang disetujui. Untuk deployment produksi melalui Git, atur **Production Branch** ke `phase-6.3b`. Gunakan URL preview hanya setelah origin preview spesifik disetujui.
2. Pilih **Root Directory** `frontend`, preset **Vite**, Node.js **24.x**, install `npm ci`, build `npm run build`, dan output `dist`. [Konfigurasi Vercel](../frontend/vercel.json)
3. Atur `VITE_API_BASE_URL` ke alamat HTTPS backend yang digunakan (Railway atau Render), `VITE_SUPABASE_URL` ke `https://lfgwrosendlnlqpznypr.supabase.co`, dan `VITE_SUPABASE_PUBLISHABLE_KEY` ke publishable key proyek dari Dashboard Supabase. Seluruh nilai `VITE_*` masuk ke klien. Masukkan hanya ketiga nilai publik tersebut.
4. Deploy setelah persetujuan. Ambil URL frontend yang diterbitkan. Perbarui `CORS_ORIGINS` di layanan backend dengan origin HTTPS itu tanpa slash akhir. Terapkan konfigurasi backend dan periksa preflight ulang. Origin preview berbeda harus ditinjau terpisah, tanpa wildcard.
5. Buka dan refresh `/masuk`, `/pengurus/reguler`, dan `/santri/riwayat`. Rewrite hanya mencakup rute login/role. Permintaan aset dan API tetap memakai tujuan yang sesuai. Pengunjung tanpa sesi harus kembali ke halaman masuk. Periksa bahwa aset produksi mulai dari root `/` dan browser tidak melaporkan mixed content.
6. Jalankan smoke Auth dengan kedua akun demo yang telah tertaut. Setelah staging siap, injeksi variabel **privat** `PIKETOPT_HOSTED_ADMIN_EMAIL`, `PIKETOPT_HOSTED_ADMIN_PASSWORD`, `PIKETOPT_HOSTED_STUDENT_EMAIL`, `PIKETOPT_HOSTED_STUDENT_PASSWORD`, dan `PIKETOPT_HOSTED_STUDENT_ID` pada mesin verifikasi yang berwenang. Atur juga `PIKETOPT_API_URL` ke origin HTTPS Railway atau Render yang disetujui, `SUPABASE_URL`, `SUPABASE_AUDIENCE`, dan `SUPABASE_PUBLISHABLE_KEY`. Jalankan `python -m scripts.verify_hosted_auth`. Simpan status pemeriksaan saja.

Untuk memeriksa CORS, kirim `OPTIONS /api/v1/me` dengan `Origin` frontend, `Access-Control-Request-Method: GET`, dan `Access-Control-Request-Headers: authorization,content-type`. Respons harus mengizinkan origin dan header tersebut. Ulangi dengan origin yang tidak disetujui dan pastikan browser tidak mendapat izin CORS. Uji juga `GET` dengan Bearer token dari sesi nyata melalui aplikasi tanpa mencetak token.

## Batas kapasitas demo

Render Free mendokumentasikan 0,1 CPU, RAM 512 MB, jeda setelah 15 menit tanpa trafik, sekitar satu menit untuk cold start, dan kuota 750 jam instance gratis per workspace per bulan. Trafik keluar termasuk ke Supabase tunduk pada kebijakan paket. Disk lokal ephemeral. Render dapat membatasi atau menangguhkan layanan yang mengonsumsi trafik keluar tinggi. Vercel Hobby ditujukan untuk penggunaan personal nonkomersial dan menerapkan kuota penggunaan. Frontend ini berupa aset statis tanpa Vercel Function. Periksa kembali ketentuan paket di dashboard sebelum membuat layanan. [Render Free](https://render.com/docs/free) · [Resource Render](https://render.com/docs/blueprint-spec) · [Vercel Hobby](https://vercel.com/docs/plans/hobby)

Satu worker FastAPI masih menjalankan optimasi dengan proses anak `spawn`. Timeout 90 detik membatasi proses anak. Latensi cold start, pembacaan database, dan overhead proxy berada di luar batas waktu itu. Request optimasi memakai idempotency key serta penguncian dan proteksi run aktif di PostgreSQL. Untuk demo hosted awal, gunakan pembacaan data historis serta smoke Auth dan API. Uji optimasi hosted hanya pada input sintetis yang diotorisasi terpisah, ukur penggunaan CPU/RAM dan durasi kedua jenis optimasi, dan pertahankan jadwal dalam status yang sesuai persetujuan.

[Konfigurasi Docker Render](https://render.com/docs/docker) · [Health checks Render](https://render.com/docs/health-checks) · [Vite di Vercel](https://vercel.com/docs/frameworks/frontend/vite)
