# Runbook Supabase hosted Phase 6.1.1

Phase 6.1.1 ditutup dengan **CONDITIONAL GO** untuk frontend lokal. Migrasi PostgreSQL hosted, provisioning akun hosted, dan verifikasi autentikasi hosted nyata dijadwalkan untuk Phase 6.3. Pertahankan konfigurasi Session Pooler. [Diagnosis dan batas kompatibilitas Transaction Pooler](../results/phase6_1_1/network_diagnostics.md)

Target yang disetujui untuk pemeriksaan adalah proyek `lfgwrosendlnlqpznypr`. `https://lfgwrosendlnlqpznypr.supabase.co` adalah origin Supabase Auth. Operasi migrasi, impor sintetis, pembuatan akun, dan perubahan jadwal memerlukan persetujuan sesuai cakupan operasi masing-masing. [Dashboard proyek](https://supabase.com/dashboard/project/lfgwrosendlnlqpznypr)

## Preflight database

1. Buka **Connect** di dashboard proyek. Pilih **Session Pooler** dengan port **5432**. Endpoint Direct di workspace pengujian hanya terselesaikan melalui IPv6 dan koneksi TCP 5432 gagal dengan `ENETUNREACH`. Direct tetap merupakan pilihan pada jaringan yang dapat menjangkaunya.
2. Salin URI dari dashboard, termasuk host pooler regional dan nama pengguna yang diakhiri referensi proyek. Ganti placeholder kata sandi secara privat. Lakukan percent-encoding pada kata sandi URI, misalnya `@` menjadi `%40` dan `#` menjadi `%23`. Jangan memasukkan kata sandi lewat argumen shell, riwayat shell, atau chat.
3. Salin `.env.hosted.example` ke `.env.hosted` jika berkas lokal belum tersedia. Batasi aksesnya dengan `chmod 600 .env.hosted`. Isi `DATABASE_URL` sebagai satu nilai berpetik di berkas privat dan tambahkan `sslmode=verify-full&sslrootcert=system` ke query URI. Pertahankan opsi query yang diperlukan. Jika CA sistem tidak mengenali sertifikat, gunakan jalur absolut berkas CA server yang sesuai dari dashboard. Gunakan libpq yang mendukung `sslrootcert=system`; paket psycopg binary yang diuji mendukungnya.
4. Muat berkas privat dari root repositori, lalu jalankan preflight. Perintah memeriksa TLS sesi, nama database, peran, versi PostgreSQL, kemampuan membuat schema, skema dan tabel yang ada, jumlah baris pada tabel inti PiketOpt, dua kemungkinan riwayat migrasi, RLS, grants peran API, dan ringkasan constraint. Perlakukan keluaran katalog sebagai informasi internal. Periksa juga daftar exposed schemas di **Project Settings → Data API**.

```bash
set -a
source .env.hosted
set +a
python -m scripts.inspect_hosted_supabase
```

Pra-pemeriksaan PostgreSQL memakai transaksi `READ ONLY`. `pg_class.reltuples` hanya estimasi untuk tabel di luar tabel inti yang dihitung langsung. Bandingkan nama skema dan jumlah baris dengan proyek yang diharapkan sebelum mengizinkan perubahan. Publishable key mendukung Auth, sedangkan koneksi PostgreSQL memakai DSN server dengan peran yang berwenang. Supabase CLI access token hanya diperlukan bila memilih alur CLI. Service-role key tidak diperlukan untuk verifikasi, migrasi berbasis DSN, atau alur provisioning melalui dashboard ini.

## Rencana perubahan untuk persetujuan

| Operasi yang akan diotorisasi terpisah | Dampak |
| --- | --- |
| Terapkan migrasi `202612120001_backend.sql` | Membuat skema privat `piketopt`, 23 tabel aplikasi, indeks, constraint, lima trigger noninternal, serta mengaktifkan RLS dan mencabut grants klien untuk skema tersebut. Alur DSN membuat ledger migrasi di `piketopt_meta`. |
| Impor data sintetis `b_with_history` | Memasukkan semester historis `2026-GENAP` minggu 5, 98 santri sintetis dan 583 eksekusi historis. Impor tidak berisi jadwal terbit atau eksekusi referensi setelah target. |
| Buat dua akun lewat dashboard lalu tautkan profil | Satu akun demo pengurus dan satu akun demo santri milik pengguna. Tautkan akun santri ke ID sintetis yang disetujui, misalnya `S001`. |
| Uji perubahan alur operasional | Pembuatan draf Reguler atau Roan serta publikasi, izin, revisi, dan konfirmasi memerlukan cakupan uji yang disetujui. Publikasi dan eksekusi juga tunduk pada waktu server. |

Jika belum ada skema PiketOpt dan preflight tidak menemukan konflik, gunakan **satu** ledger migrasi. Alur berbasis DSN menggunakan `python -m backend.app.db` setelah persetujuan migrasi. Bila proyek sudah memakai riwayat Supabase CLI, gunakan ledger CLI yang sama dan tinjau `supabase db push --dry-run` untuk memeriksa pekerjaan yang akan dijalankan. Jika schema sudah ada, migration ledger tidak konsisten, atau ada versi SQL lain yang menunggu, hentikan penerapan dan cocokkan versi serta struktur dengan pemilik proyek. Setelah penerapan, ulangi preflight dan pastikan 23 tabel, lima trigger, RLS, constraint, dan grants sesuai dengan migrasi. [SQL sumber](../supabase/migrations/202612120001_backend.sql)

Setelah persetujuan **impor** dan validasi skema, jalankan perintah berikut. Mode hosted memakai skema yang sudah dimigrasi. Output kondisi data yang terkini tersedia melalui skrip validasi dan preflight. Impor uji hanya ditujukan pada skema yang baru atau yang sudah diketahui menyimpan dataset demo kompatibel.

```bash
python -m scripts.import_demo_data --dry-run
python -m scripts.import_demo_data --hosted-project lfgwrosendlnlqpznypr
python -m scripts.validate_database --semester 2026-GENAP --week 5
```

Setelah persetujuan **provisioning**, buka **Authentication → Users → Add user** di dashboard proyek. Buat dua akun demo yang disetujui pemilik menggunakan alamat yang dikuasai pemilik dan kata sandi dari pengelola rahasia. Konfirmasikan akun melalui mekanisme dashboard bila sesuai dengan kebijakan proyek. Salin UUID masing-masing, lalu jalankan perintah berikut dengan mengganti dua UUID contoh. Skrip memastikan kedua UUID ada di `auth.users`, serta ID santri sintetis tersedia dan profil unik. Peran ditentukan oleh tabel `piketopt.profiles`.

```bash
python -m scripts.create_demo_users --hosted-project lfgwrosendlnlqpznypr \
  --link-existing admin=00000000-0000-0000-0000-000000000001 \
  --link-existing S001=00000000-0000-0000-0000-000000000002
```

Sebelum verifikasi login, konfigurasikan `PIKETOPT_HOSTED_ADMIN_EMAIL`, `PIKETOPT_HOSTED_ADMIN_PASSWORD`, `PIKETOPT_HOSTED_STUDENT_EMAIL`, `PIKETOPT_HOSTED_STUDENT_PASSWORD`, dan `PIKETOPT_HOSTED_STUDENT_ID` secara privat. Mulai FastAPI di host dengan `python -m scripts.run_backend`, lalu jalankan `python -m scripts.verify_hosted_auth` dari shell kedua yang memuat konfigurasi yang sama. Skrip memeriksa readiness, token hilang dan tidak valid, kata sandi demo salah, login kedua peran, refresh, JWT lewat JWKS asli, `/api/v1/me`, dashboard, dan penolakan akses dashboard pengurus bagi santri. Token dan kata sandi tetap di memori proses.

Gunakan data historis untuk pemeriksaan komitmen, histori, dan draf jika alurnya mengizinkan. Untuk smoke test workflow yang melewati publikasi dan tenggat izin, siapkan dan minta persetujuan atas semester sintetis terpisah dengan tanggal masa depan. Geser tanggal semester, minggu, penugasan, riwayat, dan tenggat secara konsisten dengan mempertahankan Senin–Sabtu untuk Reguler dan Minggu untuk Roan. Konfirmasi eksekusi hanya setelah pekerjaan secara sah bisa dikonfirmasi. Gunakan pengujian PostgreSQL terisolasi untuk langkah waktu yang belum bisa dijalankan.
