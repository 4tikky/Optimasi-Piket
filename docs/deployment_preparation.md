# Persiapan deployment

Setup manual proyek hosted PiketOpt berstatus GO. Database dan ledger aplikasi sudah tersedia. Mulai dari [handoff Phase 6.3B](phase6_3b_deployment_handoff.md) saat deployment staging disetujui. Langkah pemasangan CLI di bawah berlaku untuk lingkungan lain yang dikelola melalui ledger CLI.

Phase 6.1 menyiapkan backend yang dapat dijalankan secara lokal. Validasi dengan Docker Compose atau PostgreSQL kosong dan proses FastAPI di host, mengikuti [panduan backend](../backend/README.md). Untuk Supabase lokal gunakan CLI dalam direktori pengembangan terpisah jika repositori belum diinisialisasi untuk CLI, dan terapkan SQL migration yang sama. Kaitkan akun demo ke UUID Auth. Smoke test tidak memerlukan instance Auth karena memverifikasi token sintetis bertanda tangan menggunakan key resolver uji.

## Integrasi Supabase

1. Setelah mendapat persetujuan, pilih proyek Supabase dan pastikan signing key ES256 atau RS256 aktif, audience sesuai aplikasi, dan JWKS tersedia.
2. Terapkan `supabase/migrations` ke database proyek memakai pelacak migrasi CLI. Pertahankan schema `piketopt` privat.
3. Siapkan DSN backend TLS langsung atau session pooler yang mendukung transaksi PostgreSQL. Gunakan identitas server terpisah dari akun aplikasi agar akses database dapat dirotasi. Pembatasan schema, role, dan audit harus sesuai konfigurasi database tujuan.
4. Tautkan UUID subjek Supabase untuk pengurus dan santri yang telah diverifikasi. Impor data sintetis hanya pada database demo.
5. Uji login dan satu siklus operasional di lingkungan terisolasi sebelum mengaktifkan akses untuk data nyata.

## Pengaturan

| Variabel | Penggunaan |
| --- | --- |
| `APP_ENV` | `production` baku, `local` untuk loopback HTTP Auth, `test` untuk fixture. |
| `DATABASE_URL` | Rahasia server. DSN PostgreSQL dengan schema migrasi terpasang. |
| `SUPABASE_URL` | Origin Auth. Issuer diturunkan dari URL. Gunakan HTTPS pada produksi. |
| `SUPABASE_AUDIENCE` | Audience JWT. Baku `authenticated`. |
| `CORS_ORIGINS` | Daftar origin eksplisit yang dipisah koma. Kosong berarti tanpa konfigurasi CORS lintas origin. |
| `OPTIMIZATION_TIMEOUT_SECONDS` | Batas waktu proses GA 10–120 detik. Baku 90 detik. |
| `API_HOST`, `API_PORT` | Opsi bind server lokal. |
| `LOCAL_POSTGRES_PASSWORD` | Rahasia khusus Compose lokal. |
| `SUPABASE_LOCAL_ADMIN_KEY`, `PIKETOPT_DEMO_PASSWORD` | Rahasia provisioning demo lokal. Skrip API utama tidak membacanya. |

Publishable key Supabase dapat berada di klien untuk login. Service-role key dan DSN berada di server atau perangkat provisioning yang berwenang. Zona waktu domain `Asia/Jakarta` tetap untuk semua lingkungan.

## Handoff frontend

Gunakan kontrak di `/openapi.json` serta katalog endpoint. Simpan access token melalui klien resmi Supabase dan isi header pada setiap panggilan privat. Pakai `GET /api/v1/me` untuk menentukan menu berdasarkan peran, sedangkan keputusan otorisasi tetap pada server. Tangani respons 409 dari publish/apply dengan memuat ulang data dan meminta pratinjau baru. Selama optimasi sinkron, tampilkan status dan gunakan kunci idempotensi untuk retry. Proxy perlu memberi waktu lebih besar dari batas proses, membatasi ukuran permintaan sesuai kebutuhan grid mingguan, dan membatasi laju permintaan. Status run dan diagnosis juga dapat dilihat setelah permintaan selesai atau terputus.

Pada Phase 6.1, proses anak GA tidak memerlukan Redis. Antrean terjadwal, pemulihan run otomatis, koreksi eksekusi terminal, dan distribusi notifikasi eksternal belum tersedia. Pengujian Auth dengan issuer Supabase nyata tetap perlu dilakukan pada proyek yang disetujui.

## Proyek hosted Phase 6.1.1

Proyek yang dipilih adalah `lfgwrosendlnlqpznypr`. Gunakan `.env.hosted.example` untuk memulai konfigurasi privat. Di workspace verifikasi, gunakan PostgreSQL Session Pooler port 5432 karena koneksi langsung IPv6 tidak terjangkau. Review skema, ledger migrasi, dan grants dengan preflight sebelum menyetujui perubahan. [Runbook hosted](hosted_supabase_runbook.md) · [Status verifikasi](../results/phase6_1/hosted_supabase_report.md)
