# Audit keamanan

Migrasi mempertahankan RLS, ACL privat dan ledger yang dikelola runner. PostgreSQL 17.12 lokal diuji dengan pemberian default EXECUTE kepada authenticated. Fungsi interval, okupansi, dan trigger komitmen tetap tidak dapat dieksekusi oleh peran klien. Konflik kelompok dan daftar rujukan penugasan terbit hanya dikembalikan pada operasi Pengurus terautentikasi.

Laporan hosted memuat agregat operator tanpa ID rekaman internal, akun, kredensial atau DSN. Pengujian memakai PostgreSQL disposable dan melepas DSN hosted. Tidak ada perubahan terhadap Supabase, konfigurasi Railway atau Vercel.

Pemindaian Gitleaks terhadap perubahan yang disiapkan tidak menemukan rahasia. Pemeriksaan file terlacak hanya menemukan templat `.env.example`, `.env.hosted.example`, dan `frontend/.env.example`. File `.env`, `.env.hosted`, serta `frontend/.env.local` diabaikan oleh Git. Artefak riset asli dan versi dataset yang telah dikoreksi tetap sesuai dengan baseline kesiapan rilis.
