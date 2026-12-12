# Autentikasi dan otorisasi

## Hosted

Akses langsung tanpa sesi ke `/pengurus/reguler` dan `/santri/riwayat` menerima dokumen HTTP 200 dan dialihkan ke `/masuk`. API menolak akses ke `/api/v1/me` tanpa token dengan 401 `AUTH_REQUIRED` dan dengan token palsu dengan 401 `INVALID_TOKEN`. Preflight Vercel mendapat 200 dan header origin yang sesuai. Origin uji di luar allowlist mendapat 400 tanpa header izin.

Bukti Phase 6.3B dari pengguna menunjukkan kedua login mencapai rute sesuai peran dan Santri S001 melihat komitmen R021. Audit ini tidak memiliki rahasia runtime untuk mengulang login hosted. Pemulihan sesi, refresh token asli Supabase, logout, akses lintas peran, token kedaluwarsa, cakupan data personal, dan status akhir dasbor Pengurus hosted masih BLOCKED.

## Fixture lokal

Dua konteks Chromium terpisah menggunakan akun sintetis dan PostgreSQL disposable. Fixture menyediakan layanan autentikasi lokal dengan kunci yang dibangkitkan saat berjalan. Regresi backend mencakup token kedaluwarsa, pemeriksaan peran, serta aturan visibilitas jadwal. Playwright juga memeriksa pengalaman jadwal kosong sebelum penerbitan dan visibilitas setelah penerbitan pada fixture.

Pemeriksaan API lokal dari sesi Santri memberikan 403 untuk dasbor Pengurus, 404 untuk data S002, 200 untuk data sendiri dan riwayat sendiri, serta daftar jadwal awal kosong dengan 200. Kedua peran lulus navigasi setelah reload dan kembali ke login saat URL terlindungi dibuka setelah logout. Santri yang membuka ruang Pengurus dialihkan ke ruang Santri.

Pada pemeriksaan tambahan, sesi Pengurus lokal diperbarui oleh SDK melalui fixture setelah waktu kedaluwarsa sesi browser diset ke masa lalu. Permintaan refresh menerima HTTP 200 dan dasbor kembali tampil.

## Checklist hosted

1. Di dua profil browser terpisah, buka [PiketOpt](https://piketopt.vercel.app/). Masuk sebagai Pengurus dan Santri menggunakan akun demo yang sudah diotorisasi. Simpan kredensial hanya di pengelola rahasia privat bila audit perlu diulang dari runtime.
2. Cocokkan rute `/pengurus` dan `/santri`. Pada dasbor Pengurus, buka Network, filter GET, dan catat kode serta durasi `/me`, `/semesters/active`, `/semesters`, dan `/dashboard/admin`. Catat apakah ringkasan muncul, spinner selesai, atau pesan error muncul. Cocokkan semester dan minggu dengan baseline, lalu catat keadaan jadwal kosong jika memang belum terbit.
3. Muat ulang kedua rute dan lihat bahwa sesi pulih. Tunggu refresh otomatis mendekati kedaluwarsa token dengan tab aktif. Pastikan hanya status respons refresh yang dicatat dan GET autentikasi setelahnya tetap 200. Hindari tangkapan layar panel header/payload, ekspor HAR, atau penyalinan token.
4. Dalam sesi Santri, buka `/pengurus` dan verifikasi pengalihan. Dengan klien terautentikasi yang aman, periksa GET `/api/v1/dashboard/admin` (403), dan GET `/api/v1/students/<ID_SANTRI_LAIN>` untuk ID sintetis (404). Verifikasi `/api/v1/students/me/history` dan daftar jadwal yang boleh dilihat.
5. Uji token kedaluwarsa yang sebelumnya diterbitkan untuk akun uji melalui klien yang sudah memegang token di memori. Catat 401 saja. Logout dari kedua browser dan verifikasi akses langsung kembali mengarah ke login. Lanjutkan matriks semua rute pada masing-masing sesi dengan metode GET saja.
