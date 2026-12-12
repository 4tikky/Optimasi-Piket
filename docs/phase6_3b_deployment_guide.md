# Phase 6.3B · Deployment PiketOpt ke Railway, Render, dan Vercel

Setup manual proyek Supabase `lfgwrosendlnlqpznypr` lulus 72 dari 72 pemeriksaan SQL menurut validasi pengguna. Frontend produksi berjalan di Vercel Hobby dan backend berjalan di Railway Free dari branch `phase-6.3b`. Langkah di bawah menjadi referensi pemeliharaan dan redeployment yang disetujui. [Frontend produksi](https://piketopt.vercel.app/) · [API Railway](https://optimasi-piket-production.up.railway.app)

[Handoff verifikasi](phase6_3b_deployment_handoff.md) · [Laporan setup database](../results/phase6_3a/sql_package_validation.md)

## Railway · Layanan yang sudah terhubung

Log build pengguna menunjukkan validator Railway menolak `RUN --mount=type=secret` dan `RUN --mount=type=bind` pada Dockerfile Render sebelum aplikasi mulai. Untuk Railway, gunakan `backend/Dockerfile.railway` yang memakai `COPY` dan `RUN` biasa. Lanjutkan dengan layanan, proyek, dan domain Railway yang sudah ada. [Dockerfile Railway](https://docs.railway.com/builds/dockerfiles)

1. Buka layanan yang terhubung ke repositori `4tikky/Optimasi-Piket`. Di **Settings → Source**, pastikan branch `phase-6.3b` dan root directory adalah root repositori.
2. Pertahankan builder **Dockerfile**. Di **Variables**, ubah `RAILWAY_DOCKERFILE_PATH` menjadi `backend/Dockerfile.railway`. Pertahankan nilai environment lain, termasuk `APP_ENV=production`, konfigurasi Supabase, dan DSN privat Session Pooler port 5432 dengan `sslmode=verify-full`. CA harus berasal dari trust store sistem atau file CA tepercaya yang sudah disetujui. Jangan menjadikan DSN sebagai build argument.
3. Pertahankan target **1 vCPU / 512 MB** dan health check `/health`. Biarkan **Start Command** memakai `CMD` image, yaitu `python -m scripts.run_backend`. Aplikasi mendengarkan pada `0.0.0.0:${PORT}` dengan satu worker. Pakai `PORT` dari Railway. Jika `PORT` sudah diatur eksplisit, cocokkan target port domain dan health check dengan nilai yang sama.
4. Pertahankan domain `https://optimasi-piket-production.up.railway.app` pada layanan yang sama. Jika auto-deploy GitHub aktif, push ke branch terhubung dapat memicu build dengan variabel layanan saat itu. Setelah perubahan Dockerfile path disimpan, pastikan deployment memilih commit hotfix.
5. Pada domain tersebut, periksa `/health` → 200, `/ready` → 200, `/openapi.json` → 200, dan `/api/v1/me` tanpa token → 401. `/ready` membaca PostgreSQL. Jika hasilnya berbeda, tinjau jaringan, TLS, autentikasi, dan izin database dari host Railway. Build dan startup tidak memasang ulang skema, mengimpor seed, atau membuat akun.
6. Jika frontend Vercel memakai layanan Railway, arahkan `VITE_API_BASE_URL` ke domain Railway tersebut. Pertahankan `CORS_ORIGINS` pada origin produksi `https://piketopt.vercel.app`. Verifikasi CORS dan login kedua akun demo setelah endpoint sehat. [Pemeriksaan Auth dan CORS](#vercel-vite)

### Pasang CA resmi Supabase di Railway

1. Di Dashboard proyek Supabase `lfgwrosendlnlqpznypr`, buka **Database → Settings → SSL Configuration** dan unduh server root certificate resmi untuk koneksi database. Gunakan file PEM dari Dashboard proyek. [Supabase SSL Enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Supabase psql](https://supabase.com/docs/guides/database/psql)
2. Di Railway, buka **layanan backend → Variables**, tambahkan `SUPABASE_DB_CA_CERT`, dan tempel seluruh teks PEM termasuk baris `-----BEGIN CERTIFICATE-----` dan `-----END CERTIFICATE-----`. Pertahankan baris baru asli. Jangan masukkan path file, teks literal `\n`, atau private key. [Variabel multiline Railway](https://docs.railway.com/variables#multiline-variables)
3. Pertahankan `DATABASE_URL` privat dengan hostname regional Session Pooler yang ditampilkan oleh Dashboard, port 5432, dan `sslmode=verify-full`. `sslrootcert` efektif akan menunjuk file CA sementara di direktori privat di bawah `/tmp` yang dibuat oleh user non-root. Pengaturan yang sama dipakai FastAPI, probe, dan inspeksi read-only.
4. Terapkan perubahan dan redeploy commit hotfix. Bila perlu, aktifkan `PIKETOPT_DB_STARTUP_PROBE=1` untuk mengambil satu hasil startup, lalu hapus flag tersebut. Pertahankan `SUPABASE_DB_CA_CERT` agar CA tetap dipakai pada startup berikutnya. Periksa **Deploy Logs** dan `/ready`. Koneksi hosted terverifikasi setelah `/ready` memberi HTTP 200.
5. Jika CA tidak diatur, runtime memakai opsi `sslrootcert` yang sudah ditetapkan atau trust store sistem sebagai default. CA eksplisit yang kosong, rusak, kedaluwarsa, atau berisi private key ditolak saat konfigurasi. Pesan kesalahan tidak menampilkan isi PEM.

### Diagnostik PostgreSQL dari runtime Railway

Saat `/health` memberi 200 tetapi `/ready` memberi `503 DATABASE_UNAVAILABLE`, pilih deployment terbaru branch `phase-6.3b` yang sudah memuat diagnostik. Pertahankan health check Railway di `/health` agar service dapat aktif dan mencatat kegagalan database. `/ready` tetap menjadi pemeriksaan kesiapan aplikasi melalui database.

- **Jika tersedia shell runtime**, jalankan `python -m scripts.inspect_hosted_supabase --probe` dari container Railway. Perintah ini memeriksa konfigurasi hosted dan menjalankan pembacaan singkat di transaksi read-only. Exit code `0` berarti probe lulus dan `1` berarti probe gagal. Menjalankan perintah melalui `railway run` di komputer lokal bukan pengujian dari host Railway.
- **Jika shell tidak tersedia**, buka layanan di Railway → **Variables**, tambahkan variabel privat `PIKETOPT_DB_STARTUP_PROBE=1`, lalu terapkan perubahan dan deploy ulang commit diagnostik. Buka **Deployments → deployment terbaru → Deploy Logs**. Cari `postgres_probe category=`. Probe berjalan satu kali per proses FastAPI pada startup dan akan berjalan ulang bila proses restart selama flag masih aktif. Kegagalan probe tetap memungkinkan service menyalakan endpoint `/health`.
- Kirim hanya baris `postgres_probe` atau `postgres_request` beserta kategori, kelas exception, dan SQLSTATE. Hapus `PIKETOPT_DB_STARTUP_PROBE` setelah mengambil hasil, terapkan perubahan, lalu verifikasi `/ready` kembali. Koneksi database hosted baru terverifikasi ketika `/ready` memberi HTTP 200. Tidak ada endpoint diagnostik publik.

| Kategori | Arti | Pemeriksaan dari Railway |
|---|---|---|
| `dns_resolution_failure` | Resolusi hostname gagal. | Cocokkan hostname regional dari URI Dashboard Supabase dan periksa DNS di runtime Railway. |
| `tcp_connection_refused` / `tcp_timeout` | TCP ditolak atau driver melaporkan timeout TCP. | Periksa jalur keluar Railway, port Session Pooler 5432, dan aturan jaringan Supabase. |
| `tls_ca_parse_error` / `tls_ca_not_ca` / `tls_ca_private_key_rejected` | Input CA rusak, bukan CA, atau memuat private key. | Ganti dengan isi PEM resmi dari Dashboard. |
| `tls_trust_chain_failure` / `tls_certificate_verification_failure` | Driver melaporkan kegagalan rantai atau verifikasi TLS secara umum. | Periksa CA resmi, nama host, dan log dari Railway. Pertahankan `sslmode=verify-full`. |
| `tls_hostname_verification_failure` | Nama di sertifikat server berbeda dari hostname koneksi. | Cocokkan secara persis hostname regional Session Pooler dari Dashboard. |
| `tls_ca_expired` / `tls_certificate_expired` | CA yang ditempel atau sertifikat yang dilaporkan server kedaluwarsa. | Periksa waktu sistem dan unduh ulang CA resmi. |
| `tls_ca_not_yet_valid` / `tls_certificate_not_yet_valid` | CA atau sertifikat belum berlaku. | Periksa waktu sistem dan sumber sertifikat. |
| `tls_ca_runtime_file_error` / `tls_ca_file_error` / `tls_other_failure` | File CA tidak dapat dibuat/dibaca atau handshake TLS gagal. | Periksa akses runtime ke `/tmp` dan kategori log. |
| `invalid_database_credentials` / `database_authentication_failure` | Kata sandi ditolak atau server menolak autentikasi. | Verifikasi username/prefix proyek dan percent-encoding kata sandi secara privat. |
| `session_pooler_authentication_failure` | Driver melaporkan penolakan autentikasi yang dikenali dari pooler. | Cocokkan project reference dan identitas Session Pooler dengan Dashboard. |
| `postgres_connection_timeout` | Anggaran waktu pembukaan koneksi habis. | Kumpulkan hasil beberapa percobaan yang berwenang dari Railway dan periksa tahapan koneksi sebelum menilai timeout. |
| `insufficient_privileges` / `schema_not_ready` | Role runtime kekurangan akses atau objek readiness tidak tersedia pada koneksi itu. | Periksa database dan peran yang benar, hak `USAGE` pada skema serta `SELECT` pada `profiles`. Jangan ulangi setup database. |
| `query_timeout` / `query_canceled` | Pernyataan atau lock mencapai timeout, atau kueri dibatalkan. | Periksa lock dan beban PostgreSQL berdasarkan waktu kejadian. |
| `operational_error` | Detail driver tidak cukup untuk klasifikasi. | Korelasikan waktu kegagalan dengan log Railway dan Supabase secara privat. |

Batas koneksi tetap **5 detik** dan `statement_timeout` tetap **20 detik**. Keduanya mengukur tahap yang berbeda. Pesan driver yang berbeda versi atau bahasa dapat jatuh ke kategori umum. Jangan pindah ke Transaction Pooler untuk menguji hipotesis ini. [Log deployment Railway](https://docs.railway.com/observability/logs)

## Render Web Service · Alternatif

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
