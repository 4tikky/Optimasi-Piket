# Audit keamanan

- Audit hosted menggunakan HTTPS, GET publik, CORS preflight dan satu token sengaja tidak valid. Pemeriksaan sertifikat Chromium menggunakan CA proxy runtime yang dimuat ke basis trust profil Chromium khusus audit. Pengaturan aplikasi, TLS backend dan PostgreSQL tetap mengikuti deployment Phase 6.3B.
- Driver dan browser test lokal berjalan tanpa `DATABASE_URL` dan `PIKETOPT_TEST_DSN`. Auth fixture memakai rahasia acak, kunci dalam memori dan PostgreSQL disposable. Tidak ada penambahan jalur login atau bypass ke aplikasi produksi.
- Bukti menyimpan hasil HTTP, kode aman, judul halaman, dan tangkapan layar login kosong atau data lokal sintetis. Audit tidak menyalin header autentikasi, JWT, storage browser, DSN, kata sandi, atau kredensial akun hosted ke berkas bukti.
- Diff frontend terbatas pada cara berbagi kunci query dan batas lebar konten arsip. Konfigurasi akses, backend, RLS, kebijakan TLS, dan artefak penelitian tidak berubah. Tidak ada push, deployment, atau perubahan pada rekaman hosted.
- Pemeriksaan lanjutan yang membutuhkan otorisasi memakai dua akun demo privat dalam konteks terpisah sesuai checklist autentikasi.
- Gitleaks pada perubahan staged menghasilkan nol temuan. File lingkungan terlacak hanya tiga template example.
