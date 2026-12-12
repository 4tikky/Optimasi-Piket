# Audit responsif dan aksesibilitas

Chromium memeriksa 11 rute Pengurus dan 8 rute Santri di fixture lokal pada lebar 360, 390, 768, 1024 dan 1440 px. Halaman login hosted diperiksa pada lima lebar yang sama. Contoh bukti ada di `screenshots/` dengan label lingkungan dan lebar.

- Dasbor dan formulir mempertahankan judul dan kontrol operasional. Sidebar tampil di desktop dan dapat dibuka dengan Enter serta ditutup dengan Escape pada lebar 390 px. Kedua peran memakai konteks browser terpisah. Navigasi bawah Santri tersedia di layar kecil. Pengecekan meliputi header, breadcrumb, kontrol semester/minggu, area gulir tabel, dan pembungkusan teks.
- Sebelum perbaikan, dokumen Riset Akademik meluber 617, 587, 222 dan 166 px masing-masing pada lebar 360, 390, 768 dan 1024 px. Anak grid berisi tabel Markdown memiliki ukuran minimum intrinsik. Setelah `min-width: 0` diterapkan pada artikel, gulir horizontal tetap tersedia pada tabel, sedangkan dokumen tidak meluber pada kelima lebar. Lihat pasangan `local-riset-390-before.png` dan `local-riset-390-after.png`.
- Pemeriksaan visual menggunakan fokus terlihat yang sudah tersedia. Rasio sampel warna dari CSS adalah 11,85 untuk teks utama di atas krem, 5,33 untuk teks sekunder di atas putih, 10,42 untuk teks sidebar di atas hijau, dan 4,24 untuk garis fokus di atas putih. Ini pemeriksaan sampel, belum mencakup seluruh pasangan warna, ukuran sentuh, pembaca layar, atau semua kombinasi dialog, filter dan data terisi di tiap lebar.
- Tabel dan grid jadwal terisi, filter, serta dialog konfirmasi juga dijalankan oleh Playwright pada fixture desktop. Audit hosted setelah login masih memerlukan sesi yang diotorisasi.

Seluruh 95 kombinasi lebar dan rute lokal memiliki overflow dokumen 0 px pada pengukuran akhir. Login hosted juga memiliki overflow dokumen 0 px pada kelima lebar. Matriks mencatat status halaman, API dan pesan UI untuk masing-masing rute.
