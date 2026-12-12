# Rencana audit Phase 6.3C.1

Audit dimulai dari `3a8517ac0602d06d8b75b9b61a0e452ac4a1d372` pada branch lokal `phase-6.3c`. PR #5 dan layanan produksi tetap berada pada konfigurasi Phase 6.3B. Matriks rute dan bukti ada di `results/phase6_3c/`.

1. Periksa endpoint publik Railway dengan dua sampel berurutan untuk health, readiness, dan akses tanpa token. Uji penolakan token palsu serta preflight dari origin produksi dan origin yang tidak diizinkan.
2. Periksa rute publik dan akses langsung ke rute terlindungi di Chromium. Catat hasil HTTP dan hasil aplikasi secara terpisah.
3. Gunakan PostgreSQL disposable melalui fixture lokal dengan dua konteks browser. Unset `DATABASE_URL` dan `PIKETOPT_TEST_DSN`; fixture menolak berjalan ketika variabel pertama terisi. Periksa kedua peran, data awal sintetis, keadaan kosong, serta permintaan pada tiap rute router.
4. Periksa tata letak pada lebar 360, 390, 768, 1024, dan 1440 px, termasuk halaman tabel. Catat overflow dokumen, area gulir tabel, fokus keyboard, label, dan pesan UI. Simpan tangkapan layar yang bebas kredensial.
5. Jalankan regresi Python, TypeScript, unit test, build, dan Playwright. Skenario yang menulis data dijalankan hanya di fixture disposable. Bandingkan pohon artefak riset dengan commit dasar.
6. Tandai pemeriksaan hosted yang memerlukan kredensial sebagai BLOCKED jika rahasia runtime belum tersedia. Untuk verifikasi lanjutan, gunakan dua akun demo yang sudah diotorisasi dalam dua profil browser terpisah. Ikuti daftar langkah di laporan autentikasi dan catat status, kode, serta waktu saja.
