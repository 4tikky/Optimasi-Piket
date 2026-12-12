# PiketOpt Phase 6.2

Portal pengurus dan santri memakai React, TypeScript strict, Vite, Tailwind, TanStack Query, React Hook Form, Zod, Supabase JS, Lucide, dan Recharts. Semua data operasional diperoleh dari FastAPI. Database lokal memakai skema PiketOpt yang sudah ada.

## Jalankan dengan PostgreSQL dan Supabase Auth lokal

Instal Python 3.12 dan Node.js yang didukung Vite 7. Siapkan PostgreSQL lokal, lalu ikuti langkah migrasi dan impor sintetis dari root repositori. Pastikan `DATABASE_URL` proses FastAPI menunjuk database **lokal** sebelum menjalankan skrip database. Pengaturan vault hosted dapat diwariskan ke terminal. Lihat petunjuk menjalankan backend dan menautkan pengguna lokal. [Panduan backend](../backend/README.md)

```bash
cd frontend
npm ci
cp -n .env.example .env.local
```

Isi `VITE_SUPABASE_URL` dan `VITE_SUPABASE_PUBLISHABLE_KEY` sesuai Auth lokal yang dipakai backend. Untuk Vite, biarkan `VITE_API_BASE_URL` kosong agar permintaan `/api` diteruskan ke FastAPI loopback port 8000. Isi dengan origin API yang diizinkan CORS jika API berjalan pada origin terpisah. `PIKETOPT_API_PROXY` dapat mengganti alamat upstream Vite untuk pengembangan. CORS backend harus mengizinkan origin frontend bila akses lintas origin diperlukan.

Jalankan API dengan `python -m scripts.run_backend` dari root, lalu `npm run dev` dari `frontend/`. Buka `http://127.0.0.1:5173/masuk`. `/health`, `/ready` dan `/openapi.json` berada pada origin FastAPI. Browser mengirim token ke FastAPI dan menggunakan profil yang diperoleh dari `/api/v1/me`.

## Uji frontend dan harness browser

```bash
npm run typecheck
npm test
npm run build
```

Harness browser memakai database sementara yang dibuat oleh `pgserver`, seed sintetis dari repositori, dan pasangan kunci RS256 yang dibuat di memori. Harness menghasilkan sesi dengan format yang digunakan Supabase JS. Verifikasi token, role, serta transaksi tetap melewati FastAPI dan PostgreSQL lokal. Ini pengujian **token bertanda tangan**, sehingga tidak membuktikan login melalui GoTrue lokal atau proyek hosted.

Instal `pgserver==0.1.4` bersama dependensi backend. Dari root, tetapkan variabel di bawah dengan nilai sintetis yang panjang, terpisah dan privat. Ketiganya merupakan kredensial fixture sementara. Jangan salin ke variabel `VITE_*`.

| Variabel fixture | Penggunaan |
|---|---|
| `PIKETOPT_DEMO_ADMIN` dan `PIKETOPT_DEMO_STUDENT` | Dua kata sandi fixture berbeda, minimal 16 karakter, untuk `pengurus@piketopt.test` dan `s001@piketopt.test`. |
| `PIKETOPT_E2E_DERIVATION` | Secret fixture untuk akun santri lain yang dipilih dinamis dalam Playwright. |
| `PIKETOPT_E2E_CONTROL` | Secret fixture untuk jam uji. Endpoint jam hanya berada pada listener loopback dan tidak diteruskan oleh proxy. |

```bash
env -u DATABASE_URL -u PIKETOPT_TEST_DSN python -m frontend.e2e.demo_server
```

Jalankan Vite di terminal kedua dari `frontend/`.

```bash
VITE_SUPABASE_URL=same-origin \
VITE_SUPABASE_PUBLISHABLE_KEY=local-preview-client \
PIKETOPT_E2E_PROXY=1 \
PIKETOPT_API_PROXY=http://127.0.0.1:8764 npm run dev
```

Di terminal ketiga dari `frontend/`, tetapkan kembali variabel fixture yang sama secara privat. Jalankan `npm run e2e`. Gunakan Chromium sistem atau atur `PLAYWRIGHT_CHROMIUM_EXECUTABLE`. Mulai ulang harness untuk pengulangan karena skenario membuat jadwal, keputusan izin, dan pencatatan aktual. Waktu fixture mengikuti minggu historis; server produksi memakai WIB aktual.

## Pratinjau privat Cloud

Gunakan `PIKETOPT_DEMO_PORT=8765` untuk menjalankan fixture preview yang terpisah. Untuk preview interaktif, hilangkan dua variabel kontrol Playwright agar akun terbatas pada satu pengurus dan satu santri serta jam uji tidak dapat diubah dari browser. Jalankan Vite dengan `PIKETOPT_VITE_PORT=5174`, `PIKETOPT_PREVIEW_BASE=/phase-6.2/`, dan proxy menuju port fixture 8765. Gateway `e2e/preview_gateway.py` meneruskan halaman, API, dan Auth di origin yang sama saat dijalankan dengan `PIKETOPT_PREVIEW_ARTIFACT_DIRECTORY` yang menunjuk direktori unduhan pengguna. Gateway ini digunakan di balik portal pribadi Cloud port 3000. Kredensial demo diberikan terpisah dari repositori dan hasil build.

Pengujian ranah Cloud selesai melalui Chromium ke listener gateway yang sama. Portal HTTPS luar mengembalikan 401 tanpa autentikasi Cloud, sehingga akses pengguna tetap membutuhkan sesi portal. Supabase hosted PostgreSQL dan Auth nyata dijadwalkan untuk Phase 6.3.

[Arsitektur](../docs/phase6_2_frontend_architecture.md) · [Pemetaan API](../docs/frontend_api_mapping.md) · [Hasil pengujian](../results/phase6_2/browser_test_report.md)
