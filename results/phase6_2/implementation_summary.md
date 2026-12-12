# Laporan implementasi PiketOpt Phase 6.2

**CONDITIONAL GO untuk pengembangan dan demo lokal.** PR #2 sudah digabung. Branch lokal `phase-6.2` memakai basis `5c7d410b109ae9c8d0e40a285b30c47478f17456` dari `origin/main`. Kode backend operasional, engine GA, skema, fixture lama, dataset, konfigurasi optimasi, notebook, dan hasil riset terdahulu tetap utuh.

Frontend dikembangkan dengan React, TypeScript strict, Vite, Tailwind, React Router, TanStack Query, React Hook Form, Zod, Supabase JS, Lucide, dan Recharts. Font Plus Jakarta Sans dibundel lokal. Tema forest dan cream, logo SVG orisinal, sidebar pengurus, dan navigasi bawah santri didokumentasikan bersama token desain. [Sistem desain](../../docs/frontend_design_system.md)

## Fitur dan cakupan

| Area | Status | Implementasi dan batasan |
| --- | --- | --- |
| Autentikasi dan otorisasi | Diimplementasikan, integrasi hosted tertunda | Sign-in Supabase JS, pemulihan dan refresh sesi melalui SDK, logout, gate berdasarkan profil backend, dan proteksi akses route. Browser memakai issuer uji bertanda tangan. GoTrue lokal dan login hosted nyata belum diuji. |
| Dasbor pengurus dan santri | Diimplementasikan | KPI, konvergensi, agenda, aktivitas, ringkasan komitmen, dan navigasi per peran memakai respons API. |
| Jadwal Reguler | Diimplementasikan | Kelayakan, draf GA, hasil aktual, kalender/tabel, ekspor, publikasi dengan alasan, perubahan dan versi. |
| Roan Akbar | Diimplementasikan | Kelayakan jumlah peserta dan kapasitas, jendela izin, GA dengan riwayat eksekusi Reguler, parameter provisional, publikasi, serta input katalog dan merge melalui keputusan administrator. Varian provisional dan katalog tidak termasuk skenario browser utama. |
| Izin dan reparasi | Diimplementasikan | Permohonan milik sendiri, keputusan, kandidat, lintas slot, cakupan, lock, pilihan metode, diff, apply/cancel. Jalur lintas slot, cakupan, lock dan konflik konkuren diuji pada regresi backend; browser menguji jalur lokal utama. |
| Pelaksanaan | Diimplementasikan | Status dan petugas aktual, waktu mulai, catatan terminal, serta histori beban. Tes browser memakai UI untuk pengganti Reguler dan satu tugas Roan. |
| Data induk | Sebagian | Pencarian dan paginasi santri, tambah/ubah/deaktivasi, kompleks, semester, keanggotaan, slot dan katalog. Tampilan detail santri terpisah serta filter kompleks lintas halaman belum tersedia. |
| Komitmen | Diimplementasikan | Periode admin, keputusan, distribusi, pemilihan slot santri dengan sisa kapasitas dan validasi server. Tampilan memakai tabel responsif. Browser memverifikasi tampilan komitmen, sementara mutasi komitmen dicakup lewat regresi backend dan validasi lokal. |
| Input mingguan | Sebagian | Editor untuk konteks minggu yang sudah tersedia, kebutuhan, libur, kehadiran, peserta, kapasitas dan merge. Pembuatan konteks minggu baru dari UI belum tersedia. |
| Analitik dan riset | Diimplementasikan | Metrik dan komponen objektif, konvergensi, fairness, preservasi, Markdown dan CSV arsip, pembanding fitness dalam satu modul, preservasi reparasi sintetis. |
| Jadwal dan histori santri | Diimplementasikan | Hanya data terbit yang diizinkan server, izin, beban, histori dan notifikasi keputusan/perubahan. API tidak menyediakan status baca notifikasi. |
| Hosting | Tertunda | Migrasi, provisioning dan verifikasi Auth hosted menjadi bagian Phase 6.3. |

## Hasil verifikasi

- **95 tes backend/domain lulus** dengan PostgreSQL lokal terisolasi. Tidak memakai DSN hosted.
- **9 tes Vitest lulus** untuk kalender, dialog, paging, konfirmasi, pemetaan error, Bearer/idempotensi dan role dari `/me`. Tes Vitest memakai fixture/browser API mock sesuai kebutuhan.
- **1 skenario Playwright lulus** pada Chromium dengan FastAPI, PostgreSQL dan issuer RS256 lokal yang diisolasi. Dua login, reload, logout, dan HTTP API lewat gateway preview juga lulus. [Laporan dan 14 tangkapan layar](browser_test_report.md)
- TypeScript strict dan build Vite berhasil. Audit dependensi runtime npm melaporkan nol advisori ketika dijalankan.
- OpenAPI memuat 57 path mengikuti kontrak backend. Endpoint dinamis diikat ke request TypeScript dari OpenAPI dan bentuk respons yang diobservasi. [Pemetaan API](../../docs/frontend_api_mapping.md)

## Berkas dan keamanan

Berkas frontend, lockfile, OpenAPI types, suite unit dan Playwright, fixture lokal, dokumentasi, serta laporan/screenshot ditambahkan. Perubahan root hanya menambahkan aturan ignore artefak frontend. Aplikasi produksi tidak memuat fixture issuer, kunci penandatangan, atau kontrol jam. Akses role dan objek tetap diterapkan oleh FastAPI. Browser tidak menulis tabel PostgreSQL secara langsung. Environment privat, kredensial pratinjau, dan artefak build tidak dimasukkan ke commit.

Konfigurasi pratinjau menggunakan path `/phase-6.2/` dan origin sama di balik portal personal. Sesi browser pengguna menentukan akses portal. Akun pratinjau hanya bekerja pada data demo lokal. Pengembangan, auth demo, dan reproduksi tersedia di README frontend. Integrasi Phase 6.3 masih memerlukan preflight TLS/database hosted, provisioning yang disetujui, dan verifikasi role menggunakan login hosted nyata. [Panduan setup](../../frontend/README.md) · [Arsitektur](../../docs/phase6_2_frontend_architecture.md) · [Alur pengguna](../../docs/frontend_user_flows.md)
